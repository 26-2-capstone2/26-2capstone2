# 시뮬레이션 1회 실행 - 매 step(1 ms) 도착→확인→생성→라우팅→전송을 반복하고 결정 기록을 남김
#
import math
import os
import time
import warnings
from types import SimpleNamespace

import numpy as np

from sim.build_grid import build_grid, displacement
from sim.topology import flow_limits
from routing.route_A import route_A
from routing.route_B import route_B
from routing.route_C import route_C, STATE as C_STATE
from sim.bg_traffic import make_bg_schedule, xy_next_dir
from sim.link_history import LinkHistory
from sim.node_log import NodeLog

# 라우팅 알고리즘 (config_isl.py의 P.routeName으로 선택)
#   ROUTE_LABELS: 그래프/애니메이션에 쓰는 이름 (첫 글자 = 짧은 이름, plot_analysis가 [0]으로 씀)
#   강화학습 라우터를 추가할 때는 아래 두 표에 한 줄씩 넣으면 됨 (입출력은 route_B와 같게)
ROUTE_FUNCS = {'routeA': route_A, 'routeB': route_B, 'routeC': route_C}
ROUTE_LABELS = {'routeA': 'A 정적 최단 경로', 'routeB': 'DRA', 'routeC': 'RL(DDQN)'}   # 그림에 쓰는 이름 (11/28)



OPPOSITE = {1: 2, 2: 1, 3: 4, 4: 3}   # 상 <-> 하, 좌 <-> 우


