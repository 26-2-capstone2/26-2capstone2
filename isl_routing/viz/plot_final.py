# 최종 발표 그림 - DRA와 RL(DDQN) 비교 (eval_routes.py 결과 폴더를 읽음, 측정 흐름 기준)
#
# 실행 (isl_routing 폴더에서). 폴더는 eval_routes.py 저장 폴더나 그 위 폴더 (안의 summary.csv를 모두 읽음)
#   python viz/plot_final.py bars  출력.png DRA폴더 RL폴더            -> 단계별 막대 4개: 기한 내 도착률, 최대 연속 손실, 연속 손실 횟수, 손실 패킷 수
#   python viz/plot_final.py runs  출력.png DRA폴더 RL폴더            -> 단계별 연속 손실 길이 분포 (loss_runs.csv 필요, 11/28 이후 평가)
#   python viz/plot_final.py grids 출력.png 이름=DRA폴더,RL폴더 ...   -> 격자별 기한 내 도착률, 최대 연속 손실
#   python viz/plot_final.py curve 출력.png 학습폴더1 학습폴더2 ...   -> 학습 곡선 (검증 기한 내 도착률, 단계별, 시드 평균과 범위)
#   DRA폴더와 RL폴더가 같으면 같은 폴더를 두 번 줌. RL은 학습 시드(C 모델)별 값의 평균 막대, 범위 선
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from sim.run_isl_sim import ROUTE_LABELS
from viz.plot_rl import plt, style_axis
from viz.viz_colors import use_korean_font, viz_colors

LEVELS = ['base', 'high', 'severe']
METRICS = [('onTimeRate', '기한 내 도착률 (%)'), ('maxConsecLoss', '최대 연속 손실 길이 (개)'),
           ('burstCount', '연속 손실 횟수 (번)'), ('lostPackets', '손실 패킷 수 (개)')]
ROUTES = ['routeB', 'routeC']


def read_rows(folder, name):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, '**', name), recursive=True)):
        with open(path, encoding='utf-8-sig') as f:
            part = list(csv.DictReader(f))
        info = os.path.join(os.path.dirname(path), 'run_info.txt')
        m = re.search(r'에피소드 (\d+)개 x (\d+) step', open(info, encoding='utf-8').read()) if os.path.exists(info) else None
        for r in part:
            if not r.get('lostPackets') and m and 'lossRate' in r:   # 11/28 이전 평가: 손실률 x 측정 흐름 패킷 수 (초당 60개)
                r['lostPackets'] = round(float(r['lossRate']) / 100 * int(m.group(1)) * int(m.group(2)) * 60 / 1000)
        rows += part
    return rows


def collect(draFolder, rlFolder):
    # 반환: {(단계, 라우팅): [값 dict, ...]} (RL은 C 모델마다 한 줄)
    out = {}
    for folder, route in ((draFolder, 'routeB'), (rlFolder, 'routeC')):
        for r in read_rows(folder, 'summary.csv'):
            if r['route'] == route:
                out.setdefault((r['level'], route), []).append(r)
    return out


def draw_bars(ax, data, key, C, labels=True):
    levels = [lv for lv in LEVELS if any((lv, rt) in data for rt in ROUTES)]
    w = 0.38
    for i, route in enumerate(ROUTES):
        vals = [[float(r[key]) for r in data.get((lv, route), [])] for lv in levels]
        mean = np.array([np.mean(v) if v else np.nan for v in vals])
        x = np.arange(len(levels)) + (i - 0.5) * w
        err = None
        if any(len(v) > 1 for v in vals):
            err = [[m - min(v) if v else 0 for m, v in zip(mean, vals)], [max(v) - m if v else 0 for m, v in zip(mean, vals)]]
        ax.bar(x, mean, w * 0.92, color=C.series[1] if route == 'routeB' else C.series[0], label=ROUTE_LABELS[route],
               yerr=err, error_kw=dict(ecolor=C.text, capsize=3, linewidth=1))
        if labels:
            fmt = '{:.1f}' if key == 'onTimeRate' else '{:.0f}'
            for xi, m, e in zip(x, mean, err[1] if err else [0] * len(x)):
                if not np.isnan(m):
                    ax.annotate(fmt.format(m), (xi, m + e), xytext=(0, 3), textcoords='offset points',
                                ha='center', fontsize=8, color=C.text)
    ax.set_xticks(range(len(levels)))
    ax.set_xticklabels(levels, color=C.text)
    if key == 'onTimeRate':
        ax.set_ylim(0, 108)
    style_axis(ax, C)


def plot_bars(out, draFolder, rlFolder):
    C = viz_colors(); use_korean_font(C)
    data = collect(draFolder, rlFolder)
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.2))
    fig.patch.set_facecolor('white')
    for ax, (key, title) in zip(axes, METRICS):
        draw_bars(ax, data, key, C)
        ax.set_title(title, loc='left', color=C.text, fontsize=11)
    axes[0].legend(frameon=False, fontsize=9, loc='lower left')
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    return out


