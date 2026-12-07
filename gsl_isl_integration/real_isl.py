
"""Run one frozen ISL evaluation using validated GSL packet timestamps."""
import argparse
import os
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ISL = ROOT / 'isl_routing'
sys.path.insert(0, str(ISL))

from config_isl import config_isl, apply_bg_level
from sim.build_grid import build_grid
from sim.flows import make_flows, set_flow_limits
from sim.bg_traffic import sample_hotspots
from sim.external_packets import load_external_packets
from sim.run_isl_sim import run_isl_sim
from analysis.measured import measured_view
from analysis.compute_metrics import compute_metrics


COLUMNS = [
    'packet_id',
    'generation_time_s',
    'isl_entry_time_s',
    'source_sat_id',
    'p_zero_based',
    's_zero_based',
    'packet_size_bytes',
    'gsl_on_time',
    'gsl_delay_ms'
]

REASONS = {
    1: 'NONE',
    2: 'LATE_AT_DST',
    3: 'LATE_MID',
    4: 'QUEUE_OVERFLOW',
    5: 'TTL_EXPIRED'
}


def run_real_isl(
    input_file,
    output_file,
    num_planes=6,
    sats_per_plane=11,
    duration_s=10.0,
    route='routeA',
    seed=1,
    bg_level='off',
    model=None
):
    # -------------------------------------------------
    # 1. Validate integration parameters
    # -------------------------------------------------

    supported_grids = {
        (6, 11),
        (20, 20),
        (36, 36)
    }

    if (num_planes, sats_per_plane) not in supported_grids:
        raise ValueError(
            'Supported grids: 6x11, 20x20, 36x36'
        )

    if not np.isfinite(duration_s) or not 0 < duration_s <= 600:
        raise ValueError(
            'Duration must be in (0, 600] seconds'
        )

    if route not in ('routeA', 'routeB', 'routeC'):
        raise ValueError('Unknown route')

    if bg_level not in ('off', 'base', 'high', 'severe'):
        raise ValueError('Unknown background level')

    if Path(input_file).resolve() == Path(output_file).resolve():
        raise ValueError(
            'Input and output must be different files'
        )

    # -------------------------------------------------
    # 2. Configure satellite topology
    # -------------------------------------------------

    topology = (
        'iridium'
        if (num_planes, sats_per_plane) == (6, 11)
        else f'grid:{num_planes}x{sats_per_plane}'
    )

    with patch.dict(
        os.environ,
        {'ISL_TOPOLOGY': topology}
    ):
        P = config_isl()

    if (P.numPlanes, P.satsPerPlane) != (
        num_planes, sats_per_plane
    ):
        raise RuntimeError('Topology size mismatch')

    # Evaluation is one-way, without additional training.
    P.roundTrip = False

    P.simTime = round(duration_s / P.stepTime)

    if P.simTime < 1 or not np.isclose(
        P.simTime * P.stepTime,
        duration_s,
        rtol=0,
        atol=1e-12
    ):
        raise ValueError(
            'Duration must be an integer number of simulation steps'
        )

    P.numEpisodes = 1
    P.numFlows = 4
    P.flowZeroRandom = 'fixed'
    P.routeName = route
    P.randomSeed = seed
    P.bgScenarioSeed = seed
    P.nodeLogEnable = False
    P.bgScheduleMode = "compact"
    P.bgEnable = bg_level != 'off'

    if P.bgEnable:
        apply_bg_level(P, bg_level)

    # -------------------------------------------------
    # 3. Load actual GSL packets
    # -------------------------------------------------

    packets = load_external_packets(
        input_file,
        num_planes=num_planes,
        sats_per_plane=sats_per_plane,
        step_time_s=P.stepTime,
        duration_s=duration_s,
        expected_packet_size=P.packetSize
    )

    # -------------------------------------------------
    # 4. Build ISL network and traffic flows
    # -------------------------------------------------

    G = build_grid(P)

    if P.bgEnable:
        sample_hotspots(P, G, seed)
    else:
        P.mainFlows = make_flows(P, G, seed)
        set_flow_limits(P, G)

    expected_dst = (
        num_planes - 1,
        sats_per_plane - 1
    )

    if (
        len(P.mainFlows) != 4
        or tuple(P.mainFlows[0][1]) != expected_dst
    ):
        raise RuntimeError(
            'Unexpected main flow configuration'
        )

    # -------------------------------------------------
    # 5. Load frozen DDQN model for routeC
    # -------------------------------------------------

    if route == 'routeC':
        from rl.config_rl import config_rl
        from rl.rl_agent import DQNAgent
        from routing.route_C import set_agent

        if model is None:
            raise ValueError('routeC requires --model')

        model = Path(model).resolve()

        if not model.is_file():
            raise FileNotFoundError(model)

        RL = config_rl(P)

        agent = DQNAgent(RL)
        agent.load(str(model))

        set_agent(
            agent,
            RL,
            explore=False
        )

    # -------------------------------------------------
    # 6. Execute actual ISL simulation
    # -------------------------------------------------

    R = run_isl_sim(
        P,
        P.genRate,
        0,
        seed,
        False,
        external_packets=packets
    )

    V = measured_view(R)

    expected = packets.sort_values(
        'internal_packet_id'
    ).reset_index(drop=True)

    # -------------------------------------------------
    # 7. Validate packet counts and packet identity
    # -------------------------------------------------

    per_flow = (
        (P.simTime - 1)
        * P.genRate
        // round(1 / P.stepTime)
        + 1
    )

    if (
        R.numPackets != len(expected) + 3 * per_flow
        or V.numPackets != len(expected)
    ):
        raise RuntimeError('Packet count mismatch')

    if not np.array_equal(
        np.bincount(R.packetFlow, minlength=4),
        [len(expected)] + [per_flow] * 3
    ):
        raise RuntimeError('Flow count mismatch')

    if not np.array_equal(
        V.originalPacketId,
        expected.packet_id.to_numpy()
    ):
        raise RuntimeError('Original ID mismatch')

    if not np.array_equal(
        V.genTime,
        expected.entry_step.to_numpy()
    ):
        raise RuntimeError('Injection step mismatch')

    if (
        not np.isin(R.status, list(REASONS)).all()
        or np.any(R.endTime < R.genTime)
    ):
        raise RuntimeError('Unfinished or invalid packet')

    if R.bg['srcDrop']:
        raise RuntimeError(
            'Background packet pool exhausted'
        )

    # -------------------------------------------------
    # 8. Construct packet-level output
    # -------------------------------------------------

    st = V.status

    arrived = np.isin(st, [1, 2])

    exit_time = np.where(
        arrived,
        (V.endTime - 1) * P.stepTime,
        np.nan
    )

    result = expected[COLUMNS].copy()

    result['isl_delivered'] = (
        st == 1
    ).astype(int)

    result['isl_delay_ms'] = (
        exit_time - result.isl_entry_time_s
    ) * 1000

    result['isl_exit_time_s'] = exit_time

    result['total_delay_ms'] = (
        exit_time - result.generation_time_s
    ) * 1000

    result['isl_drop_reason'] = [
        REASONS[int(s)] for s in st
    ]

    result['simulation_mode'] = 'REAL'

    result['isl_status'] = st

    result['isl_hops'] = V.hops

    result['isl_deadline_ms'] = (
        V.packetDeadline * P.stepTime * 1000
    )

    result['isl_initial_ttl'] = V.packetInitialTtl

    result['isl_injection_time_s'] = (
        expected.injection_time_s
    )

    result['quantization_delay_ms'] = (
        expected.quantization_delay_ms
    )

    result['isl_engine_delay_ms'] = np.where(
        arrived,
        (V.endTime - V.genTime) * P.stepTime * 1000,
        np.nan
    )

    # -------------------------------------------------
    # 9. Validate delay decomposition
    # -------------------------------------------------

    if not np.allclose(
        result.loc[arrived, 'isl_delay_ms'],
        (
            result.loc[arrived, 'isl_engine_delay_ms']
            + result.loc[arrived, 'quantization_delay_ms']
        ),
        rtol=0,
        atol=1e-7
    ):
        raise RuntimeError(
            'Delay decomposition mismatch'
        )

    # -------------------------------------------------
    # 10. Compute original ISL metrics
    # -------------------------------------------------

    M = compute_metrics(V, P)

    # -------------------------------------------------
    # 11. Save CSV output for MATLAB
    # -------------------------------------------------

    output = Path(output_file)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result.to_csv(
        output,
        index=False,
        na_rep='NaN'
    )

    # -------------------------------------------------
    # 12. Print execution summary
    # -------------------------------------------------

    print('===== REAL ISL RESULT =====')

    print(
        'Topology:', topology,
        'Destination:', expected_dst
    )

    print(
        'Route:', route,
        'Background:', bg_level,
        'Seed:', seed
    )

    print('Flows:', R.flows)

    print(
        'Flow counts:',
        np.bincount(R.packetFlow, minlength=4)
    )

    print(
        'Input packets:', len(expected),
        'Output packets:', len(result)
    )

    print(
        'On-time packets:',
        int((st == 1).sum())
    )

    print(
        'Physical arrivals:',
        int(arrived.sum())
    )

    print(
        'Status counts:',
        {
            k: int((st == k).sum())
            for k in REASONS
        }
    )

    print(
        'ISL PLR (%):',
        M.lossRate * 100
    )

    print(
        'Mean engine latency (ms):',
        M.avgLatency_ms
    )

    print(
        'Mean ISL latency incl. quantization (ms):',
        result.isl_delay_ms.mean()
    )

    print(
        'Max consecutive ISL loss:',
        M.maxConsecLoss
    )

    print(
        'Packet ID / injection / delay validation: PASS'
    )

    print('Output:', output.resolve())

    return result


# -----------------------------------------------------
# Command-line interface
# -----------------------------------------------------

if __name__ == '__main__':

    p = argparse.ArgumentParser(
        description=__doc__
    )

    p.add_argument(
        '--input',
        required=True
    )

    p.add_argument(
        '--output',
        required=True
    )

    p.add_argument(
        '--num-planes',
        type=int,
        default=6
    )

    p.add_argument(
        '--sats-per-plane',
        type=int,
        default=11
    )

    p.add_argument(
        '--duration-s',
        type=float,
        default=10
    )

    p.add_argument(
        '--route',
        choices=['routeA', 'routeB', 'routeC'],
        default='routeA'
    )

    p.add_argument(
        '--seed',
        type=int,
        default=1
    )

    p.add_argument(
        '--bg-level',
        choices=['off', 'base', 'high', 'severe'],
        default='off'
    )

    p.add_argument('--model')

    a = p.parse_args()

    run_real_isl(
        a.input,
        a.output,
        a.num_planes,
        a.sats_per_plane,
        a.duration_s,
        a.route,
        a.seed,
        a.bg_level,
        a.model
    )
