
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from real_isl import run_real_isl


GRIDS = [
    (6, 11),
    (20, 20),
    (36, 36)
]

DURATION = 1.0
RATE = 60
PACKET_COUNT = int(DURATION * RATE)


def make_test_packets(num_planes, sats_per_plane):

    n = PACKET_COUNT

    packet_id = np.arange(1, n + 1)
    generation = np.arange(n) / RATE

    p = np.arange(n) % num_planes
    s = np.arange(n) % sats_per_plane

    source_id = p * sats_per_plane + s + 1

    gsl_delay = np.full(n, 4.0)
    entry_time = generation + gsl_delay / 1000

    return pd.DataFrame({
        'packet_id': packet_id,
        'generation_time_s': generation,
        'isl_entry_time_s': entry_time,
        'source_sat_id': source_id,
        'p_zero_based': p,
        's_zero_based': s,
        'packet_size_bytes': 160,
        'gsl_on_time': 1,
        'gsl_delay_ms': gsl_delay
    })


def verify_grid(num_planes, sats_per_plane, folder):

    name = f'{num_planes}x{sats_per_plane}'

    print('\n' + '=' * 60)
    print(f'TEST GRID: {name}')
    print('=' * 60)

    input_file = folder / f'input_{name}.csv'
    output_file = folder / f'output_{name}.csv'

    packets = make_test_packets(
        num_planes,
        sats_per_plane
    )

    packets.to_csv(input_file, index=False)

    start = time.perf_counter()

    result = run_real_isl(
        input_file=input_file,
        output_file=output_file,
        num_planes=num_planes,
        sats_per_plane=sats_per_plane,
        duration_s=DURATION,
        route='routeA',
        seed=1,
        bg_level='off'
    )

    saved = pd.read_csv(output_file)

    assert len(result) == PACKET_COUNT
    assert len(saved) == PACKET_COUNT
    assert len(saved.columns) == 22

    assert np.array_equal(
        saved.packet_id.to_numpy(),
        packets.packet_id.to_numpy()
    )

    assert np.array_equal(
        saved.source_sat_id.to_numpy(),
        packets.source_sat_id.to_numpy()
    )

    assert saved.isl_status.isin(
        [1, 2, 3, 4, 5]
    ).all()

    assert (
        saved.isl_delivered
        == (saved.isl_status == 1).astype(int)
    ).all()

    arrived = saved.isl_status.isin([1, 2])

    assert arrived.any()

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

    elapsed = time.perf_counter() - start

    return {
        'grid': name,
        'satellites': num_planes * sats_per_plane,
        'input': len(packets),
        'output': len(saved),
        'delivered': int(saved.isl_delivered.sum()),
        'physical_arrivals': int(arrived.sum()),
        'seconds': round(elapsed, 3),
        'result': 'PASS'
    }


def main():

    rows = []

    with tempfile.TemporaryDirectory() as temp:

        folder = Path(temp)

        for num_planes, sats_per_plane in GRIDS:

            row = verify_grid(
                num_planes,
                sats_per_plane,
                folder
            )

            rows.append(row)

    print('\n' + '=' * 60)
    print('FINAL GRID VERIFICATION')
    print('=' * 60)

    print(
        pd.DataFrame(rows).to_string(index=False)
    )

    print('\nALL 3 GRID TESTS: PASS')


if __name__ == '__main__':
    main()