def plot_runs(out, draFolder, rlFolder):
    # 연속 손실 길이 분포: x 길이 이상인 손실 구간의 비율 (모든 손실 구간 중, 길이 1 포함)
    C = viz_colors(); use_korean_font(C)
    rows = {}
    for folder, route in ((draFolder, 'routeB'), (rlFolder, 'routeC')):
        for r in read_rows(folder, 'loss_runs.csv'):
            if r['route'] == route:
                rows.setdefault((r['level'], route), []).append(int(r['length']))
    if not rows:
        raise SystemExit('loss_runs.csv가 없음 (11/28 이후 eval_routes.py로 평가한 폴더가 필요)')
    levels = [lv for lv in LEVELS if any((lv, rt) in rows for rt in ROUTES)]
    fig, axes = plt.subplots(1, len(levels), figsize=(5 * len(levels), 4), sharey=True)
    fig.patch.set_facecolor('white')
    for ax, lv in zip(np.atleast_1d(axes), levels):
        for route in ROUTES:
            lens = np.sort(np.array(rows.get((lv, route), [])))
            if not len(lens):
                continue
            x = np.unique(lens)
            y = [(lens >= v).mean() for v in x]
            ax.step(x, y, where='post', linewidth=2, label=ROUTE_LABELS[route],
                    color=C.series[1] if route == 'routeB' else C.series[0])
        ax.set_xscale('log'); ax.set_yscale('log')
        for axis in (ax.xaxis, ax.yaxis):   # 10^-1 지수 표기는 글꼴에 마이너스 기호가 없어 깨짐 -> 1, 0.1처럼 숫자로 씀
            axis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:g}'))
        ax.set_title(lv, loc='left', color=C.text, fontsize=11)
        ax.set_xlabel('연속 손실 길이 (개)', color=C.text)
        style_axis(ax, C)
    np.atleast_1d(axes)[0].set_ylabel('해당 길이 이상 비율', color=C.text)
    np.atleast_1d(axes)[0].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    return out


def plot_grids(out, specs):
    # specs: [(격자 이름, DRA폴더, RL폴더), ...] -> 열 = 격자, 행 = 기한 내 도착률, 최대 연속 손실 길이
    C = viz_colors(); use_korean_font(C)
    keys = METRICS[:2]
    fig, axes = plt.subplots(len(keys), len(specs), figsize=(4.6 * len(specs), 7), sharey='row', squeeze=False)
    fig.patch.set_facecolor('white')
    for j, (name, dra, rl) in enumerate(specs):
        data = collect(dra, rl)
        for i, (key, title) in enumerate(keys):
            draw_bars(axes[i, j], data, key, C)
            if j == 0:
                axes[i, j].set_ylabel(title, color=C.text)
        axes[0, j].set_title(name, loc='left', color=C.text, fontsize=11)
    axes[0, 0].legend(frameon=False, fontsize=9, loc='lower left')
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    return out


def plot_curve(out, trainDirs):
    # 학습 곡선: 에피소드별 검증 기한 내 도착률 (eval_log.csv), 단계별 선 = 학습 시드 평균, 띠 = 시드 범위
    C = viz_colors(); use_korean_font(C)
    logs = []
    for d in trainDirs:
        with open(os.path.join(d, 'eval_log.csv'), encoding='utf-8-sig') as f:
            logs.append(list(csv.DictReader(f)))
    fig, ax = plt.subplots(figsize=(8, 4.5))
    fig.patch.set_facecolor('white')
    for i, lv in enumerate(LEVELS):
        series = [{int(r['episode']): float(r['onTimeRate']) for r in log if r['level'] == lv} for log in logs]
        eps = sorted(set.intersection(*[set(s) for s in series])) if series and all(series) else []
        if not eps:
            continue
        v = np.array([[s[e] for e in eps] for s in series])
        ax.fill_between(eps, v.min(0), v.max(0), color=C.series[i], alpha=0.18, linewidth=0)
        ax.plot(eps, v.mean(0), color=C.series[i], linewidth=2, marker='o', markersize=3, label=lv)
    ax.set_xlabel('에피소드', color=C.text)
    ax.set_ylabel('기한 내 도착률 (%)', color=C.text)
    ax.set_ylim(0, 102)
    ax.legend(frameon=False, fontsize=9, loc='lower right')
    style_axis(ax, C)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == 'curve':   # python viz/plot_final.py curve 출력.png 학습폴더1 학습폴더2 ...
        print(plot_curve(args[1], args[2:]))
        sys.exit()
    if len(args) < 3 or args[0] not in ('bars', 'runs', 'grids'):
        sys.exit(__doc__ or '사용법은 파일 맨 위 주석 참고')
    kind, out = args[0], args[1]
    if kind == 'grids':
        specs = []
        for a in args[2:]:
            name, folders = a.split('=', 1)
            dra, rl = folders.split(',')
            specs.append((name, dra, rl))
        print(plot_grids(out, specs))
    else:
        print((plot_bars if kind == 'bars' else plot_runs)(out, args[2], args[3]))
