# 학습된 route_C (RL(DDQN)) 모델

| 폴더 | 학습 격자 | 마스크 | State | 보상 | 에피소드 |
| --- | --- | --- | --- | --- | --- |
| `roundTrip_10x10_1204/s0~s2` | 10x10 | noBack | coarse 15개 | 지금 기본값 (도착 +1.0, 단발 -0.3, 연속 -0.4부터 최대 -2.0) | 150 (왕복) |

- 학습 시드(신경망 초기값) 0, 1, 2. 폴더마다 `model_final.pt`, 학습 조건 `run_info.txt`, 검증 기록 `eval_log.csv`
- 학습은 왕복(RL_ROUND_TRIP=1): 12/3 왕복 80 에피소드 모델에서 이어서 150 에피소드까지 (기한, TTL 2배, State 거리는 돌아올 거리까지)
- 평가는 편도라 환경 변수 없이 바로 씀 (마스크, State, 보상 모두 지금 기본값과 같음)
- 10x10 검증 (시드 3개 평균, base/high/severe): 기한 내 도착률 99.1/97.8/67.1 %, 최대 연속 손실 5/8/91개
- 32x32 바로 적용 (적응 없음, 평가 시드 1~5): 기한 내 도착률 78.1/68.5/44.0 % (DRA 56.1/24.3/5.9 %)

평가 예 (isl_routing 폴더에서, 시드 3개 평균):

    python eval_routes.py models/roundTrip_10x10_1204/s0/model_final.pt,models/roundTrip_10x10_1204/s1/model_final.pt,models/roundTrip_10x10_1204/s2/model_final.pt high routeC 20
