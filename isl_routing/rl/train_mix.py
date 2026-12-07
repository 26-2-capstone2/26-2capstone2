# 여러 격자를 섞어 학습 (11/30 실험) - train_rl.py와 같은 온라인 DQN인데 에피소드마다 격자를 바꿈
# 이 실험을 안 쓰게 되면 이 파일과 tests/test_train_mix.py만 지우면 됨 (train_rl.py, 다른 코드는 그대로)
#
# 실행 (isl_routing 폴더에서):
#   python rl/train_mix.py 학습시드 [에피소드길이]   -> 시드 하나 (시드 3개는 프로세스 3개로 동시에)
#   MIX_VALIDATE=0이면 학습 중 검증을 건너뛰고 검증 시점마다 model_epN.pt만 저장 (ep0 = 학습 전)
#   python rl/train_mix.py validate 학습폴더 ...       -> 저장된 model_epN.pt로 나중에 검증 (eval_log.csv, 결과는 학습 중 검증과 같음)
#
# 에피소드 순서 (mix_schedule, 학습 시드가 달라도 같은 순서):
#   1~10: 10x10만 (작은 격자에서 기본 길 찾기를 먼저)
#   11~90: 10x10 35번 + 20x20 45번을 무작위로 섞음 (합계 10x10 45번, 20x20 45번)
#   혼잡 단계: 격자마다 base : high : severe = 1 : 1 : 1 (45번이면 15번씩), 격자 안에서 무작위 순서
# 격자에 따라 바뀌는 값: 기한, TTL, 배경 패킷 자리 (apply_topology), 관측의 남은 기한 기준과 홉 보상 기준 (에피소드 격자의 측정 흐름 기한)
# 고정하는 값: γ = 0.980 (20x20 값, 격자마다 다르면 신경망 하나의 Q값 기준이 흔들림), 학습 시작, ε 감소, 타깃 복사는 10x10 기준
# 검증: 학습 전 1번, 그 뒤 5 에피소드마다 10x10과 20x20 둘 다 (eval_log.csv의 grid 칸)
# 저장: 홈 폴더 rl_models/routeC_mix10x10_20x20_날짜_s학습시드
#   train_log.csv에 에피소드마다 측정 흐름 손실 원인 (ttlExpired TTL 만료, overflow 큐 넘침, lateDst 목적지 기한 초과,
#   lateMid 중간 기한 초과)과 왕복 (backMoves 되돌아간 결정 수, backRate 그 비율 %, backPackets 되돌아간 적 있는 패킷 수, 주 흐름 전체)
#   학습 중 값이라 무작위 탐험(ε)으로 생긴 왕복도 포함됨
import csv
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from analysis.burst_summary import burst_summary
from config_isl import apply_bg_level, config_isl
from rl.config_rl import config_rl
from rl.rl_agent import DQNAgent
from rl.rl_collector import Collector
from rl.train_rl import EVAL_COLS, make_save_dir, validate
from routing.route_C import STATE as C_STATE, set_agent
from sim.bg_traffic import sample_hotspots
from sim.build_grid import build_grid
from sim.run_isl_sim import run_isl_sim
from sim.topology import apply_topology

GRIDS = {'grid:10x10': 45, 'grid:20x20': 45}
WARM_GRID, WARM = 'grid:10x10', 10
LEVELS = ['base', 'high', 'severe']
GAMMA = 0.980


def mix_schedule(seed, grids=GRIDS, warmGrid=WARM_GRID, warm=WARM):
    # 반환: [(격자 이름, 혼잡 단계), ...] 길이 = 격자별 횟수 합
    rng = np.random.RandomState(seed)
    rest = [g for g, n in grids.items() for _ in range(n - (warm if g == warmGrid else 0))]
    order = [warmGrid] * warm + [rest[i] for i in rng.permutation(len(rest))]
    levels = {}
    for g, n in grids.items():   # 격자마다 1:1:1 (나머지는 앞 단계부터)
        lv = [LEVELS[i % 3] for i in range(n)]
        levels[g] = [lv[i] for i in rng.permutation(n)]
    used = {g: 0 for g in grids}
    out = []
    for g in order:
        out.append((g, levels[g][used[g]]))
        used[g] += 1
    return out


OPPOSITE = np.array([0, 2, 1, 4, 3])   # 방향 1 상, 2 하, 3 좌, 4 우 -> 반대 방향


def loss_and_back(R):
    # 측정 흐름 손실 원인별 개수 + 왕복 (방금 온 위성으로 되돌아간 결정) 수 (주 흐름 결정 전체)
    st = R.status[R.packetFlow == 0]
    L = R.decisionLog
    pid, d = L[:, 1].astype(int), L[:, 21].astype(int)
    order = np.lexsort((L[:, 0], pid))   # 패킷별, 시각 순
    pid, d = pid[order], d[order]
    back = (pid[1:] == pid[:-1]) & (d[1:] == OPPOSITE[d[:-1]])
    return dict(ttlExpired=int((st == 5).sum()), overflow=int((st == 4).sum()),
                lateDst=int((st == 2).sum()), lateMid=int((st == 3).sum()),
                backMoves=int(back.sum()), backRate=round(float(back.sum()) / max(len(d), 1) * 100, 3),
                backPackets=int(len(np.unique(pid[1:][back]))))


