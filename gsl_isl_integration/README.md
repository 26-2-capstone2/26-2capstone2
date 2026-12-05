# GSL-ISL Final Integrated Simulation

최종 GSL-ISL 통합 시뮬레이터
Final Integration Version — 2026.12.05

## 1. 프로젝트 개요

본 프로젝트는 MATLAB 기반 GSL(Ground-to-Satellite Link)
시뮬레이터와 Python 기반 ISL(Inter-Satellite Link)
시뮬레이터를 하나의 실행 환경으로 통합한 시스템이다.

MATLAB의 최종 통합 실행 함수에서 GSL 평가, ISL 모델 적응 학습,
실제 ISL 라우팅, E2E 결과 분석 및 시각화를 자동으로 수행한다.

기존 Mock ISL 기반 통합과 달리 실제 Python ISL 시뮬레이터를
사용하여 패킷의 전달, 손실, 지연 및 연속 손실을 평가한다.

### 주요 기능

- MATLAB-Python 자동 연동
- 최종 GSL DDQN 학습 모델 복원 및 동결 평가
- ISL DDQN 사전 학습 모델 복원
- 대상 위성군별 ISL 적응 학습
- 실제 GSL 수신 패킷의 ISL 주입
- 패킷별 ISL 출발 위성 및 주입 시각 설정
- 원본 패킷 ID 유지
- 600초 연속 시뮬레이션
- GSL, ISL, E2E 패킷 손실률 분석
- 패킷 지연시간 및 연속 손실 분석
- Compact Background Schedule 기반 메모리 최적화
- 결과 자동 저장 및 MATLAB 시각화
- Run, Resume, Show 실행 모드 지원

기존 GSL 및 ISL의 핵심 강화학습 알고리즘과 보상 함수는
유지하며, 통합 실행 및 패킷 교환 인터페이스를 구성하였다.

## 2. 지원 위성군

| 위성군 | 궤도면 수 | 궤도면당 위성 수 | 전체 위성 수 |
|---|---:|---:|---:|
| 6x11 | 6 | 11 | 66 |
| 20x20 | 20 | 20 | 400 |
| 36x36 | 36 | 36 | 1296 |

GSL과 ISL의 사전 학습 모델은 모두 10x10 위성군을 기반으로 한다.

GSL은 대상 위성군에서 추가 학습 없이 평가하며,
ISL은 대상 위성군에 대한 적응 학습 후 평가한다.

## 3. 전체 시스템 구조

```mermaid
flowchart TD
    A[MATLAB Final Integration Entry] --> B[GSL Frozen DDQN Evaluation]
    B --> C[Common Packet CSV]
    C --> D[ISL DDQN Model Adaptation]
    D --> E[Real Python ISL Simulation]
    E --> F[ISL Packet Result CSV]
    F --> G[E2E Packet Merge and Validation]
    G --> H[MATLAB Result Import]
    H --> I[Metrics and Visualization]
    H --> J[CSV JSON MAT FIG PNG]
```

전체 실행 순서는 다음과 같다.

1. Python 실행 환경 확인
2. 최종 GSL 모델 복원 및 평가
3. GSL 수신 패킷 CSV 생성
4. 대상 위성군에 대한 ISL 모델 적응 학습
5. 실제 ISL 시뮬레이션 실행
6. GSL 및 ISL 패킷 결과 병합
7. E2E 성능 지표 계산 및 검증
8. MATLAB 결과 저장 및 시각화

## 4. 주요 파일 구조

```text
26-2capstone2/
|
|-- gsl/
|   |-- main_final_integrated_simulation.m
|   |-- run_final_gsl.m
|   |-- final_10x10_1204/
|   |-- phy_toolbox/
|
|-- gsl_isl_integration/
|   |-- README.md
|   |-- requirements.txt
|   |-- adapt_isl_model.py
|   |-- real_isl.py
|   |-- merge_e2e_results.py
|   |-- results/
|
|-- isl_routing/
|   |-- requirements.txt
|   |-- models/
|   |   |-- roundTrip_10x10_1204/
|   |-- sim/
|   |   |-- run_isl_sim.py
|   |   |-- bg_event_compact.py
|   |-- rl/
|   |-- routing/
|   |-- analysis/
|
|-- README.md
```

