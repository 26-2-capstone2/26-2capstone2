# 여러 격자 섞기 학습 (rl/train_mix.py)의 에피소드 순서 확인
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rl.train_mix import mix_schedule


class TrainMixTest(unittest.TestCase):
    def test_schedule(self):
        s = mix_schedule(1001)
        self.assertEqual(len(s), 90)
        self.assertTrue(all(g == 'grid:10x10' for g, _ in s[:10]))                      # 처음 10개는 10x10
        self.assertEqual(Counter(g for g, _ in s), {'grid:10x10': 45, 'grid:20x20': 45})
        for g in ('grid:10x10', 'grid:20x20'):                                            # 격자마다 base:high:severe = 1:1:1
            self.assertEqual(Counter(lv for gg, lv in s if gg == g), {'base': 15, 'high': 15, 'severe': 15})
        self.assertEqual(s, mix_schedule(1001))                                           # 같은 시드면 같은 순서
        self.assertIn('grid:20x20', {g for g, _ in s[10:30]})                             # 뒤쪽은 실제로 섞임


    def test_loss_and_back(self):
        # 패킷 7: 우 -> 좌 (왕복 1번) -> 우 (또 왕복), 패킷 8: 상 -> 상 (왕복 아님). 기록 순서가 섞여도 패킷별 시각 순으로 셈
        import numpy as np
        from types import SimpleNamespace
        from rl.train_mix import loss_and_back
        L = np.zeros((5, 24))
        for i, (t, p, d) in enumerate([(0, 7, 4), (1, 8, 1), (2, 7, 3), (3, 8, 1), (4, 7, 4)]):
            L[i, 0], L[i, 1], L[i, 21] = t, p, d
        R = SimpleNamespace(decisionLog=L[[0, 2, 1, 4, 3]], status=np.array([1, 5, 4, 5, 2]), packetFlow=np.zeros(5, dtype=int))
        out = loss_and_back(R)
        self.assertEqual((out['backMoves'], out['backPackets'], out['backRate']), (2, 1, 40.0))
        self.assertEqual((out['ttlExpired'], out['overflow'], out['lateDst'], out['lateMid']), (2, 1, 1, 0))


    def test_reward_v2_and_back_penalty(self):
        # 12/1 기본 보상: 도착 +1.0, 단발 -0.3, 연속 -0.4부터 0.2씩 최대 -2.0 (거리 기반 보상, 왕복 벌점 없음)
        from config_isl import config_isl
        from rl.config_rl import config_rl
        from rl.rl_reward import burst_reward, hop_reward, terminal_reward
        P = config_isl()
        RL = config_rl(P)
        self.assertEqual((RL.stateMode, RL.obsDim, RL.maskMode), ('coarse', 15, 'noBack'))
        self.assertFalse(hasattr(RL, 'rewardDist') or hasattr(RL, 'rewardBack'))
        self.assertEqual((terminal_reward(1, RL), terminal_reward(5, RL)), (1.0, -0.3))
        self.assertAlmostEqual(burst_reward(3, P, RL), -0.4)
        self.assertAlmostEqual(burst_reward(4, P, RL), -0.6)
        self.assertAlmostEqual(burst_reward(30, P, RL), -2.0)
        self.assertAlmostEqual(hop_reward(7, 0, P, RL), -7 / RL.rewardHopScale)


if __name__ == '__main__':
    unittest.main()
