# 경로 비교 그림 - 같은 혼잡 상황(같은 시드)에서 측정 흐름 패킷 하나의 DRA 경로와 RL(DDQN) 경로를 격자 위에 그림
# 배경 색 = 그 패킷이 출발한 직후 링크 큐 길이 (각 라우팅 실행의 큐)
#
# 실행 (isl_routing 폴더에서, 격자는 ISL_TOPOLOGY, 마스크는 RL_MASK_MODE):
#   python viz/plot_paths.py 출력.png RL모델 단계 시드1,시드2,...
#   -> 시드마다 DRA, RL을 한 번씩 돌려, DRA는 연속 손실 구간 안에서 손실되고 RL은 기한 안에 도착한 패킷 중
#      DRA 손실 구간이 가장 긴 장면을 고름
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable

from analysis.burst_summary import loss_run_lengths
from config_isl import apply_bg_level, config_isl
from sim.bg_traffic import sample_hotspots
from sim.build_grid import build_grid
from sim.run_isl_sim import ROUTE_LABELS, run_isl_sim
from viz.plot_rl import plt
from viz.viz_colors import use_korean_font, viz_colors

STEP = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}   # 방향 -> (p, s) 변화


def run(P, route, seed, agentSet=None):
    P.routeName = route
    if agentSet:
        agentSet()
    G = build_grid(P)
    sample_hotspots(P, G, P.bgScenarioSeed + seed - P.randomSeed)
    return run_isl_sim(P, P.genRate, 0, seed, True), G


def run_lengths_per_packet(st):
    # 패킷마다 자기가 속한 손실 구간 길이 (도착한 패킷은 0)
    out = np.zeros(len(st), dtype=int)
    i = 0
    while i < len(st):
        if st[i] != 1:
            j = i
            while j < len(st) and st[j] != 1:
                j += 1
            out[i:j] = j - i
            i = j
        else:
            i += 1
    return out


def packet_path(R, pid):
    rows = R.decisionLog[R.decisionLog[:, 1] == pid]
    pts = [(int(r[3]), int(r[4])) for r in rows]
    if len(rows):
        dp, ds = STEP[int(rows[-1, 21])]
        pts.append((pts[-1][0] + dp, pts[-1][1] + ds))
    return pts


def draw(ax, R, G, P, pid, path, title, C, cmap, norm):
    t = min(int(R.genTime[pid]) + 20, R.animQueue.shape[1] - 1)   # 출발 20 ms 뒤 큐
    q = R.animQueue[:, t]
    segs, vals = {}, {}
    for l in range(G.numLinks):
        if G.nextP[l] < 0:
            continue
        p, s = np.argwhere(G.linkId == l)[0][:2]
        key = tuple(sorted([(int(p), int(s)), (int(G.nextP[l]), int(G.nextS[l]))]))
        segs[key] = [(key[0][0], -key[0][1]), (key[1][0], -key[1][1])]
        vals[key] = max(vals.get(key, 0), int(q[l]))
    keys = list(segs)
    ax.add_collection(LineCollection([segs[k] for k in keys], colors=cmap(norm([vals[k] for k in keys])), linewidths=4, zorder=1))
    xs, ys = np.meshgrid(range(P.numPlanes), range(P.satsPerPlane))
    ax.scatter(xs.ravel(), -ys.ravel(), s=14, color=C.muted, zorder=2)
    px = [a for a, _ in path]; py = [-b for _, b in path]
    ax.plot(px, py, color=C.text, linewidth=2.5, zorder=3)
    src, dst = P.mainFlows[0]
    ax.scatter([src[0]], [-src[1]], s=140, marker='o', color=C.text, zorder=4)
    ax.scatter([dst[0]], [-dst[1]], s=220, marker='*', color=C.text, zorder=4)
    if R.status[pid] != 1:
        ax.scatter([px[-1]], [py[-1]], s=160, marker='X', color='#d62728', zorder=5)
    ax.set_title(title, loc='left', color=C.text, fontsize=12)
    ax.set_aspect('equal'); ax.axis('off')
    ax.set_xlim(-0.6, P.numPlanes - 0.4); ax.set_ylim(-(P.satsPerPlane - 0.4), 0.6)


def main(out, modelPath, level, seeds):
    from rl.config_rl import config_rl
    from rl.rl_agent import DQNAgent
    from routing.route_C import set_agent
    P = config_isl()
    P.nodeLogEnable = False
    apply_bg_level(P, level)
    P.animDuration = P.simTime + P.maxDrainTime   # 에피소드 전체 큐 기록
    RL = config_rl(P)
    agent = DQNAgent(RL); agent.load(modelPath)
    best = None
    for seed in seeds:
        RB, G = run(P, 'routeB', seed)
        RC, _ = run(P, 'routeC', seed, lambda: set_agent(agent, RL, explore=False))
        idB, idC = np.flatnonzero(RB.packetFlow == 0), np.flatnonzero(RC.packetFlow == 0)
        n = min(len(idB), len(idC))   # 측정 흐름 패킷은 생성 순서가 같음 (같은 시드, 같은 생성 간격)
        runB = run_lengths_per_packet(RB.status[idB[:n]])
        ok = (runB >= P.burstMinLen) & (RC.status[idC[:n]] == 1)
        if ok.any():
            i = int(np.flatnonzero(ok)[np.argmax(runB[ok])])
            if best is None or runB[i] > best[0]:
                best = (int(runB[i]), seed, i, RB, RC, G, list(P.mainFlows))
        print(f'시드 {seed}: DRA 최대 연속 손실 {int(runB.max()) if n else 0}, 장면 후보 {int(ok.sum())}개')
    if best is None:
        sys.exit('DRA는 연속 손실, RL은 도착한 장면이 없음 (다른 시드나 단계로)')
    runLen, seed, i, RB, RC, G, flows = best
    P.mainFlows = flows
    C = viz_colors(); use_korean_font(C)
    cmap = LinearSegmentedColormap.from_list('q', ['#d9d9d9', '#ffd54f', '#f57c00', '#c62828'])
    norm = Normalize(0, P.queueMax)
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.4))
    fig.patch.set_facecolor('white')
    for ax, R, route in ((axes[0], RB, 'routeB'), (axes[1], RC, 'routeC')):
        pid = int(np.flatnonzero(R.packetFlow == 0)[i])
        draw(ax, R, G, P, pid, packet_path(R, pid), ROUTE_LABELS[route], C, cmap, norm)
    cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes, fraction=0.025, pad=0.02)
    cb.set_label('큐 길이 (개)', color=C.text)
    fig.savefig(out, dpi=200, bbox_inches='tight')
    print(f'{out} (시드 {seed}, {level}, 측정 흐름 {i}번째 패킷, DRA 손실 구간 {runLen}개)')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 4:
        sys.exit('사용법: python viz/plot_paths.py 출력.png RL모델 단계 시드1,시드2,...')
    main(a[0], a[1], a[2], [int(x) for x in a[3].split(',')])