def run_isl_sim(P, genRate, epsilon, randomSeed, recordAnim, external_packets=None):
    # 2D Grid ISL 시뮬레이션 1회 실행 (매 step = 1 ms)
    # genRate: 1초마다 생성하는 패킷 수 (일정 간격), epsilon: 무작위 선택 확률 ε
    # recordAnim: True면 애니메이션용 큐/전송 상태 기록
    #
    # 패킷 상태 status: 0 진행 중, 1 기한 내 도착, 2 목적지 기한 초과,
    #                   3 중간 기한 초과, 4 큐 오버플로, 5 TTL 만료
    # 패킷 id(packet_id)는 0부터 시작 (MATLAB 기록 파일과 같은 번호)

    rng = np.random.RandomState(randomSeed)   # MATLAB rng(seed, 'twister')와 같은 난수열
    G = build_grid(P)
    numLinks = G.numLinks
    queueMax = P.queueMax

    # 링크별 큐 (원형 버퍼, 패킷 id 저장)
    queueBuf = np.zeros((numLinks, queueMax), dtype=np.int64)
    queueHead = np.zeros(numLinks, dtype=np.int64)
    queueLen = np.zeros(numLinks, dtype=np.int64)

    # 패킷 정보
    stepsPerSec = round(1 / P.stepTime)

    def numNew(t):   # t step에 생성할 개수 (t=1에 첫 패킷)
        return (t - 1) * genRate // stepsPerSec - (t - 2) * genRate // stepsPerSec

    # 주 흐름 (sim/flows.py): 흐름마다 초당 genRate개. 패킷 id는 흐름별로 이어진 묶음 (흐름 f = f x perFlow부터)
    #   -> 같은 흐름 안에서는 패킷 id 순서 = 생성 순서라 연속 손실을 흐름마다 그대로 셀 수 있음
    mainFlows = getattr(P, 'mainFlows', None) or [((int(P.srcSat[0]), int(P.srcSat[1])), (int(P.dstSat[0]), int(P.dstSat[1])))]
    numFlows = len(mainFlows)
    perFlow = (P.simTime - 1) * genRate // stepsPerSec + 1   # 흐름 하나가 만드는 패킷 수
    P.flowBlock = perFlow                                    # 경험 연결 장치가 흐름 경계를 알 수 있게
    flowSrc = np.array([f[0] for f in mainFlows], dtype=np.int64)
    flowDst = np.array([f[1] for f in mainFlows], dtype=np.int64)
    # 흐름마다 기한, TTL (sim/flows.set_flow_limits). 없으면 모든 흐름에 P.deadline, P.ttlInit
    flowDl = getattr(P, 'mainDeadlines', None)
    flowTtl = getattr(P, 'mainTtls', None)
    if flowDl is None or len(flowDl) != numFlows:
        flowDl, flowTtl = [P.deadline] * numFlows, [P.ttlInit] * numFlows
    flowDl, flowTtl = np.array(flowDl, dtype=np.int64), np.array(flowTtl, dtype=np.int64)
    mainDst = G.dstSat.copy()
    external = external_packets is not None
    if external:
        # Input must be the validated output of load_external_packets.
        ext = external_packets.sort_values('internal_packet_id').reset_index(drop=True).copy()
        nExt = len(ext)
        if not np.array_equal(ext.internal_packet_id.to_numpy(), np.arange(nExt)):
            raise ValueError('External internal IDs must be contiguous')
        if not ext.packet_id.is_unique or not ext.packet_id.is_monotonic_increasing:
            raise ValueError('External original IDs must be unique and ordered')
        ep = ext.p_zero_based.to_numpy(dtype=np.int64)
        es = ext.s_zero_based.to_numpy(dtype=np.int64)
        entry = ext.entry_step.to_numpy(dtype=np.int64)
        if np.any((ep < 0) | (ep >= P.numPlanes) | (es < 0) | (es >= P.satsPerPlane)):
            raise ValueError('External source outside grid')
        if np.any(entry < 1) or np.any(entry > P.simTime + P.maxDrainTime):
            raise ValueError('External entry outside simulation and drain horizon')
        if not np.allclose((entry - 1) * P.stepTime, ext.injection_time_s, rtol=0, atol=1e-9):
            raise ValueError('External step duration mismatch')
        if np.any(ext.generation_time_s >= P.simTime * P.stepTime) or np.any(ext.packet_size_bytes != P.packetSize):
            raise ValueError('External duration or packet size mismatch')
        dest = tuple(map(int, flowDst[0]))
        limits = {}
        for src in set(zip(ep.tolist(), es.tolist())):
            limits[src] = (0, 0) if src == dest else flow_limits(P, G, src, dest)
            if limits[src] is None:
                raise ValueError(f'No route from {src} to {dest}')
        extDl = np.array([limits[p, q][0] for p, q in zip(ep, es)], dtype=np.int64)
        extTtl = np.array([limits[p, q][1] for p, q in zip(ep, es)], dtype=np.int64)
        schedule = {}
        for i in np.lexsort((ext.packet_id.to_numpy(), ext.isl_entry_time_s.to_numpy(), entry)):
            schedule.setdefault(int(entry[i]), []).append(int(i))
        maxPackets = nExt + perFlow * (numFlows - 1)
        lastEntry = int(entry.max()) if nExt else 0
        ownSeq = 0
    else:
        maxPackets = perFlow * numFlows
    bgOn = bool(getattr(P, 'bgEnable', False))
    bgBase = maxPackets                       # 배경 패킷 id는 maxPackets 이상
    bgPool = P.bgPoolSize if bgOn else 0
    total = maxPackets + bgPool
    genTime = np.zeros(total, dtype=np.int64)
    pktDl = np.zeros(total, dtype=np.int64)   # 주 흐름 패킷의 기한 (흐름마다 다름)
    backDir = np.zeros(total, dtype=np.int64)  # 패킷이 들어온 방향 (직전 위성 쪽, 0 = 막 생성), route_C 뒤로 가기 막기용
    ttl = np.zeros(total, dtype=np.int64)
    hops = np.zeros(total, dtype=np.int64)
    curP = np.zeros(total, dtype=np.int64)
    curS = np.zeros(total, dtype=np.int64)
    status = np.zeros(total, dtype=np.int64)
    endTime = np.zeros(total, dtype=np.int64)
    onLink = np.full(total, -1, dtype=np.int64)
    statusCount = np.zeros(5, dtype=np.int64)
    dstP = np.zeros(total, dtype=np.int64)    # 패킷의 목적지 (주 흐름, 배경 모두)
    dstS = np.zeros(total, dtype=np.int64)
    # 왕복 학습 (12/3, P.roundTrip, 학습 에피소드만): 주 흐름 패킷이 목적지에 닿으면 출발 위성으로 다시 돌아와야 끝남
    #   기한, TTL은 편도의 2배. leg 1 = 가는 중, 2 = 돌아오는 중 (편도면 계속 0)
    roundTrip = bool(getattr(P, 'roundTrip', False))
    leg = np.zeros(total, dtype=np.int8)
    oriP = np.zeros(total, dtype=np.int64)
    oriS = np.zeros(total, dtype=np.int64)
    bgFree =list(range(total - 1, bgBase - 1, -1))
    bgStat = dict(generated=0, delivered=0, overflow=0, ttlExpired=0, srcDrop=0)
    if bgOn:
        compactBg = (getattr(P, "bgScheduleMode", "dense") == "compact" and getattr(P, "bgMode", "hotspot") == "event")
        if compactBg:
            from sim.bg_event_compact import make_compact_event_schedule
            bgCount = make_compact_event_schedule(P)
            print("Compact background schedule:", bgCount.memory_report(), flush=True)
        else:
            bgCount = make_bg_schedule(P)
        bgFlowSP = np.array([f[0][0] for f in P.bgFlows], dtype=np.int64)   # 흐름별 출발, 도착 위성 (배열로 한꺼번에 생성)
        bgFlowSS = np.array([f[0][1] for f in P.bgFlows], dtype=np.int64)
        bgFlowDP = np.array([f[1][0] for f in P.bgFlows], dtype=np.int64)
        bgFlowDS = np.array([f[1][1] for f in P.bgFlows], dtype=np.int64)
    linkSent = np.zeros(numLinks, dtype=np.int64)
    hist = LinkHistory(numLinks)   # 링크별 최근 큐 길이, 마지막 넘침 시각 (route_C 관측용)

    # 라우팅 함수 선택
    routeName = getattr(P, 'routeName', 'routeB')
    if not isinstance(routeName, str) or routeName not in ROUTE_FUNCS:
        raise ValueError(f'P.routeName은 {list(ROUTE_FUNCS)} 중 하나여야 함 (지금: {routeName!r})')
    route = ROUTE_FUNCS[routeName]
    collector = C_STATE.collector if routeName == 'routeC' else None   # 강화학습 경험 연결 장치 (학습 때만)

    if external and (collector is not None or epsilon != 0 or (routeName == "routeC" and C_STATE.explore)):
        raise ValueError("External packets support evaluation only")

    # 노드 기록 (node_log.py). 패킷 id < maxPackets 이면 주 흐름, 이상이면 배경
    nlog = NodeLog(P, G, maxPackets) if getattr(P, 'nodeLogEnable', False) else None

    # 도착 예정 패킷 (도착 step별 칸, 원형)
    numSlots = int(G.maxLinkDelay) + P.processingDelay + 1   # 가장 긴 링크 지연까지 (실제 위성군은 링크마다 다름)
    arrivalSlot = [[] for _ in range(numSlots)]

    # 결정 기록 (라우팅 결정 1번 = 1줄)
    decisionLog = np.zeros((max(maxPackets, 1) * 12, 24))
    numDecisions = 0

    maxSteps = P.simTime + max(P.maxDrainTime, 2 * P.deadline if roundTrip else 0)
    timeline = np.zeros((maxSteps, 6), dtype=np.int64)   # 누적: 생성, 기한 내 도착, 목적지 기한 초과, 중간 기한 초과, 오버플로, TTL 만료
    if recordAnim:
        animSteps = min(P.animDuration, maxSteps)
        animQueue = np.zeros((numLinks, animSteps), dtype=np.uint8)      # step별 링크 큐 길이
        animInFlight = np.zeros((numLinks, animSteps), dtype=np.uint16)  # step별 링크 위 전송 중 패킷 수

    numPackets = 0
    t = 0
    progress_enabled = os.environ.get("GSL_ISL_PROGRESS") == "1"
    progress_start = time.perf_counter()
    while True:
        t += 1
        if progress_enabled and t % 10000 == 0:
            print(f"ISL progress {t}/{P.simTime} steps; elapsed {time.perf_counter()-progress_start:.1f}s", flush=True)
        if t > maxSteps:
            warnings.warn('maxDrainTime 안에 모든 패킷이 끝나지 않음')
            t = maxSteps
            break

        # 1. 도착 처리: 홉 수 +1, TTL -1
        slot = t % numSlots
        arrived = np.array(sorted(arrivalSlot[slot]), dtype=np.int64)
        arrivalSlot[slot] = []
        onLink[arrived] = -1
        hops[arrived] += 1
        ttl[arrived] -= 1
        bgArrived = arrived[arrived >= bgBase]
        arrived = arrived[arrived < bgBase]

        # 2. 목적지 확인 (왕복이면 가는 중에 닿은 패킷은 출발 위성으로 목적지를 바꾸고 계속 감)
        if roundTrip:
            turn = arrived[(leg[arrived] == 1) & (curP[arrived] == dstP[arrived]) & (curS[arrived] == dstS[arrived])]
            dstP[turn], dstS[turn] = oriP[turn], oriS[turn]
            leg[turn] = 2
            backDir[turn] = 0   # 온 길로 돌아가는 것이 맞는 방향이라 noBack 마스크가 막지 않게
        atDst =(curP[arrived] == dstP[arrived]) & (curS[arrived] == dstS[arrived])
        age = t - genTime[arrived]
        onTimeIds = arrived[atDst & (age <= pktDl[arrived])]
        status[onTimeIds] = 1
        endTime[onTimeIds] = t
        lateIds = arrived[atDst & (age > pktDl[arrived])]
        status[lateIds] = 2
        endTime[lateIds] = t

        # 3. 중간 위성 확인: 기한 초과 -> TTL 만료
        inTransit = arrived[~atDst]
        overDeadline = t - genTime[inTransit] > pktDl[inTransit]
        status[inTransit[overDeadline]] = 3
        endTime[inTransit[overDeadline]] = t
        lateMidIds = inTransit[overDeadline]
        inTransit = inTransit[~overDeadline]
        ttlExpired = ttl[inTransit] <= 0
        status[inTransit[ttlExpired]] = 5
        endTime[inTransit[ttlExpired]] = t
        ttlIds = inTransit[ttlExpired]
        inTransit = inTransit[~ttlExpired]
        statusCount += [len(onTimeIds), len(lateIds), int(overDeadline.sum()), 0, int(ttlExpired.sum())]
        if nlog is not None:   # 주 흐름 패킷이 끝난 노드 (= 방금 도착한 위성)
            nlog.add(4, nlog.node(curP[onTimeIds], curS[onTimeIds]))
            nlog.add(5, nlog.node(curP[lateIds], curS[lateIds]))
            nlog.add(2, nlog.node(curP[lateMidIds], curS[lateMidIds]))
            nlog.add(3, nlog.node(curP[ttlIds], curS[ttlIds]))
        if collector is not None:
            collector.on_end(arrived[status[arrived] != 0], status)   # 이번 step에 끝난 패킷 (강화학습 보상)

        # 3-B. 배경 패킷 도착 처리
        bgRoute = np.zeros(0, dtype=np.int64)
        if len(bgArrived):
            bgAtDst = (curP[bgArrived] == dstP[bgArrived]) & (curS[bgArrived] == dstS[bgArrived])
            bgDone = bgArrived[bgAtDst]
            bgRest = bgArrived[~bgAtDst]
            bgExpired = bgRest[ttl[bgRest] <= 0]
            bgRoute = bgRest[ttl[bgRest] > 0]
            bgStat['delivered'] += len(bgDone)
            bgStat['ttlExpired'] += len(bgExpired)
            bgFree.extend(bgDone.tolist())
            bgFree.extend(bgExpired.tolist())

        # 4. 패킷 생성
        newIds = np.zeros(0, dtype=np.int64)
        if external:
            k = numNew(t) if t <= P.simTime else 0
            fOf = np.repeat(np.arange(1, numFlows), k)
            ownIds = nExt + (fOf - 1) * perFlow + ownSeq + np.tile(np.arange(k), numFlows - 1)
            ownSeq += k
            extIds = np.asarray(schedule.get(t, []), dtype=np.int64)
            genTime[ownIds] = t
            ttl[ownIds] = flowTtl[fOf]
            pktDl[ownIds] = flowDl[fOf]
            curP[ownIds], curS[ownIds] = flowSrc[fOf, 0], flowSrc[fOf, 1]
            dstP[ownIds], dstS[ownIds] = flowDst[fOf, 0], flowDst[fOf, 1]
            genTime[extIds] = t
            ttl[extIds], pktDl[extIds] = extTtl[extIds], extDl[extIds]
            curP[extIds], curS[extIds] = ep[extIds], es[extIds]
            dstP[extIds], dstS[extIds] = dest
            newIds = np.concatenate([extIds, ownIds])
            numPackets += len(newIds)
            backDir[newIds] = 0
            immediate = (curP[newIds] == dstP[newIds]) & (curS[newIds] == dstS[newIds])
            done = newIds[immediate]
            status[done] = 1
            endTime[done] = t
            statusCount[0] += len(done)
            if nlog is not None:
                nlog.add(4, nlog.node(curP[done], curS[done]))
            newIds = newIds[~immediate]
        elif t <= P.simTime and numNew(t) > 0:
            k = numNew(t)
            seq0 = numPackets // numFlows                     # 흐름마다 지금까지 만든 개수 (모든 흐름이 같음)
            fOf = np.repeat(np.arange(numFlows), k)
            newIds = fOf * perFlow + seq0 + np.tile(np.arange(k), numFlows)   # 흐름 순서대로, 흐름 안에서는 생성 순서
            numPackets += k * numFlows
            genTime[newIds] = t
            ttl[newIds] = flowTtl[fOf]
            pktDl[newIds] = flowDl[fOf]
            hops[newIds] = 0
            backDir[newIds] = 0
            curP[newIds] = flowSrc[fOf, 0]
            curS[newIds] = flowSrc[fOf, 1]
            dstP[newIds] = flowDst[fOf, 0]
            dstS[newIds] = flowDst[fOf, 1]
            if roundTrip:
                pktDl[newIds] *= 2
                ttl[newIds] *= 2
                leg[newIds] = 1
                oriP[newIds] = flowSrc[fOf, 0]
                oriS[newIds] = flowSrc[fOf, 1]

                # 4-B. 배경 패킷 생성
        #   흐름 순서대로 빈 id를 받음 (빈 id가 모자라면 뒤쪽 흐름부터 못 만듦 = srcDrop)
        bgNew = []
        if bgOn and t <= P.simTime:
            if compactBg:
                flows, counts = bgCount.packets_at(t)
            else:
                flows = np.flatnonzero(bgCount[:, t])
                counts = bgCount[flows, t]
            if len(flows):
                perPkt = np.repeat(flows, counts)   # 패킷마다 어느 흐름인지
                k = min(len(perPkt), len(bgFree))
                bgStat['generated'] += len(perPkt)
                bgStat['srcDrop'] += len(perPkt) - k
                if k > 0:
                    ids = np.array(bgFree[:-k - 1:-1], dtype=np.int64)   # list.pop()을 k번 한 것과 같은 순서
                    del bgFree[-k:]
                    f = perPkt[:k]
                    genTime[ids] = t
                    ttl[ids] = P.bgTtl
                    hops[ids] = 0
                    curP[ids] = bgFlowSP[f]
                    curS[ids] = bgFlowSS[f]
                    dstP[ids] = bgFlowDP[f]
                    dstS[ids] = bgFlowDS[f]
                    onLink[ids] = -1
                    bgNew.append(ids)

        # 4-C. 배경 패킷 큐 진입 (XY 고정 경로)
        bgIds = np.concatenate([bgRoute] + bgNew)
        if len(bgIds):
            bp = curP[bgIds]
            bs = curS[bgIds]
            bd = xy_next_dir(bp, bs, dstP[bgIds], dstS[bgIds], G)
            bl = G.linkId[bp, bs, bd - 1]
            order = np.argsort(bl, kind='stable')
            bgIds = bgIds[order]
            bl = bl[order]
            #   링크별로 큐 빈자리만큼 앞에서부터 넣고 나머지는 오버플로 (링크마다 반복하지 않고 한꺼번에)
            first = np.r_[0, np.flatnonzero(np.diff(bl)) + 1]                 # 링크 묶음의 시작 위치
            rank = np.arange(len(bl)) - np.repeat(first, np.diff(np.r_[first, len(bl)]))   # 묶음 안 순번
            ok = rank < (queueMax - queueLen[bl])
            if ok.any():
                okL = bl[ok]
                queueBuf[okL, (queueHead[okL] + queueLen[okL] + rank[ok]) % queueMax] = bgIds[ok]
                queueLen += np.bincount(okL, minlength=numLinks)
            if not ok.all():
                lost = bgIds[~ok]
                lostL = bl[~ok]
                bgStat['overflow'] += len(lost)
                for link in np.unique(lostL):
                    hist.drop(int(link), t)
                if nlog is not None:
                    nlog.add(1, nlog.linkNode[lostL])
                bgFree.extend(lost.tolist())

        # 5. 라우팅 결정 (도착 패킷 -> 생성 패킷 순)
        toRoute = np.concatenate([inTransit, newIds])
        for packet_id in toRoute:
            p = int(curP[packet_id])
            s = int(curS[packet_id])
            if external or numFlows > 1 or roundTrip:   # 라우팅(A, B, C)과 결정 기록은 G.dstSat 기준 -> 이 패킷의 도착 위성으로 바꿔 둠
                G.dstSat = np.array([dstP[packet_id], dstS[packet_id]])
            if roundTrip:   # 가는 중이면 돌아올 거리(축마다 칸 수)를 State 남은 거리에 더함 (rl_state.obs_from_sim)
                G.tripExtra = (np.abs(displacement(G, oriP[packet_id], oriS[packet_id], dstP[packet_id], dstS[packet_id]))
                               if leg[packet_id] == 1 else None)
            nextDir, choiceType, L, N = route(p, s, queueLen, G, P, t=t, remDeadline=pktDl[packet_id] - (t - genTime[packet_id]),
                                              ttl=int(ttl[packet_id]), hops=int(hops[packet_id]), hist=hist,
                                              backDir=int(backDir[packet_id]))   # 패킷 정보와 링크 기록은 route_C만 씀
            if epsilon > 0 and rng.random_sample() < epsilon:
                dirs = G.validDirs[p][s]
                nextDir = dirs[math.ceil(rng.random_sample() * len(dirs)) - 1]
                choiceType = 4   # 무작위

            link = G.linkId[p, s, nextDir - 1]
            backDir[packet_id] = OPPOSITE[nextDir]   # 다음 위성에서 보면 지금 위성 쪽이 들어온 방향
            enqueued = queueLen[link] < queueMax
            qAtLink = int(queueLen[link])   # 넣기 전 큐 길이 (강화학습 홉 보상용)

            qNow = [-1] * 4
            for d, l in zip(G.validDirs[p][s], G.outLinks[p][s]):
                qNow[d - 1] = queueLen[l]

            if numDecisions >= decisionLog.shape[0]:
                decisionLog = np.vstack([decisionLog, np.zeros_like(decisionLog)])
            decisionLog[numDecisions, :] = [t, packet_id, hops[packet_id], p, s, *qNow, *L, *N,
                                            *displacement(G, p, s, G.dstSat[0], G.dstSat[1]),
                                            pktDl[packet_id] - (t - genTime[packet_id]), ttl[packet_id],
                                            nextDir, choiceType, enqueued]
            numDecisions += 1

            if enqueued:
                pos = (queueHead[link] + queueLen[link]) % queueMax
                queueBuf[link, pos] = packet_id
                queueLen[link] += 1
            else:
                status[packet_id] = 4   # 큐 오버플로
                endTime[packet_id] = t
                statusCount[3] += 1
                hist.drop(link, t)
                if nlog is not None:
                    nlog.add(0, [nlog.node(p, s)])
            if collector is not None and choiceType != 4:   # route_C 학습: 방금 결정을 경험으로 연결 (ε 무작위 결정은 제외)
                collector.on_decision(int(packet_id), C_STATE.last, qAtLink, enqueued, int(G.linkDelay[link]))

        G.dstSat = mainDst
        G.tripExtra = None
        if nlog is not None:
            nlog.peak(queueLen)   # 라우팅 후 전송 전 (큐가 가장 찬 순간)

        # 6. 전송: 링크마다 큐 앞쪽 최대 linkCapacity개
        #   링크마다 반복하지 않고 한꺼번에 처리 (패킷 순서는 링크 번호순, 링크 안에서는 큐 앞쪽부터)
        sendL = np.flatnonzero(queueLen > 0)
        if len(sendL):
            sendN = np.minimum(queueLen[sendL], P.linkCapacity)
            pktL = np.repeat(sendL, sendN)                                      # 패킷마다 보내는 링크
            rank = np.arange(len(pktL)) - np.repeat(np.cumsum(sendN) - sendN, sendN)
            ids = queueBuf[pktL, (queueHead[pktL] + rank) % queueMax]
            queueHead[sendL] = (queueHead[sendL] + sendN) % queueMax
            queueLen[sendL] -= sendN
            linkSent[sendL] += sendN
            curP[ids] = G.nextP[pktL]
            curS[ids] = G.nextS[pktL]
            onLink[ids] = pktL
            slotOf = (t + G.linkDelay[pktL] + P.processingDelay) % numSlots
            for sl in np.unique(slotOf):
                arrivalSlot[sl].extend(ids[slotOf == sl].tolist())
            if nlog is not None:
                nlog.sent(sendL, sendN, pktL, ids)

        timeline[t - 1, :] = [numPackets, *statusCount]
        if nlog is not None:
            nlog.record(t, queueLen, queueBuf, queueHead, queueMax, genTime)
        if recordAnim and t <= animSteps:
            animQueue[:, t - 1] = queueLen
            animInFlight[:, t - 1] = np.bincount(onLink[onLink >= 0], minlength=numLinks)
        hist.record(t, queueLen)
        if t >= P.simTime and (not external or t >= lastEntry) and numPackets == statusCount.sum():   # 진행 중인 패킷 없음
            break

    if nlog is not None and t % nlog.interval:   # 마지막 기록 이후 남은 구간
        nlog.record(t, queueLen, queueBuf, queueHead, queueMax, genTime, force=True)

    if external and (numPackets != maxPackets or statusCount.sum() != maxPackets):
        raise RuntimeError("External simulation did not finish all packets within drain horizon")

    R = SimpleNamespace()
    R.routeName = routeName
    R.genRate = genRate
    R.epsilon = epsilon
    R.numPackets = numPackets
    R.endStep = t
    R.genTime = genTime[:numPackets]
    R.endTime = endTime[:numPackets]
    R.hops = hops[:numPackets]
    R.status = status[:numPackets]
    R.numFlows = numFlows
    R.flows = mainFlows
    R.flowDeadlines = flowDl.tolist()                 # 흐름별 기한 (step)
    R.packetFlow = np.arange(numPackets) // max(perFlow, 1)   # 패킷이 속한 흐름 번호 (0 = 기존 주 흐름)
    R.flowSeq = np.arange(numPackets) % max(perFlow, 1)       # 흐름 안 순번 (GSL 원본 ID와 같은 역할)
    if external:
        R.packetFlow = np.repeat(np.arange(numFlows), [nExt] + [perFlow] * (numFlows - 1))
        R.flowSeq = np.concatenate([np.arange(nExt), np.tile(np.arange(perFlow), numFlows - 1)])
        R.externalPackets = ext
        R.externalMode = True
        R.originalPacketId = np.full(numPackets, -1, dtype=np.int64)
        R.originalPacketId[:nExt] = ext.packet_id.to_numpy(dtype=np.int64)
        R.packetDeadline = pktDl[:numPackets].copy()
        R.packetInitialTtl = np.concatenate([extTtl, np.repeat(flowTtl[1:], perFlow)])
    R.decisionLog = decisionLog[:numDecisions, :]
    R.timeline = timeline[:t, :]
    R.grid = G
    R.linkSent = linkSent
    R.bg = bgStat
    R.bg['inFlight'] = bgPool - len(bgFree)
    if bgStat['srcDrop']:   # 배경 트래픽이 의도보다 약해짐 -> 결과를 믿을 수 없음
        warnings.warn(f"배경 패킷 {bgStat['srcDrop']}개가 자리(P.bgPoolSize {bgPool})가 없어 생성되지 않음")
    R.nodeLog = nlog.table() if nlog is not None else None   # node_log.NODE_LOG_COLUMNS 순서
    if recordAnim:
        R.animQueue = animQueue[:, :min(animSteps, t)]
        R.animInFlight = animInFlight[:, :min(animSteps, t)]
    return R