results 폴더는 실행 과정에서 생성되며 Git 추적 대상에서 제외된다.

## 5. 실행 환경

### 5.1 검증 환경

| 항목 | 버전 |
|---|---|
| OS | Windows 11 Pro |
| MATLAB | R2026b |
| Python | 3.13.12 |
| NumPy | 2.2.6 |
| pandas | 2.2.3 |
| PyTorch | 2.9.0+cpu |
| Matplotlib | 3.10.6 |
| Pillow | 11.3.0 |

CPU 기반 Python 환경에서 세 위성군의 최종 통합 실행을 검증하였다.

GPU는 필수 조건이 아니다.

### 5.2 MATLAB Toolbox

검증 환경에 설치된 Toolbox는 다음과 같다.

- Aerospace Toolbox
- Communications Toolbox
- DSP System Toolbox
- Deep Learning Toolbox
- Signal Processing Toolbox

위 목록은 검증 환경에 설치된 Toolbox이며,
최소 필수 Toolbox 조합을 독립적으로 검증한 것은 아니다.

최종 통합 실행 함수는 Java가 로드되지 않은 환경에서도
동작하도록 구성하였다.

### 5.3 Python 의존성

통합 프로젝트의 requirements.txt는 기존 ISL 프로젝트의
requirements.txt를 포함한다.

NumPy, pandas 및 PyTorch는 검증된 핵심 버전을 지정한다.

## 6. 설치 방법

### 6.1 프로젝트 다운로드

Git Bash 또는 터미널에서 실행한다.

```bash
git clone -b feature/gsl-isl-python-integration https://github.com/26-2capstone2/26-2capstone2.git
cd 26-2capstone2
```

저장소 접근 권한이 필요할 수 있다.

이미 저장소를 내려받은 경우 해당 통합 브랜치로 이동한다.

### 6.2 Python 패키지 설치

저장소 루트 폴더에서 실행한다.

```bash
python -m pip install -r gsl_isl_integration/requirements.txt
```

CPU 전용 PyTorch를 사용하려면 다음과 같이 설치할 수 있다.

```bash
python -m pip install torch==2.9.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r gsl_isl_integration/requirements.txt
```

운영체제 및 Python 버전에 따라 설치 가능한 패키지가
달라질 수 있으므로 검증된 Python 버전 사용을 권장한다.

### 6.3 Python 환경 확인

```bash
python --version
python -c "import numpy, pandas, torch; print(numpy.__version__, pandas.__version__, torch.__version__)"
python -m pip check
```

### 6.4 MATLAB 실행 경로 설정

MATLAB의 현재 폴더를 저장소 루트 폴더로 설정한다.

MATLAB 명령 창에서 실행한다.

```matlab
addpath(fullfile(pwd, 'gsl'));
```

최종 실행 함수의 위치를 확인한다.

```matlab
which main_final_integrated_simulation
```

### 6.5 Python 실행 파일 직접 지정

MATLAB에서 기본 Python 실행 파일을 찾지 못하는 경우,
GSL_ISL_PYTHON 환경 변수를 설정한다.

```matlab
setenv('GSL_ISL_PYTHON', 'C:\Path\To\python.exe');
```

위 경로는 예시이며 실제 Python 실행 파일 경로로 변경해야 한다.

## 7. 최종 통합 시뮬레이터 실행

### 7.1 Run 모드

MATLAB 명령 창에서 다음 명령어를 실행한다.

6x11 위성군:

```matlab
R6 = main_final_integrated_simulation(6, 11);
```

20x20 위성군:

```matlab
R20 = main_final_integrated_simulation(20, 20);
```

36x36 위성군:

```matlab
R36 = main_final_integrated_simulation(36, 36);
```

