# 왕복 학습 (P.roundTrip, 12/3) 확인
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config_isl import config_isl
from rl.config_rl import config_rl
from rl.rl_state import dist_feature, obs_from_sim
from sim.build_grid import build_grid
from sim.run_isl_sim import run_isl_sim


class RoundTripTest(unittest.TestCase):
    def run_sim(self, roundTrip):
        # 6x6, 배경 없음, 측정 흐름 (0,0) -> (5,5) 하나, DRA, 0.3초
        P = config_isl()
        P.numFlows, P.bgEnable, P.simTime, P.routeName = 1, False, 300, 'routeB'
        P.roundTrip = roundTrip
        return run_isl_sim(P, P.genRate, 0, 1, False)

    def test_packet_returns_to_source(self):
        # 빈 망에서 편도 10홉 -> 왕복은 목적지를 찍고 돌아와 20홉, 모두 기한 내 도착
        one, two = self.run_sim(False), self.run_sim(True)
        self.assertTrue((one.status == 1).all())
        self.assertTrue((two.status == 1).all())
        self.assertTrue((one.hops == 10).all())
        self.assertTrue((two.hops == 20).all())
        self.assertTrue(((two.endTime - two.genTime) == 2 * (one.endTime - one.genTime)).all())

    def test_state_distance_includes_return(self):
        # 가는 중: 축마다 남은 칸 + 돌아올 칸 (부호는 지금 목적지 방향), 돌아오는 중(tripExtra 없음)은 그대로
        P = config_isl()
        RL = config_rl(P)
        G = build_grid(P)
        queue = np.zeros(G.numLinks, dtype=int)
        plain = obs_from_sim(1, 0, queue, G, P, RL, 43, 20).values
        G.tripExtra = np.array([5, 5])
        going = obs_from_sim(1, 0, queue, G, P, RL, 43, 20).values
        self.assertAlmostEqual(plain[12], dist_feature(4, RL), places=5)
        self.assertAlmostEqual(going[12], dist_feature(9, RL), places=5)
        self.assertAlmostEqual(going[13], dist_feature(10, RL), places=5)
        np.testing.assert_array_equal(plain[:12], going[:12])


if __name__ == '__main__':
    unittest.main()