def use_grid(P, RL, name):
    # 격자를 바꾸고 그 격자에 맞춰 강화학습 기준값을 다시 정함 (γ, 학습 일정은 그대로)
    apply_topology(P, name)
    RL.normDeadline = P.deadline
    RL.normTtl = P.ttlInit
    RL.rewardHopScale = P.deadline
    return build_grid(P)


def validate_grids(agent, RL, P, collector, evalIndex, episode, meanLoss, evalPath):
    # 두 격자에서 검증하고 eval_log.csv에 한 줄씩 (ε 0, 학습 없음 -> 학습 중에 하든 나중에 저장된 모델로 하든 결과가 같음)
    for g in GRIDS:
        t0 = time.time()
        use_grid(P, RL, g)
        rows = validate(agent, RL, P, collector)
        sec = round(time.time() - t0, 1)
        with open(evalPath, 'a', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            for r in rows:
                r.update(evalIndex=evalIndex, episode=episode, decisions=agent.numDecisions,
                         epsilon=round(agent.epsilon(), 3), meanLoss=meanLoss, seconds=sec, grid=g)
                w.writerow([r[c] for c in EVAL_COLS + ['grid']])
        print(f'  [검증 {evalIndex} {g}] ' + '  '.join(f"{r['level']} {r['onTimeRate']:.2f}%" for r in rows) + f'  ({sec}초)')


def validate_later(saveDir):
    # 학습 중 저장한 model_epN.pt마다 검증해 eval_log.csv를 채움 (MIX_VALIDATE=0으로 학습한 폴더)
    import glob
    import re
    P = config_isl()
    P.routeName = 'routeC'
    P.nodeLogEnable = False
    m = re.search(r'x (\d+) step', open(os.path.join(saveDir, 'run_info.txt'), encoding='utf-8').read())
    P.simTime = int(m.group(1))   # 학습 때와 같은 에피소드 길이로 검증
    apply_topology(P, WARM_GRID)
    RL = config_rl(P)
    RL.gamma = GAMMA
    RL.valLevels = list(LEVELS)
    agent = DQNAgent(RL)
    collector = Collector(agent, P, RL, learn=False)
    evalPath = os.path.join(saveDir, 'eval_log.csv')
    ckpts = sorted(glob.glob(os.path.join(saveDir, 'model_ep*.pt')), key=lambda p: int(re.search(r'ep(\d+)', p).group(1)))
    for path in ckpts:
        ep = int(re.search(r'ep(\d+)', path).group(1))
        agent.load(path)
        validate_grids(agent, RL, P, collector, (ep + RL.evalEvery - 1) // RL.evalEvery, ep, '', evalPath)


def train_mix(torchSeed=0, simTime=None):
    P = config_isl()
    P.routeName = 'routeC'
    P.nodeLogEnable = False
    if simTime:
        P.simTime = simTime
    apply_topology(P, WARM_GRID)
    RL = config_rl(P)   # 학습 시작, ε 감소, 타깃 복사는 10x10 기준
    RL.torchSeed = torchSeed
    RL.gamma = GAMMA
    RL.trainLevels = list(LEVELS)
    RL.valLevels = list(LEVELS)
    schedule = mix_schedule(RL.trainSeedStart, GRIDS, WARM_GRID, WARM)
    numEpisodes = len(schedule)

    agent = DQNAgent(RL)
    collector = Collector(agent, P, RL, learn=True)
    set_agent(agent, RL, explore=True, collector=collector)
    saveDir = make_save_dir(RL, 'mix10x10_20x20')

    with open(os.path.join(saveDir, 'run_info.txt'), 'w', encoding='utf-8') as f:
        f.write(f'route_C 온라인 DQN 학습, 여러 격자 섞기 ({datetime.now():%Y-%m-%d %H:%M})\n')
        f.write(f'에피소드 {numEpisodes}개 x {P.simTime} step, 격자 {GRIDS} (처음 {WARM}개는 {WARM_GRID}), 혼잡 단계 격자마다 1:1:1, '
                f'시드 {RL.trainSeedStart}부터, 학습 시드(신경망 초기값) {RL.torchSeed}\n')
        f.write(f'에피소드 순서: {", ".join(f"{g.split(":")[1]}-{lv}" for g, lv in schedule)}\n')
        f.write(f'검증 평가: {RL.evalEvery} 에피소드마다, 격자 {list(GRIDS)}, 검증 시드 {RL.valSeeds}, 단계 {RL.valLevels}, ε 0\n')
        f.write(f'망 구조 grid:10x10+grid:20x20 (섞음), 흐름 {P.numFlows}개, 측정 흐름 학습 {RL.flowZeroRandomTrain}, 검증 {P.flowZeroTest}\n')
        f.write(f'γ {RL.gamma} 고정, 관측 기한 기준과 홉 보상 기준은 에피소드 격자의 측정 흐름 기한\n')
        f.write('강화학습 설정 (10x10 기준값): ' + ', '.join(f'{k}={v}' for k, v in vars(RL).items()) + '\n')

    logPath = os.path.join(saveDir, 'train_log.csv')
    cols = ['episode', 'grid', 'level', 'seed', 'onTimeRate', 'measuredOnTimeRate', 'lossRate', 'burstCount', 'burstPackets',
            'maxConsecLoss', 'ttlExpired', 'overflow', 'lateDst', 'lateMid', 'backMoves', 'backRate', 'backPackets',
            'epsilon', 'decisions', 'meanLoss', 'transitions', 'bufferSize', 'seconds']
    with open(logPath, 'w', newline='', encoding='utf-8-sig') as f:
        csv.writer(f).writerow(cols)
    evalPath = os.path.join(saveDir, 'eval_log.csv')
    with open(evalPath, 'w', newline='', encoding='utf-8-sig') as f:
        csv.writer(f).writerow(EVAL_COLS + ['grid'])

    recentLoss = []
    later = os.environ.get('MIX_VALIDATE', '1') == '0'   # 기본은 학습 중 검증, 0이면 나중으로 (모델만 저장, python rl/train_mix.py validate 폴더)

    def run_validation(evalIndex, episode):
        if later:
            agent.save(os.path.join(saveDir, f'model_ep{episode}.pt'))
            return
        validate_grids(agent, RL, P, collector, evalIndex, episode, round(float(np.mean(recentLoss)), 5) if recentLoss else '', evalPath)
        recentLoss.clear()

    print(f'저장 폴더: {saveDir}')
    run_validation(0, 0)
    for ep, (grid, level) in enumerate(schedule):
        seed = RL.trainSeedStart + ep
        G = use_grid(P, RL, grid)
        apply_bg_level(P, level)
        P.flowZeroRandom = RL.flowZeroRandomTrain
        sample_hotspots(P, G, seed)
        collector.reset_stats()
        t0 = time.time()
        R = run_isl_sim(P, P.genRate, 0, seed, False)
        collector.finish()
        burst = burst_summary(R.status, P.burstMinLen, R.packetFlow)
        if RL.burstEnabled and collector.numBurstPenalties != burst.burstPackets:
            raise RuntimeError(f'연속 손실 보상 누락: 실제 {collector.numBurstPenalties}, 예상 {burst.burstPackets}')
        row = dict(episode=ep + 1, grid=grid, level=level, seed=seed,
                   onTimeRate=round(float((R.status == 1).mean()) * 100, 2),
                   measuredOnTimeRate=round(float((R.status[R.packetFlow == 0] == 1).mean()) * 100, 2),
                   lossRate=round(float((R.status != 1).mean()) * 100, 2),
                   burstCount=burst.burstCount, burstPackets=burst.burstPackets, maxConsecLoss=burst.maxConsecLoss,
                   epsilon=round(agent.epsilon(), 3), decisions=agent.numDecisions,
                   meanLoss=round(float(np.mean(collector.losses)), 5) if collector.losses else '',
                   transitions=collector.numTransitions, bufferSize=len(agent.buffer), seconds=round(time.time() - t0, 1),
                   **loss_and_back(R))
        if collector.losses:
            recentLoss.append(float(np.mean(collector.losses)))
        with open(logPath, 'a', newline='', encoding='utf-8-sig') as f:
            csv.writer(f).writerow([row[c] for c in cols])
        print(f"[{ep + 1}/{numEpisodes}] {grid} {level:6s} 도착률 {row['onTimeRate']:6.2f}%  ε {row['epsilon']:.3f}  ({row['seconds']}초)")
        if (ep + 1) % RL.saveEvery == 0 and not later:
            agent.save(os.path.join(saveDir, f'model_ep{ep + 1}.pt'))
        if (ep + 1) % RL.evalEvery == 0 or ep + 1 == numEpisodes:
            run_validation((ep + 1 + RL.evalEvery - 1) // RL.evalEvery, ep + 1)

    agent.save(os.path.join(saveDir, 'model_final.pt'))
    print(f'학습 끝: {os.path.join(saveDir, "model_final.pt")}')
    return saveDir


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'validate':   # python rl/train_mix.py validate 학습폴더 [학습폴더 ...]
        for d in a[1:]:
            validate_later(d)
    else:
        train_mix(int(a[0]) if a else 0, int(a[1]) if len(a) > 1 else None)