Run 모드는 기본적으로 GSL 평가, ISL 적응 학습,
600초 ISL 평가 및 E2E 통합을 모두 수행한다.

실행 결과는 반환 구조체와 결과 폴더에 저장된다.

### 7.2 실행 옵션

```matlab
R = main_final_integrated_simulation( ...
    6, 11, ...
    'Mode', 'run', ...
    'GSLSeed', 20282001, ...
    'ISLSeed', 1, ...
    'ModelSeed', 0, ...
    'AdaptEpisodes', 5, ...
    'RoundTripAdaptation', false, ...
    'Background', 'high', ...
    'ShowPlots', true);
```

| 옵션 | 기본값 | 설명 |
|---|---|---|
| Mode | run | 실행 모드 |
| GSLSeed | 20282001 | GSL 평가 시드 |
| ISLSeed | 1 | ISL 평가 시드 |
| ModelSeed | 0 | ISL 사전 학습 모델 선택 |
| AdaptEpisodes | 5 | ISL 적응 학습 에피소드 수 |
| RoundTripAdaptation | false | 왕복 적응 학습 여부 |
| Background | high | 배경 트래픽 수준 |
| ExistingRunDir | 빈 문자열 | 기존 결과 폴더 |
| AdaptedModel | 빈 문자열 | 기존 적응 모델 경로 |
| ShowPlots | true | 결과 그래프 생성 여부 |

기본 설정을 기준으로 최종 600초 통합 평가를 검증하였다.

### 7.3 Resume 모드

기존 GSL 평가 결과 및 적응 학습 모델을 재사용하여
ISL 평가와 E2E 통합을 다시 실행할 수 있다.

```matlab
runDir = '기존 GSL 결과 폴더의 실제 경로';
modelFile = '기존 적응 학습 model_final.pt의 실제 경로';

R = main_final_integrated_simulation( ...
    6, 11, ...
    'Mode', 'resume', ...
    'ExistingRunDir', runDir, ...
    'AdaptedModel', modelFile, ...
    'ShowPlots', true);
```

ExistingRunDir에는 final_gsl로 시작하는 GSL 결과 폴더를 지정한다.

AdaptedModel에는 해당 위성군과 실행 설정에 일치하는
적응 학습 모델 파일을 지정한다.

Resume 모드는 중단된 ISL 내부 시뮬레이션 상태를 복원하는
체크포인트 재개 방식이 아니다.

기존 GSL 결과와 적응 모델을 재사용하되,
ISL 시뮬레이션은 처음부터 다시 실행한다.

### 7.4 Show 모드

저장된 결과를 추가 학습이나 시뮬레이션 없이 불러온다.

```matlab
S = main_final_integrated_simulation( ...
    6, 11, ...
    'Mode', 'show', ...
    'ExistingRunDir', R6.outputDir, ...
    'ShowPlots', true);
```

MATLAB 작업 공간에 기존 결과 변수가 없는 경우,
저장된 integrated 결과 폴더의 실제 경로를 직접 지정한다.

```matlab
resultDir = '기존 integrated 결과 폴더의 실제 경로';

S = main_final_integrated_simulation( ...
    6, 11, ...
    'Mode', 'show', ...
    'ExistingRunDir', resultDir, ...
    'ShowPlots', false);
```

Show 모드에서는 결과가 생성된 위성군과 GSLSeed를
일치시켜야 한다.

ShowPlots를 false로 설정하면 그래프를 다시 생성하지 않는다.

## 8. 모델 적용 방식

### 8.1 GSL 모델

최종 GSL 모델 경로:

```text
gsl/final_10x10_1204/results/
20261204_162135_375/agent_10x10_0100.mat
```

주요 설정:

- 학습 위성군: 10x10
- 학습 에피소드: 100
- 정책: Quadratic DDQN
- Q margin: 0.02
- 대상 위성군: 6x11, 20x20, 36x36
- 추가 학습 없이 동결 평가

최종 GSL 평가에서는 기존 학습 모델의 온라인 네트워크,
타깃 네트워크 및 학습 업데이트 횟수가 변경되지 않는지
검증한다.

