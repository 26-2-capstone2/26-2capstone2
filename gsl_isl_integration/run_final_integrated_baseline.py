"""Highest-SNR GSL + real ISL DRA. Never trains or uses Mock ISL."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'gsl_isl_integration'
OUT = HERE / 'results' / 'final_integrated_baseline'
GRIDS = {'6x11': (6, 11), '20x20': (20, 20), '36x36': (36, 36)}


def run(command, log):
    print('RUN:', ' '.join(map(str, command)), flush=True)
    env = dict(os.environ, PYTHONUNBUFFERED='1', GSL_ISL_PROGRESS='1')
    with log.open('w', encoding='utf8') as f:
        result = subprocess.run(list(map(str, command)), cwd=ROOT, env=env,
                                stdout=f, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {log}\n{log.read_text(encoding="utf8")[-5000:]}')


def audit(out):
    """Independent packet-order loss-run recomputation, separate from merger."""
    p = pd.read_csv(out / 'overall_packets.csv').sort_values('packet_id')
    m = pd.read_csv(out / 'overall_metrics.csv').iloc[0]
    assert len(p) == 36000
    assert np.array_equal(p.packet_id.to_numpy(), np.arange(1, 36001))
    lost = p.overall_lost.to_numpy(dtype=bool)
    edges = np.diff(np.r_[False, lost, False].astype(int))
    lengths = np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)
    assert lengths.sum() == m.e2e_lost_packets
    assert m.e2e_delivered_packets + m.e2e_lost_packets == len(p)
    assert (lengths.max() if len(lengths) else 0) == m.e2e_max_consecutive_loss
    for threshold in (2, 3):
        runs = lengths[lengths >= threshold]
        assert len(runs) == m[f'e2e_burst_count_ge{threshold}']
        assert np.isclose(runs.mean() if len(runs) else 0,
                          m[f'e2e_mean_burst_ge{threshold}'], equal_nan=True)
    (out / 'independent_audit.json').write_text(json.dumps({
        'validation': 'PASS', 'packets': len(p),
        'loss_run_thresholds': [2, 3], 'max_loss_run': int(lengths.max()) if len(lengths) else 0
    }, indent=2), encoding='utf8')
    return m.to_dict()


def plot_results(show=False):
    import matplotlib
    if not show:
        matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = 'Malgun Gothic'
    plt.rcParams['axes.unicode_minus'] = False
    rows = []
    for grid in GRIDS:
        path = OUT / grid / 'overall_metrics.csv'
        if path.exists() and (OUT / grid / 'independent_audit.json').exists():
            row = pd.read_csv(path).iloc[0].to_dict()
            rows.append(dict(grid=grid, **row))
    if not rows:
        raise FileNotFoundError('No verified baseline results yet. Run simulations first.')
    table = pd.DataFrame(rows)
    table.to_csv(OUT / 'baseline_summary.csv', index=False, encoding='utf-8-sig')
    fields = [('e2e_burst_count_ge3', '연속 손실 발생 횟수 (3개 이상)', '회'),
              ('e2e_mean_burst_ge3', '평균 연속 손실 길이 (3개 이상)', '패킷'),
              ('e2e_max_consecutive_loss', '최대 연속 손실 개수', '패킷'),
              ('e2e_delivery_rate_pct', '기한 내 도착률', '%')]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, (key, title, unit) in zip(axes.flat, fields):
        values = table[key].to_numpy()
        bars = ax.bar(table.grid, values, color='#2e61a8', width=.55)
        ax.bar_label(bars, labels=[f'{v:.2f}' for v in values], padding=4)
        ax.set(title=title, ylabel=unit)
        ax.set_ylim(0, max(values.max()*1.2, 1))
        ax.grid(axis='y', alpha=.2)
        ax.set_axisbelow(True)
    fig.suptitle('최고 SNR GSL + DRA ISL | 600초 · 60 packets/s · 감쇠 6 dB\n'
                 '위성군별 1회 평가 (GSL seed 20282001 / ISL seed 1 / high background)', fontsize=14)
    fig.text(.5, .01, '성공 = GSL 수신 및 ISL 기한 내 도착 · 별도 E2E Deadline 추가 없음 · 오차막대 없음 (단일 시드)', ha='center', fontsize=10)
    fig.tight_layout(rect=(0, .035, 1, .91))
    fig.savefig(OUT / 'baseline_four_metrics.png', dpi=160)
    fig.savefig(OUT / 'baseline_four_metrics.pdf')
    display = table[['grid']+[x[0] for x in fields]].copy()
    display.columns = ['위성군', '연속 손실 횟수 (≥3)', '평균 연속 손실 길이 (≥3)', '최대 연속 손실 개수', '기한 내 도착률 (%)']
    display.to_csv(OUT / 'baseline_display_table.csv', index=False, encoding='utf-8-sig')
    print(display.to_string(index=False), flush=True)
    if show:
        plt.show()
    else:
        plt.close(fig)


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--grids', nargs='+', choices=GRIDS, default=list(GRIDS))
    ap.add_argument('--pilot', type=float, help='Runtime probe only; never merged into final results')
    ap.add_argument('--show', action='store_true')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.show:
        plot_results(True)
        return
    for grid in args.grids:
        n, s = GRIDS[grid]
        candidates = sorted((HERE / 'results').glob(f'final_gsl_baseline_{grid}_20282001_*'))
        if not candidates:
            raise FileNotFoundError(f'Run run_final_gsl_baseline({n},{s},20282001) in MATLAB first')
        gsl = candidates[-1]
        out = OUT / (f'pilot_{grid}_{args.pilot:g}s' if args.pilot else grid)
        out.mkdir(exist_ok=True)
        if not args.pilot and (out / 'independent_audit.json').exists():
            audit(out)
            print(f'{grid}: reusing verified complete result', flush=True)
            continue
        common = gsl / 'common_packets.csv'
        if args.pilot:
            p = pd.read_csv(common)
            p = p[p.isl_entry_time_s < args.pilot]
            common = out / 'pilot_common_packets.csv'
            p.to_csv(common, index=False)
        start = time.perf_counter()
        run([sys.executable, '-u', HERE/'real_isl.py', '--input', common,
             '--output', out/'isl_packets.csv', '--num-planes', n, '--sats-per-plane', s,
             '--duration-s', args.pilot or 600, '--route', 'routeB', '--seed', 1,
             '--bg-level', 'high'], out/'isl_execution.log')
        elapsed = time.perf_counter()-start
        manifest = dict(grid=grid, gsl_policy='MaxSNR_0dB', isl_route='routeB',
                        duration_s=args.pilot or 600, gsl_seed=20282001, isl_seed=1,
                        background='high', training=False, gsl_run_dir=str(gsl),
                        isl_elapsed_s=elapsed, source_commit='a30500597bfc77fa20ffd9c613e1bb7abbeb3b08',
                        pilot=bool(args.pilot), primary_burst_threshold=3,
                        additional_e2e_deadline=False)
        if not args.pilot:
            run([sys.executable, HERE/'merge_e2e_results.py', '--gsl', gsl/'gsl_all_packets.csv',
                 '--common', common, '--isl', out/'isl_packets.csv', '--output-dir', out],
                out/'merge_verification.log')
            audit(out)
            manifest['validation'] = 'PASS'
        (out/'baseline_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
        print(f'{grid}: completed in {elapsed:.1f}s; output {out}', flush=True)
        if not args.pilot:
            plot_results()


if __name__ == '__main__':
    main()
