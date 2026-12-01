# 학습된 route_C (RL(DDQN)) 모델

| 폴더 | 학습 격자 | 마스크 | State | 보상 | 에피소드 |
| --- | --- | --- | --- | --- | --- |
| `noBack_10x10_1127/s0~s2` | 10x10 | noBack | coarse 15개 | 7차 (도착 +0.5, 단발 -0.1, 연속 -0.2부터 0.1씩 최대 -1.0) | 100 |

- 학습 시드(신경망 초기값) 0, 1, 2. 폴더마다 `model_final.pt`, 학습 조건 `run_info.txt`, 검증 기록 `eval_log.csv`
- 지금 기본값(마스크 noBack, State coarse)과 입력, 마스크가 같아 환경 변수 없이 바로 평가에 씀. 학습 보상만 이전 값
- 새 기본 보상으로 학습한 모델이 나오면 바꿀 예정

평가 예 (isl_routing 폴더에서, 시드 3개 평균):

    python eval_routes.py models/noBack_10x10_1127/s0/model_final.pt,models/noBack_10x10_1127/s1/model_final.pt,models/noBack_10x10_1127/s2/model_final.pt high routeC 20