기존 GSL 기준 결과의 12개 성능 지표와 비교한다.

### 8.2 ISL 모델

사전 학습 모델 경로:

```text
isl_routing/models/roundTrip_10x10_1204/s0/model_final.pt
isl_routing/models/roundTrip_10x10_1204/s1/model_final.pt
isl_routing/models/roundTrip_10x10_1204/s2/model_final.pt
```

주요 설정:

- 사전 학습 위성군: 10x10
- 사전 학습 에피소드: 150
- 라우팅 정책: routeC (DDQN)
- 기본 모델 시드: 0
- 기본 적응 학습 에피소드: 5
- 기본 적응 방식: 편도
- 최종 평가 시 탐험 비활성화

대상 위성군별 적응 학습 모델은 별도의 결과 폴더에 저장한다.

기존 사전 학습 모델 파일은 덮어쓰지 않는다.

적응 학습 결과와 관련 메타데이터를 검증한 후
실제 ISL 평가에 사용한다.

## 9. 기본 시뮬레이션 설정

| 항목 | 설정 |
|---|---|
| 평가 시간 | 600초 |
| 패킷 생성률 | 60 packets/s |
| 패킷 크기 | 160 bytes |
| 전체 측정 대상 패킷 | 36000 |
| GSL 환경감쇠 | 6 dB |
| GSL Q margin | 0.02 |
| ISL 라우팅 | routeC |
| ISL 시간 간격 | 1 ms |
| ISL 측정 흐름 | Flow 0 |
| ISL 전체 주요 흐름 | 4 |
| 배경 트래픽 | high |
| ISL 평가 방식 | 600초 연속 실행 |
| 추가 E2E deadline | 없음 |

GSL에서 실제로 수신된 패킷만 ISL 측정 흐름으로 주입한다.

GSL 손실 패킷은 ISL에 주입하지 않지만,
최종 E2E 패킷 손실 계산에는 포함한다.

나머지 ISL 흐름 및 배경 트래픽은 기존 ISL 시뮬레이터의
설정에 따라 생성된다.

## 10. Common Packet Interface

MATLAB과 Python 사이의 공통 패킷 인터페이스는
다음 9개의 CSV 필드로 구성된다.

| 필드 | 설명 |
|---|---|
| packet_id | 원본 패킷 ID |
| generation_time_s | 지상국 패킷 생성 시각 |
| isl_entry_time_s | GSL 수신 및 ISL 진입 기준 시각 |
| source_sat_id | GSL 수신 위성 ID |
| p_zero_based | 0부터 시작하는 궤도면 인덱스 |
| s_zero_based | 0부터 시작하는 위성 인덱스 |
| packet_size_bytes | 패킷 크기 |
| gsl_on_time | GSL 기한 내 수신 여부 |
| gsl_delay_ms | GSL 지연시간 |

위성 ID 매핑:

```text
satellite_id = p * satsPerPlane + s + 1
```

GSL 수신 위성은 해당 패킷의 ISL 출발 위성이 된다.

ISL 주입 시각은 ISL 시뮬레이터의 1 ms 시간 간격에 맞춰
원래 진입 시각보다 빠르지 않도록 변환한다.

이때 발생하는 시간 양자화 지연은 별도로 기록하고
ISL 및 E2E 지연시간 계산에 포함한다.

## 11. E2E 성능 지표

### 11.1 패킷 손실률

```text
GSL PLR (%) = GSL lost / Generated * 100

ISL PLR (%) = ISL lost / ISL input * 100

E2E PLR (%) = E2E lost / Generated * 100
```

패킷 수 보존 관계:

```text
Generated = GSL received + GSL lost

ISL input = GSL received

E2E delivered = ISL on-time delivered

E2E lost = GSL lost + ISL lost

Generated = E2E delivered + E2E lost
```

### 11.2 지연시간

```text
ISL delay = ISL engine delay + Quantization delay

E2E delay = GSL delay + ISL delay
```

