# 26-2capstone2 — GSL-ISL

## 최종 GSL-ISL 통합 시뮬레이터 — 2026-12-05

MATLAB 기반 GSL(Ground-to-Satellite Link) 시뮬레이터와
Python 기반 ISL(Inter-Satellite Link) 시뮬레이터를
하나의 실행 환경으로 통합하였다.

기존 GSL 및 ISL의 핵심 강화학습 알고리즘을 유지하면서
MATLAB에서 전체 통합 과정을 자동으로 실행할 수 있도록 구성하였다.

### 주요 기능

- GSL 10×10 사전 학습 DDQN 모델 동결 평가
- ISL 10×10 사전 학습 DDQN 모델의 대상 위성군별 적응 학습
- MATLAB-Python 자동 연동
- 실제 GSL 수신 패킷의 ISL 주입 및 라우팅
- 600초 연속 통합 시뮬레이션
- GSL, ISL, E2E 패킷 손실률 및 지연시간 분석
- 원본 패킷 ID 기반 연속 손실 분석
- Compact Background Schedule 기반 메모리 최적화
- 결과 자동 저장 및 MATLAB 시각화
- Run, Resume, Show 모드 지원

### 전체 실행 구조

```mermaid
flowchart TD
    A[MATLAB 통합 실행] --> B[GSL Frozen DDQN 평가]
    B --> C[Common Packet CSV]
    C --> D[ISL DDQN 적응 학습]
    D --> E[실제 Python ISL 라우팅]
    E --> F[ISL Packet CSV]
    F --> G[E2E 결과 병합 및 검증]
    G --> H[MATLAB 결과 분석 및 시각화]
```

### 지원 위성군

| 위성군 | 궤도면 수 | 궤도면당 위성 수 | 전체 위성 수 |
|---|---:|---:|---:|
| 6×11 | 6 | 11 | 66 |
| 20×20 | 20 | 20 | 400 |
| 36×36 | 36 | 36 | 1296 |

### 실행 환경

- MATLAB R2026b
- Python 3.13.12
- NumPy 2.2.6
- pandas 2.2.3
- PyTorch 2.9.0+cpu
- Windows 11 Pro

위 환경에서 세 위성군의 최종 통합 평가를 검증하였다.

### 설치 및 실행 방법

최종 통합 코드는 다음 브랜치에 포함되어 있다.

```text
feature/gsl-isl-python-integration
```

Git Bash 또는 터미널에서 프로젝트를 다운로드한다.

```bash
git clone -b feature/gsl-isl-python-integration https://github.com/26-2capstone2/26-2capstone2.git
cd 26-2capstone2
```

Python 의존성을 설치한다.

```bash
python -m pip install -r gsl_isl_integration/requirements.txt
```

MATLAB의 현재 폴더를 저장소 루트 폴더로 설정한 후 실행한다.

```matlab
addpath(fullfile(pwd, 'gsl'));
```

6×11 위성군:

```matlab
R6 = main_final_integrated_simulation(6, 11);
```

20×20 위성군:

```matlab
R20 = main_final_integrated_simulation(20, 20);
```

36×36 위성군:

```matlab
R36 = main_final_integrated_simulation(36, 36);
```

각 명령어는 독립적인 전체 통합 평가를 수행한다.

GSL 평가부터 ISL 적응 학습, 실제 ISL 라우팅,
E2E 성능 지표 계산 및 결과 시각화까지 자동으로 수행한다.

대규모 위성군에서는 실행에 수 시간이 소요될 수 있다.

### 저장 결과 다시 불러오기

기존 실행 결과가 있는 경우 Show 모드를 사용하여
추가 학습 및 시뮬레이션 없이 결과를 확인할 수 있다.

```matlab
S6 = main_final_integrated_simulation( ...
    6, 11, ...
    'Mode', 'show', ...
    'ExistingRunDir', R6.outputDir, ...
    'ShowPlots', true);
```

기존 MATLAB 결과 변수가 없는 경우에는
저장된 integrated 결과 폴더의 실제 경로를 직접 지정한다.

### 최종 통합 검증 결과

검증 일자: 2026-12-05

공통 평가 설정:

- 평가 시간: 600초
- 패킷 생성률: 60 packets/s
- 패킷 크기: 160 bytes
- 생성 패킷 수: 36,000개
- GSL 평가 시드: 20282001
- ISL 평가 시드: 1
- ISL 모델 시드: 0
- ISL 적응 학습: 5 에피소드
- ISL 라우팅: routeC (DDQN)
- 배경 트래픽: high

| 성능 지표 | 6×11 | 20×20 | 36×36 |
|---|---:|---:|---:|
| 생성 패킷 | 36000 | 36000 | 36000 |
| GSL 수신 패킷 | 33655 | 34317 | 34366 |
| GSL PLR (%) | 6.5139 | 4.6750 | 4.5389 |
| ISL PLR (%) | 16.1700 | 22.0940 | 10.8334 |
| E2E 전달 성공 | 28213 | 26735 | 30643 |
| E2E 손실 | 7787 | 9265 | 5357 |
| E2E 전달률 (%) | 78.3694 | 74.2639 | 85.1194 |
| E2E PLR (%) | 21.6306 | 25.7361 | 14.8806 |
| 평균 E2E 성공 지연 (ms) | 96.63 | 194.97 | 302.26 |
| 최대 E2E 연속 손실 | 156 | 94 | 96 |
| 최종 통합 검증 | PASS | PASS | PASS |
| 저장 결과 재호출 | PASS | PASS | PASS |

