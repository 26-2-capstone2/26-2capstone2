from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent / 'results'
MANUAL = ROOT / 'real_test_10s'
RUNS = {
    'routeA_off': ('155023_867', 'routeA_off'),
    'routeB_off': ('155112_088', 'routeB_off'),
    'routeC_s0_off': ('155126_817', 'routeC_off'),
    'routeC_s1_off': ('155157_612', 'routeC_off'),
    'routeC_s2_off': ('155223_600', 'routeC_off'),
    'routeA_high': ('160712_695', 'routeA_high'),
    'routeB_high': ('160751_428', 'routeB_high'),
    'routeC_s0_high': ('160422_857', 'routeC_high'),
    'routeC_s1_high': ('160848_321', 'routeC_high'),
    'routeC_s2_high': ('160502_807', 'routeC_high'),
}
FLOATS = {'generation_time_s', 'isl_entry_time_s', 'gsl_delay_ms',
          'isl_delay_ms', 'isl_exit_time_s', 'total_delay_ms',
          'isl_injection_time_s', 'quantization_delay_ms', 'isl_engine_delay_ms',
          'isl_arrival_delay_ms', 'e2e_arrival_delay_ms'}
FLAGS = {'gsl_received', 'isl_delivered', 'overall_delivered', 'overall_lost', 'gsl_on_time', 'isl_physical_arrival'}

def read(path, key):
    df = pd.read_csv(path)
    if df[key].isna().any() or df[key].duplicated().any():
        raise ValueError(f'Invalid key: {path}')
    return df.sort_values(key).reset_index(drop=True)

def compare(a, b, label, columns=None):
    if columns is None:
        if set(a.columns) != set(b.columns):
            raise ValueError(f'{label}: schema mismatch; missing={sorted(set(a.columns)-set(b.columns))}, extra={sorted(set(b.columns)-set(a.columns))}')
        columns = list(a.columns)
    if len(a) != len(b):
        raise ValueError(f'{label}: row count mismatch')
    for c in columns:
        x, y = a[c], b[c]
        if c in FLAGS:
            x = x.astype(str).str.lower().replace({'true':'1','false':'0'})
            y = y.astype(str).str.lower().replace({'true':'1','false':'0'})
            x, y = pd.to_numeric(x), pd.to_numeric(y)
        if c in FLOATS:
            ok = np.isclose(pd.to_numeric(x), pd.to_numeric(y), rtol=0, atol=1e-7, equal_nan=True)
        else:
            ok = (x.eq(y) | (x.isna() & y.isna())).to_numpy()
        if not np.all(ok):
            i = int(np.flatnonzero(~ok)[0])
            raise ValueError(f'{label}: {c}, row {i+1}: {x.iloc[i]} != {y.iloc[i]}')
    print(f'  PASS {label}: {len(a)} rows x {len(columns)} columns')

def verify(name, stamp, suffix):
    folder = ROOT / f'static_6x11_DDQN_20282001_20261201_{stamp}_REAL_{suffix}_10s_seed1'
    a = read(MANUAL / f'{name}.csv', 'packet_id')
    b = read(folder / 'isl_result.csv', 'packet_id')
    common = read(folder / 'common_packets.csv', 'packet_id')
    if len(a) != 593 or len(a.columns) != 22 or len(common.columns) != 9:
        raise ValueError('Unexpected ISL dimensions')
    compare(a, b, 'ISL full result')
    compare(a, common, 'Common input', list(common.columns))
    # Independent E2E reconstruction from the manual ISL result.
    expected = pd.DataFrame({'packet_id': np.arange(1,601), 'generation_time_s': np.arange(600)/60})
    expected = expected.merge(a[['packet_id','gsl_delay_ms','isl_delay_ms','total_delay_ms','isl_status','isl_drop_reason']], on='packet_id', how='left', validate='one_to_one')
    expected['gsl_received'] = expected.isl_status.notna().astype(int)
    expected['isl_delivered'] = expected.isl_status.eq(1).astype(int)
    expected['overall_delivered'] = expected.isl_delivered
    expected['overall_lost'] = 1-expected.overall_delivered
    expected['loss_stage'] = np.where(expected.gsl_received.eq(0),'GSL',np.where(expected.overall_lost.eq(1),'ISL','NONE'))
    expected['isl_physical_arrival'] = expected.isl_status.isin([1,2]).astype(int)
    expected['isl_arrival_delay_ms'] = expected.isl_delay_ms.copy()
    expected['e2e_arrival_delay_ms'] = expected.total_delay_ms.copy()
    expected['isl_drop_reason'] = expected.isl_drop_reason.fillna('NOT_INJECTED')
    expected.loc[expected.overall_lost.eq(1), ['isl_delay_ms','total_delay_ms']] = np.nan
    expected = expected.drop(columns='isl_status')
    actual = read(folder / 'overall_packets.csv', 'packet_id')
    compare(expected, actual, 'E2E full result')
    prior = read(MANUAL / f'{name}_e2e_packets.csv', 'packet_id')
    cols = ['packet_id','gsl_received','isl_delivered','overall_delivered','overall_lost','loss_stage']
    compare(prior, actual, 'Saved manual E2E outcomes', cols)
    edges = np.diff(np.r_[0, expected.overall_lost.to_numpy(), 0])
    starts = np.flatnonzero(edges == 1)+1
    ends = np.flatnonzero(edges == -1)
    runs = pd.DataFrame({'first_packet_id':starts,'last_packet_id':ends,'length':ends-starts+1})
    runs['loss_run_id'] = np.arange(1,len(runs)+1)
    actual_runs = read(folder / 'overall_loss_runs.csv','first_packet_id')
    compare(runs, actual_runs, 'E2E loss runs')
    prior_runs = read(MANUAL / f'{name}_e2e_loss_runs.csv','first_packet_id')
    compare(prior_runs, actual_runs, 'Saved manual loss runs')

if __name__ == '__main__':
    failed = []
    for name,(stamp,suffix) in RUNS.items():
        print(f'\n=== {name} ===')
        try:
            verify(name,stamp,suffix)
        except Exception as exc:
            failed.append(name)
            print(f'  FAIL: {exc}')
    print(f'\nExperiments passed: {len(RUNS)-len(failed)}/{len(RUNS)}')
    if failed:
        print('Failed:', ', '.join(failed))
        raise SystemExit(1)
    print('ALL MATLAB-PYTHON EQUIVALENCE VALIDATIONS PASS')