지연시간은 물리적 도착 패킷과 기한 내 전달 성공 패킷을
구분하여 계산한다.

### 11.3 ISL 패킷 상태

| 상태 코드 | 의미 |
|---|---|
| 1 | 기한 내 전달 성공 |
| 2 | 기한 초과 도착 |
| 3 | 중간 노드에서 기한 초과 손실 |
| 4 | 큐 오버플로 손실 |
| 5 | TTL 소진 손실 |

상태 1과 2는 물리적 도착에 해당한다.

최종 E2E 성공은 GSL 수신 후 ISL에서 기한 내 전달된
패킷으로 정의한다.

별도의 통합 E2E deadline은 적용하지 않는다.

### 11.4 연속 패킷 손실

원본 패킷 ID 순서에 따라 연속 손실 구간을 계산한다.

- 전체 손실 구간 수
- 최대 연속 손실 길이
- 길이 2 이상 손실 구간 수 및 평균 길이
- 길이 3 이상 손실 구간 수 및 평균 길이

GSL에서 손실되어 ISL에 주입되지 않은 패킷도
원본 패킷 순서에 복원하여 계산한다.

## 12. Compact Background Schedule

기존 Dense Background Schedule은 전체 흐름과 시간 간격에
대한 대규모 배열을 생성한다.

600초 및 대규모 위성군 평가에서는 해당 배열의 메모리
요구량이 매우 커질 수 있다.

최종 통합 시뮬레이터는 Compact Background Schedule을
사용하여 배경 트래픽 생성 데이터를 효율적으로 저장한다.

주요 특징:

- 기존 배경 트래픽 생성 순서 유지
- 기존 난수 생성 방식 유지
- 기본 흐름과 이벤트 흐름 분리
- 필요한 시간 구간의 이벤트 데이터 저장
- 시간 간격별 활성 흐름 조회
- 패킷 수에 적합한 정수 자료형 사용

기존 ISL 실행 경로의 기본 Dense 모드는 유지하며,
최종 통합 실행 경로에서 Compact 모드를 활성화한다.

6x11의 60초 검증에서는 Dense와 Compact 방식의
ISL 패킷 결과 CSV가 동일함을 확인하였다.

### 12.1 메모리 절감 결과

| 위성군 | Dense 배열 요구량 | Compact 배열 크기 | 절감률 |
|---|---:|---:|---:|
| 6x11 | 180.61 GB | 0.177 GB | 99.9020% |
| 20x20 | 1188.99 GB | 1.156 GB | 99.9027% |
| 36x36 | 4014.87 GB | 3.861 GB | 99.9038% |

위 수치는 배경 트래픽 스케줄 배열 기준이다.

Dense 수치는 배열을 생성할 경우 필요한 계산상 크기이며,
전체 프로그램의 실제 최대 메모리 사용량은 아니다.

Compact 방식에서도 위성군 크기와 배경 트래픽에 따라
추가 메모리와 실행 시간이 필요하다.

## 13. 최종 통합 검증 결과

검증 일자: 2026.12.05

공통 설정:

- GSLSeed: 20282001
- ISLSeed: 1
- ModelSeed: 0
- AdaptEpisodes: 5
- RoundTripAdaptation: false
- Background: high
- Duration: 600초

### 13.1 최종 패킷 성능

| 지표 | 6x11 | 20x20 | 36x36 |
|---|---:|---:|---:|
| 생성 패킷 | 36000 | 36000 | 36000 |
| GSL 수신 | 33655 | 34317 | 34366 |
| GSL 손실 | 2345 | 1683 | 1634 |
| GSL PLR (%) | 6.513889 | 4.675000 | 4.538889 |
| GSL 핸드오버 | 149 | 140 | 122 |
| ISL 입력 | 33655 | 34317 | 34366 |
| ISL 물리적 도착 | 28727 | 27071 | 30677 |
| ISL 기한 내 전달 | 28213 | 26735 | 30643 |
| ISL 손실 | 5442 | 7582 | 3723 |
| ISL PLR (%) | 16.169960 | 22.094006 | 10.833382 |
| E2E 전달 성공 | 28213 | 26735 | 30643 |
| E2E 손실 | 7787 | 9265 | 5357 |
| E2E PLR (%) | 21.630556 | 25.736111 | 14.880556 |
| E2E 전달률 (%) | 78.369444 | 74.263889 | 85.119444 |
| 평균 E2E 성공 지연 (ms) | 96.630608 | 194.974989 | 302.255904 |
| 최대 E2E 연속 손실 | 156 | 94 | 96 |
| 평균 손실 구간 길이 (>=2) | 11.274725 | 7.735185 | 6.121569 |