6×11은 Run 및 Resume 방식으로 최종 평가를 완료하였으며,
20×20과 36×36은 전체 Run 방식으로 완료하였다.

세 위성군 모두 패킷 ID, 패킷 수 보존, 지연시간 일관성,
E2E 결과 병합 및 저장 결과 재호출 검증을 통과하였다.

### 메모리 최적화

대규모 위성군의 600초 연속 ISL 평가를 위해
Compact Background Schedule을 적용하였다.

| 위성군 | 기존 Dense 배열 요구량 | Compact 배열 크기 | 절감률 |
|---|---:|---:|---:|
| 6×11 | 180.61 GB | 0.177 GB | 99.9020% |
| 20×20 | 1188.99 GB | 1.156 GB | 99.9027% |
| 36×36 | 4014.87 GB | 3.861 GB | 99.9038% |

위 수치는 배경 트래픽 스케줄 배열 기준이며,
전체 프로그램의 실제 최대 메모리 사용량을 의미하지 않는다.

6×11의 60초 평가에서 기존 Dense 방식과 Compact 방식의
ISL 패킷 결과 CSV가 동일함을 검증하였다.

### 결과 저장

최종 통합 평가 결과는 다음 폴더 아래에 저장된다.

```text
gsl_isl_integration/results/
```

주요 결과 파일:

- common_packets.csv
- isl_packets.csv
- overall_packets.csv
- overall_metrics.csv
- overall_loss_runs.csv
- overall_summary.json
- integration_manifest.json
- final_integrated_result.mat
- final_integrated_result.fig
- final_integrated_result.png

그래프 파일은 ShowPlots 옵션을 활성화한 경우 생성된다.

실험 결과 및 적응 학습 모델은 GitHub에 자동으로
업로드되지 않으므로 필요한 경우 별도로 백업한다.

### 검증 범위 및 한계

- 위 결과는 각 위성군의 기본 시드 조합에서 수행한
  단일 통합 평가 결과이다.
- 통계적으로 일반화된 위성군별 성능 비교는 수행하지 않았다.
- ISL 적응 학습이 모든 위성군에서 성능 향상을 보장하지 않는다.
- 별도의 통합 E2E deadline은 적용하지 않았다.
- 다른 PC에서의 전체 600초 독립 재현성은 추가 검증이 필요하다.
- 기존 적응 모델을 다른 PC에서 재사용하는 경우
  메타데이터에 기록된 절대 경로를 확인해야 한다.

### 상세 실행 매뉴얼

[GSL-ISL 최종 통합 실행 매뉴얼](gsl_isl_integration/README.md)

설치 환경, 실행 옵션, Run/Resume/Show 모드,
모델 적용 방식, 공통 패킷 인터페이스, 성능 지표,
메모리 최적화 및 결과 파일에 대한 상세 설명을 제공한다.

---

## 기존 GSL 개별 시뮬레이터

아래 내용은 GSL 개별 시뮬레이터의 기존 실행 방법과
개발 이력이다. 최종 GSL-ISL 통합 실행과 구분한다.

### 최신 MATLAB 코드 — 2026-11-23

GSL 브랜치의 `gsl` 폴더를 MATLAB 현재 폴더로 설정하고 실행한다.

```matlab
R = main_gsl_ddqn_6x11;
```

6×11 위성군·환경감쇠 6 dB에서 최근 최대 5초 SNR 변화 추세를 입력으로 사용하는 후보별 Double DQN이다. 100개 에피소드 학습 후 학습에 쓰지 않은 시드 10개로 평가하며, 후보 SNR 표와 1~10회 패킷 재생 창을 제공한다. 범위는 지상국→선택된 첫 수신 위성까지만이다.

GitHub에는 코드와 실행에 필요한 PHY 표만 포함한다. 저장 결과가 없는 첫 실행은 학습·평가를 수행하므로 시간이 걸린다. 이후에는 해당 PC에 저장된 결과를 연다. 기존 방식·최대 SNR과 동일 시드 비교는 아직 하지 않았으므로 개선율은 확정하지 않는다.

[6×11 DDQN 실행·설정·검증](gsl/ddqn_6x11/README.md)

### 이전 실행 파일

- `main_gsl_three_constellations`: 6×11 / 20×20 / 36×36, 세 정책 비교. [설명](gsl/three_constellations/README_GSL_THREE.md)
- `main_gsl_toolbox_simulation`: 단일 위성군, 툴박스 PHY, 환경감쇠 슬라이더. [PHY 설명](gsl/README_TOOLBOX_PHY.md)
- `main_gsl_simulation`: 기존 JPL PHY 비교.
