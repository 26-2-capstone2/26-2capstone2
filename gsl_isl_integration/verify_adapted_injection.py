
"""Verify real GSL packet injection with an adapted ISL DDQN model."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from real_isl import run_real_isl


ROOT = Path(__file__).resolve().parent.parent

RESULT_ROOT = (
    ROOT
    / 'gsl_isl_integration'
    / 'results'
)

ADAPT_ROOT = (
    RESULT_ROOT
    / 'adapted_models'
    / '6x11'
    / 's0'
    / '20261205_113823_b2ac7e0f'
)

INPUT_FILE = (
    RESULT_ROOT
    / 'static_6x11_DDQN_20282001_20261128_153154_420'
    / 'common_packets.csv'
)

OUTPUT_FILE = (
    ADAPT_ROOT
    / 'verify_adapted_injection'
    / 'isl_packets.csv'
)

DURATION = 10.0
NUM_PLANES = 6
SATS_PER_PLANE = 11
SEED = 1
BG_LEVEL = 'high'


def file_hash(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def main():

    print('=' * 60)
    print('ADAPTED MODEL INJECTION VERIFICATION')
    print('=' * 60)

    # 1. Load adaptation metadata

    metadata_path = (
        ADAPT_ROOT / 'adaptation_metadata.json'
    )

    metadata = json.loads(
        metadata_path.read_text(
            encoding='utf-8'
        )
    )

    model = Path(
        metadata['adapted_model']
    )

    assert model.is_file()
    assert metadata['target_grid'] == '6x11'
    assert metadata['learning_observed']

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(
            f'GSL input CSV not found: {INPUT_FILE}'
        )

    print('Model:', model)
    print('Input:', INPUT_FILE)
    print('Output:', OUTPUT_FILE)

    # 2. Record checkpoint hash before evaluation

    hash_before = file_hash(model)

    # 3. Load expected GSL packets

    source = pd.read_csv(INPUT_FILE)

    expected = source.loc[
        source.generation_time_s < DURATION
    ].sort_values(
        'packet_id'
    ).reset_index(drop=True)

    assert len(expected) > 0

    print(
        'Expected GSL packets:',
        len(expected)
    )

    # 4. Execute adapted routeC model

    start = time.perf_counter()

    result = run_real_isl(
        input_file=INPUT_FILE,
        output_file=OUTPUT_FILE,
        num_planes=NUM_PLANES,
        sats_per_plane=SATS_PER_PLANE,
        duration_s=DURATION,
        route='routeC',
        seed=SEED,
        bg_level=BG_LEVEL,
        model=model
    )

    elapsed = time.perf_counter() - start

    # 5. Verify output structure

    saved = pd.read_csv(OUTPUT_FILE)

    assert len(result) == len(expected)
    assert len(saved) == len(expected)
    assert len(saved.columns) == 22

    assert saved.packet_id.is_unique

    assert np.array_equal(
        saved.packet_id.to_numpy(),
        expected.packet_id.to_numpy()
    )

    assert np.array_equal(
        saved.source_sat_id.to_numpy(),
        expected.source_sat_id.to_numpy()
    )

    print('Packet count and identity: PASS')

    # 6. Verify ISL status

    assert saved.isl_status.isin(
        [1, 2, 3, 4, 5]
    ).all()

    delivered = saved.isl_status == 1

    arrived = saved.isl_status.isin(
        [1, 2]
    )

    assert np.array_equal(
        saved.isl_delivered.to_numpy(),
        delivered.astype(int).to_numpy()
    )

    assert arrived.any(), (
        'No physical arrivals'
    )

    assert saved.loc[
        arrived, 'isl_exit_time_s'
    ].notna().all()

    assert saved.loc[
        ~arrived, 'isl_exit_time_s'
    ].isna().all()

    print('ISL status and arrival consistency: PASS')

    # 7. Verify timestamp decomposition

    assert np.allclose(
        saved.loc[arrived, 'total_delay_ms'],
        saved.loc[arrived, 'gsl_delay_ms']
        + saved.loc[arrived, 'isl_delay_ms'],
        rtol=0,
        atol=1e-7
    )

    assert np.allclose(
        saved.loc[arrived, 'isl_delay_ms'],
        saved.loc[arrived, 'isl_engine_delay_ms']
        + saved.loc[arrived, 'quantization_delay_ms'],
        rtol=0,
        atol=1e-7
    )

    assert (
        saved.loc[arrived, 'isl_delay_ms'] >= 0
    ).all()

    assert (
        saved.quantization_delay_ms >= -1e-7
    ).all()

    assert (
        saved.quantization_delay_ms <= 1.0 + 1e-7
    ).all()

    print('Timestamp and delay decomposition: PASS')

    # 8. Verify on-time packet deadline

    assert (
        saved.loc[delivered, 'isl_engine_delay_ms']
        <= saved.loc[delivered, 'isl_deadline_ms']
        + 1e-7
    ).all()

    print('ISL deadline consistency: PASS')

    # 9. Verify checkpoint file was not modified

    hash_after = file_hash(model)

    assert hash_before == hash_after, (
        'Adapted checkpoint file was modified'
    )

    print('Checkpoint file unchanged: PASS')

    # 10. Calculate verification summary

    total = len(saved)

    delivered_count = int(delivered.sum())

    physical_count = int(arrived.sum())

    lost_count = total - delivered_count

    plr = 100 * lost_count / total

    summary = {
        'grid': '6x11',
        'route': 'routeC',
        'background': BG_LEVEL,
        'duration_s': DURATION,
        'seed': SEED,
        'input_packets': total,
        'on_time_packets': delivered_count,
        'physical_arrivals': physical_count,
        'isl_lost_packets': lost_count,
        'isl_plr_pct': plr,
        'mean_isl_delay_ms': float(
            saved.loc[
                delivered, 'isl_delay_ms'
            ].mean()
        ),
        'mean_e2e_delay_ms': float(
            saved.loc[
                delivered, 'total_delay_ms'
            ].mean()
        ),
        'checkpoint_unchanged': True,
        'elapsed_seconds': elapsed
    }

    summary_path = (
        OUTPUT_FILE.parent
        / 'verification_summary.json'
    )

    summary_path.write_text(
        json.dumps(
            summary,
            indent=2
        ),
        encoding='utf-8'
    )

    print('\n' + '=' * 60)
    print('FINAL VERIFICATION SUMMARY')
    print('=' * 60)

    for key, value in summary.items():

        print(f'{key}: {value}')

    print('\nISL status counts:')

    print(
        saved.isl_status.value_counts()
        .sort_index()
        .to_string()
    )

    print('\nADAPTED MODEL INJECTION: PASS')


if __name__ == '__main__':
    main()