### 13.2 기능 검증

| 검증 항목 | 6x11 | 20x20 | 36x36 |
|---|---|---|---|
| GSL 기준 지표 비교 | PASS | PASS | PASS |
| GSL 동결 모델 유지 | PASS | PASS | PASS |
| ISL 적응 학습 | PASS | PASS | PASS |
| 실제 ISL 600초 평가 | PASS | PASS | PASS |
| 패킷 ID 일치 | PASS | PASS | PASS |
| 패킷 수 보존 | PASS | PASS | PASS |
| 지연시간 일관성 | PASS | PASS | PASS |
| E2E 결과 병합 | PASS | PASS | PASS |
| 최종 결과 저장 | PASS | PASS | PASS |
| Show 모드 재호출 | PASS | PASS | PASS |

6x11은 최초 Run에서 생성한 GSL 결과와 적응 모델을
Resume 모드에서 재사용하여 최종 평가를 완료하였다.

20x20과 36x36은 Run 모드에서 전체 통합 과정을
연속 실행하여 완료하였다.

세 위성군 모두 최종 저장 결과를 Show 모드에서
정상적으로 불러오는 것을 확인하였다.

### 13.3 실행 시간

| 위성군 | 검증 실행 시간 |
|---|---|
| 6x11 | Resume 실행 약 21분 16초 |
| 20x20 | 전체 Run 약 1시간 22분 45초 |
| 36x36 | 전체 Run 약 3시간 29분 28초 |

6x11 Resume 실행 시간에는 최초 GSL 평가 및
ISL 적응 학습 시간이 포함되지 않는다.

실행 시간은 하드웨어, 위성군 규모 및 배경 트래픽에
따라 달라질 수 있다.

## 14. 결과 파일

결과는 다음 폴더 아래에 저장된다.

```text
gsl_isl_integration/results/
```

### 14.1 GSL 결과

```text
final_gsl_<grid>_<seed>_<timestamp>/
```

주요 파일:

- gsl_all_packets.csv
- common_packets.csv
- gsl_decisions.csv
- gsl_loss_runs.csv
- gsl_reference_comparison.csv
- satellites.csv
- gsl_result.mat

### 14.2 ISL 적응 학습 결과

```text
adapted_models/<grid>/s<seed>/<run_id>/
```

주요 파일:

- adaptation_metadata.json
- model_final.pt
- train_log.csv
- eval_log.csv
- run_info.txt

모델 및 학습 로그는 해당 적응 실행의 하위 폴더에 저장된다.

### 14.3 최종 통합 결과

GSL 결과 폴더 내부에 다음 하위 폴더가 생성된다.

```text
integrated_<timestamp>/
```

주요 파일:

| 파일 | 설명 |
|---|---|
| isl_packets.csv | ISL 패킷별 실행 결과 |
| overall_packets.csv | 전체 원본 패킷의 E2E 결과 |
| overall_metrics.csv | 최종 성능 지표 |
| overall_loss_runs.csv | 연속 손실 구간 |
| overall_summary.json | 최종 성능 요약 |
| integration_manifest.json | 통합 실행 설정 및 검증 정보 |
| final_integrated_result.mat | MATLAB 최종 결과 구조체 |
| final_integrated_result.fig | MATLAB 결과 그래프 |
| final_integrated_result.png | 결과 그래프 이미지 |

