# Final integrated baseline: highest-SNR GSL + DRA ISL

This is the baseline companion to `gsl/main_final_integrated_simulation.m`.
The proposed-method files and model weights are preserved. This experiment
uses real `routeB` (DRA), not Mock ISL, and performs no training or adaptation.
Source integration commit: `a30500597bfc77fa20ffd9c613e1bb7abbeb3b08`.

## Open saved graphs and table in MATLAB

Open the repository root, open `main_GSL_ISL_baseline.m`, and press Run:

```matlab
main_GSL_ISL_baseline
```

The default only reads saved results. It does not rerun simulations or export
graphics. PNG/PDF graphs and CSV tables are also available in
`gsl_isl_integration/results/final_integrated_baseline/`.

## Reproduce or resume the simulations

```matlab
main_GSL_ISL_baseline('run')
```

This regenerates highest-SNR GSL packets for all three constellations, checks
12 metrics against the original per-seed MaxSNR reference, and runs the
Python integration. Complete, independently audited ISL results are reused.
To deliberately rerun one grid, move that grid's result folder elsewhere first.

Use Python with numpy, pandas, and matplotlib. Set `GSL_ISL_PYTHON` if necessary.
The default Windows Python candidate is `%LOCALAPPDATA%/Programs/Python/Python313/python.exe`.
MATLAB requires the same environment dependencies as the existing final GSL code.
The shared MAT file supplies the environment configuration only; no DDQN network
is restored, scored, or updated for this baseline.

Python can resume individual grids after the GSL export:

```text
python gsl_isl_integration/run_final_integrated_baseline.py --grids 20x20 36x36
```

## Conditions and metric definitions

| Item | Setting |
|---|---|
| Constellations | 6x11, 20x20, 36x36 |
| Duration | 600 continuous seconds; no segmented resets |
| Measurement packets | 60 packets/s, 160 bytes, 36,000 per grid |
| GSL selection | highest SNR, 0 dB hysteresis, same visibility candidates |
| GSL environment | static front grid, 200/400 km spacing, 6 dB attenuation |
| PHY | unchanged Toolbox-measured QPSK/AR4JA curve |
| GSL evaluation seed | 20282001 |
| ISL routing | routeB, DRA; existing topology, queues, link delays, and deadlines |
| ISL seed / background | 1 / high |
| ISL destination | final grid node `(N-1, M-1)` in zero-based indices |
| Repetitions | one per grid, matching the final integration defaults |
| Success | GSL received AND ISL on-time |
| Additional E2E deadline | none, matching the teammate's integration |
| Primary burst threshold | 3 or more contiguous failed original packet IDs |
| Additional burst statistics | 2 or more, retained for earlier GSL comparisons |
| Mean burst length | arithmetic mean over qualifying runs, in packets |
| Maximum consecutive loss | longest failed run, in packets |

Each grid is a single-seed result, not a ten-seed mean. No confidence interval
or significance claim is inferred from these figures. Loss run length is
measured in generated-packet order, including GSL losses and ISL deadline failures.
At 60 packets/s a length of L packets corresponds to L/60 seconds of generated traffic.

## Files and validation

Each grid contains `isl_packets.csv`, `overall_packets.csv`,
`overall_loss_runs.csv`, `overall_metrics.csv`, `overall_summary.json`,
`baseline_manifest.json`, `independent_audit.json`, and execution logs.
The merger checks packet identity, interfaces, delay arithmetic, and loss accounting.
An independent audit recomputes runs directly from all 36,000 packet outcomes.

`baseline_summary.csv` retains every metric. `baseline_display_table.csv` and
`baseline_four_metrics.png/.pdf` contain the requested four indicators.
Raw GSL exports and reference checks are under `results/final_gsl_baseline_*`.

`pilot_*` folders are short runtime probes only and are excluded from final
tables, graphs, and claims. A pilot is not the first segment of a final run.

The only shared simulator change is optional progress logging, enabled by
`GSL_ISL_PROGRESS=1`. It does not modify routing decisions, random draws, or time steps.
