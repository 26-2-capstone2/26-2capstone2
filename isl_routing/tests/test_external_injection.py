import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from config_isl import config_isl
from sim.build_grid import build_grid
from sim.flows import make_flows, set_flow_limits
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

ROWS = [
    [1, 0.000, 0.0035, 23, 2, 0, 160, 1, 3.5],
    [3, 0.020, 0.0240, 34, 3, 0, 160, 1, 4.0],
    [5, 0.040, 0.0432, 66, 5, 10, 160, 1, 3.2]
]


class ExternalInjectionTest(unittest.TestCase):

    def make_config(self, num_flows=1):

        with patch.dict(
            os.environ,
            {'ISL_TOPOLOGY': 'iridium'}
        ):
            P = config_isl()

        P.simTime = 100
        P.numEpisodes = 1
        P.numFlows = num_flows
        P.routeName = 'routeA'
        P.bgEnable = False
        P.nodeLogEnable = False

        # Fix the measured flow destination.
        P.flowZeroRandom = 'fixed'

        # Initialize all main traffic flows.
        G = build_grid(P)

        P.mainFlows = make_flows(P, G, 1)

        # Initialize flow-specific deadlines and TTLs.
        set_flow_limits(P, G)

        # Verify the actual number of initialized flows.
        self.assertEqual(
            len(P.mainFlows),
            num_flows
        )

        return P

    def load_packets(self, rows, P):

        with TemporaryDirectory() as tmp:

            path = Path(tmp) / 'packets.csv'

            pd.DataFrame(
                rows, columns=COLUMNS
            ).to_csv(path, index=False)

            return load_external_packets(
                path,
                num_planes=6,
                sats_per_plane=11,
                step_time_s=P.stepTime,
                duration_s=0.1,
                expected_packet_size=160
            )

    def simulate(self, P, rows):

        packets = self.load_packets(rows, P)

        return run_isl_sim(
            P, 60, 0, 1, False,
            external_packets=packets
        )

    def test_basic_injection(self):

        P = self.make_config()

        R = self.simulate(P, ROWS)

        self.assertEqual(R.numPackets, 3)

        np.testing.assert_array_equal(
            R.originalPacketId, [1, 3, 5]
        )

        np.testing.assert_array_equal(
            R.genTime, [5, 25, 45]
        )

        np.testing.assert_array_equal(
            R.status, [1, 1, 1]
        )

    def test_source_and_hops(self):

        P = self.make_config()

        R = self.simulate(P, ROWS)

        np.testing.assert_array_equal(
            R.hops, [13, 12, 0]
        )

        np.testing.assert_array_equal(
            R.endTime - R.genTime,
            [76, 74, 0]
        )

    def test_packet_limits(self):

        P = self.make_config()

        R = self.simulate(P, ROWS)

        np.testing.assert_array_equal(
            R.packetDeadline,
            [118, 115, 0]
        )

        np.testing.assert_array_equal(
            R.packetInitialTtl,
            [26, 24, 0]
        )

    def test_immediate_delivery(self):

        P = self.make_config()

        R = self.simulate(P, [ROWS[2]])

        M = compute_metrics(
            measured_view(R), P
        )

        self.assertEqual(R.status[0], 1)
        self.assertEqual(R.hops[0], 0)

        self.assertEqual(
            R.genTime[0],
            R.endTime[0]
        )

        self.assertEqual(M.avgLatency_ms, 0)
        self.assertEqual(M.avgHops, 0)
        self.assertEqual(M.routeChanges, 0)

    def test_multiple_flows(self):

        P = self.make_config(4)

        R = self.simulate(P, ROWS)

        self.assertEqual(R.numFlows, 4)
        self.assertEqual(R.numPackets, 21)

        counts = np.bincount(
            R.packetFlow,
            minlength=4
        )

        np.testing.assert_array_equal(
            counts, [3, 6, 6, 6]
        )

        self.assertTrue(
            np.all(R.status != 0)
        )

    def test_measured_metadata(self):

        P = self.make_config(4)

        R = self.simulate(P, ROWS)

        # Ensure this test actually uses multiple flows.
        self.assertEqual(R.numFlows, 4)
        self.assertEqual(R.numPackets, 21)

        V = measured_view(R)

        self.assertEqual(V.numPackets, 3)
        self.assertEqual(V.numFlows, 1)

        np.testing.assert_array_equal(
            V.originalPacketId, [1, 3, 5]
        )

        np.testing.assert_array_equal(
            V.packetDeadline, [118, 115, 0]
        )

        np.testing.assert_array_equal(
            V.packetInitialTtl, [26, 24, 0]
        )

        self.assertEqual(
            len(V.externalPackets), 3
        )

    def test_empty_input(self):

        P = self.make_config()

        R = self.simulate(P, [])

        M = compute_metrics(
            measured_view(R), P
        )

        self.assertEqual(R.numPackets, 0)
        self.assertEqual(M.generated, 0)
        self.assertTrue(np.isnan(M.lossRate))
        self.assertTrue(np.isnan(M.onTimeRate))
        self.assertEqual(M.burstCount, 0)
        self.assertEqual(M.throughput_Mbps, 0)

    def test_boundary_packet(self):

        P = self.make_config()

        rows = [
            [
                7, 0.099, 0.103,
                66, 5, 10, 160, 1, 4.0
            ]
        ]

        R = self.simulate(P, rows)

        self.assertEqual(R.numPackets, 1)
        self.assertEqual(R.genTime[0], 104)
        self.assertEqual(R.status[0], 1)

        self.assertEqual(
            R.endTime[0],
            R.genTime[0]
        )


if __name__ == '__main__':
    unittest.main()