FIG 및 PNG 파일은 그래프 생성 옵션을 활성화한 경우 생성된다.

### 14.4 MATLAB 결과 구조체

```matlab
R.metrics
R.summary
R.outputDir
R.modelFile
R.validation
```

정상 실행이 완료되면 다음 메시지가 출력된다.

```text
FINAL INTEGRATED SIMULATION: PASS
```

저장 결과 재호출 검증이 완료되면 다음 상태를 반환한다.

```text
SAVED_RESULT_PASS
```

## 15. 실행 시 주의사항

### Python 실행 파일을 찾지 못하는 경우

GSL_ISL_PYTHON 환경 변수에 실제 Python 실행 파일을 지정한다.

### Python 패키지 오류가 발생하는 경우

requirements.txt에 정의된 의존성을 설치하고
python -m pip check를 실행한다.

### 모델 파일을 찾지 못하는 경우

최종 GSL 및 ISL 사전 학습 모델이 저장소에 포함되어
있는지 확인한다.

기존 적응 모델을 재사용할 때는 해당 모델과 메타데이터가
모두 존재해야 한다.

### 장시간 실행되는 경우

대규모 위성군에서는 적응 학습 및 600초 ISL 평가에
수 시간이 소요될 수 있다.

콘솔 출력이 일정 시간 갱신되지 않는 것만으로
프로그램 오류라고 판단하지 않는다.

CPU 및 메모리 사용량을 확인한다.

실행 중 절전 모드 진입 및 강제 종료를 방지한다.

### 저장 결과를 다시 확인하는 경우

전체 시뮬레이션을 반복 실행하지 않고 Show 모드를 사용한다.

### 결과 파일 백업

results 폴더는 GitHub에 자동으로 업로드되지 않는다.

장시간 평가 결과와 적응 모델을 보존하려면 별도로 백업한다.

## 16. 현재 한계 및 향후 연구

- 최종 통합 평가는 각 위성군에서 하나의 기본 평가 시드
  조합을 사용하였다.

- 위성군별 결과는 기능 검증을 위한 단일 실행 결과이며,
  통계적으로 일반화된 성능 비교를 의미하지 않는다.

- ISL 적응 학습은 모든 위성군에서 일관된 성능 향상을
  보장하지 않는다.

- 최종 통합 평가의 라우팅 정책은 routeC를 사용한다.

- 별도의 E2E deadline은 적용하지 않았다.

- GSL 및 ISL의 개별 시간 제약을 통합한 서비스 수준의
  deadline 설계는 향후 연구 과제이다.

- Dense와 Compact의 직접적인 결과 동일성 검증은
  단기 평가를 기준으로 수행하였다.

- 대규모 위성군에서는 여전히 높은 연산 비용이 발생한다.

- 기존 적응 모델 및 일부 저장 메타데이터에는 실행 당시의
  절대 경로가 기록된다. 다른 PC로 결과 폴더를 옮긴 경우
  기존 모델 재사용 및 결과 경로의 추가 확인이 필요하다.

- 다른 PC에서 새로 설치한 환경의 전체 600초 재현성은
  독립적으로 검증하지 않았다.

- 기존 Mock ISL 및 개발용 검증 결과는 최종 실제 ISL
  평가 결과와 구분해야 한다.

## 17. 기존 코드 및 검증 이력

기존 GSL 및 ISL 개별 실행 코드와 Mock ISL 기반
통합 코드는 이전 개발 및 검증 이력으로 유지한다.

최종 통합 실행에는 다음 함수를 사용한다.

```matlab
main_final_integrated_simulation
```

기존 Mock ISL 기반 검증 결과는 Git 이력과
기존 validation 폴더를 참고한다.

## 18. 최종 검증 상태

- 6x11: PASS
- 20x20: PASS
- 36x36: PASS
- Saved Result Verification: PASS
- Packet Accounting: PASS
- Delay Consistency: PASS
- E2E Integration: PASS

Final GSL-ISL Integrated Simulation
Validated on 2026.12.05
