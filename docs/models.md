# Pi 로컬 모델 준비와 비교 실험

제품은 Raspberry Pi 5의 Linux ARM64에서만 추론을 시작한다. 장치 트리, GGUF 바이트 수와 SHA-256, 설치된 서버의 옵션을 차례대로 확인한다. Windows에서는 설정 진단과 번들 시험을 실행할 수 있고, 모델 분석 기록에는 `not_run`과 이유가 남는다.

## 원본과 런타임

2026-12-07에 양쪽 원본 모델 카드와 Hugging Face의 리비전별 API를 조회했다. 두 저장소가 기재한 라이선스는 Apache-2.0이다. 저장소·리비전·파일명·양자화·바이트 수·LFS SHA-256은 [manifest](../models/manifest.json)에 있다. 온라인 준비 도구는 다운로드 직전 같은 리비전의 API를 다시 조회한다. 받은 파일은 로컬에서 해시를 재계산한다. 소스 패키지에는 모델 파일을 싣지 않는다. [E2B 원본](https://huggingface.co/llmfan46/gemma-4-E2B-it-ultra-uncensored-heretic-GGUF/tree/e16997210b96c34c4dbd61a452765819db5f0c0e) · [E4B 원본](https://huggingface.co/spale04/gemma-4-E4B-it-heretic-GGUF/tree/983b679f9013283cb43489ba58cbebad10d816fa)

| 모델 | 텍스트 GGUF | 다운로드 크기 |
|---|---|---:|
| E2B | Q4_K_M | 3,427,879,136 B |
| E4B | Q4_K_M-imat | 5,302,268,832 B |

두 파일에는 총 8,730,147,968 B가 필요하다. 준비 도구는 아직 없는 파일의 크기와 여유 공간 1 GiB를 합산한다. 런타임 빌드·앱·가상환경에 필요한 공간은 별도다. 기존 파일의 해시가 다르면 준비가 중단되고 기존 파일은 보존된다. 필요하면 모델 디렉터리를 여유 있는 로컬 볼륨으로 설정할 수 있다.

llama.cpp v1.1.1의 커밋 `1579b02545274244eb159d204218d8dfab37baf0`에서 `gemma4` 아키텍처 등록과 CPU 빌드 대상 `llama-server`를 확인했다. 런타임의 MIT 라이선스와 릴리스 태그, 빌드 옵션, HTTP 인터페이스를 원본에 대조했다. 소스에서 확인한 지원과 Pi에서의 GGUF 로드 성공은 따로 기록한다. [릴리스](https://github.com/ggml-org/llama.cpp/releases/tag/v1.1.1) · [라이선스](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/LICENSE) · [아키텍처](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/src/llama-arch.cpp) · [서버 API](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/tools/server/README.md)

## Pi에서 한 번 준비하기

다음 명령은 Pi의 프로젝트 루트에서 실행한다. 활성 가상환경의 Python, Git, CMake, C++ 빌드 도구가 필요하다. 기존 호환 빌드가 있으면 `SYSTEX_LLAMA_SERVER`에 해당 실행 파일의 절대 경로를 지정한다. 앱을 실행하는 환경에도 같은 설정이 필요하다. 아래 기본 위치에 빌드하면 경로 설정을 생략할 수 있다.

```sh
df -h "$HOME"
runtime="$HOME/.local/share/systex/llama-v1.1.1"
mkdir -p "$HOME/.local/share/systex"
git clone --depth 1 --branch v1.1.1 https://github.com/ggml-org/llama.cpp.git "$runtime" &&
test "$(git -C "$runtime" rev-parse HEAD)" = "1579b02545274244eb159d204218d8dfab37baf0" &&
cmake -S "$runtime" -B "$runtime/build" -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_SERVER=ON -DLLAMA_BUILD_UI=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_OPENSSL=OFF &&
cmake --build "$runtime/build" --target llama-server -j 2
"$runtime/build/bin/llama-server" --version
python scripts/model_prepare.py e2b e4b
python scripts/model_prepare.py --verify-only e2b e4b
```

기본 모델 디렉터리는 `~/.local/share/systex/models`다. 다른 위치를 쓰려면 준비와 실행에 같은 `SYSTEX_MODEL_DIR`을 지정한다. 다운로드가 끊기면 해당 준비 과정에서 만든 임시 파일만 정리한다. 완료한 파일은 다음 실행에서 재검증한다. 빌드와 다운로드를 마친 뒤 평가 과정은 로컬 파일로 동작한다.

## 실행 조건과 근거

분석 요청마다 해당 파일을 검증하고 루프백에 CPU 서버 하나를 기동한다. 실행별 임시 인증 키와 서버 별칭을 쓰고, 추론에 앞서 실행 별칭·모델 경로·GGUF 채팅 템플릿을 확인한다. 서버는 `--offline`, `--no-mmproj`, GPU 레이어 0, 슬롯 1, Jinja 템플릿, 생각 토큰 예산 0으로 실행한다. 입력에는 선택된 검사 ID, 규칙의 관측 상태, 허용된 근거 ID와 값만 들어간다. 평가 정답 파일과 번들 버전 이름은 프롬프트에 포함되지 않는다.

샘플링은 temperature 0, seed 42다. 컨텍스트는 2,048토큰이다. 환경변수는 앱 실행 전에 설정한다.

| 환경변수 | 기본값 | 허용 범위 |
|---|---:|---:|
| `SYSTEX_MODEL_THREADS` | 4 | 1~4 |
| `SYSTEX_INPUT_TOKENS` | 1,024 | 128~1,400 |
| `SYSTEX_OUTPUT_TOKENS` | 192 | 32~512 |
| `SYSTEX_MODEL_REQUEST_SECONDS` | 600 | 1~600초 |
| `SYSTEX_MODEL_TOTAL_SECONDS` | 3,600 | 1~3,600초 |

한 기록의 검사를 순차적으로 설명한다. 실제 템플릿으로 포맷하고 토큰화한 뒤 입력 한도를 적용한다. 응답은 JSON 스키마와 Python 검증기를 모두 통과해야 한다. 형식 오류는 같은 예산에서 한 번 더 시도한다. 근거가 다른 검사에 속하거나 비어 있으면 확인되지 않은 인용으로 기록한다. 응답 텍스트는 데이터로 보관하며 코드·경로·명령으로 해석하는 기능이 없다. 모델 기록에는 원본 모델 정보, 실제 바이너리 버전, 채팅 템플릿 해시, 분석 입력·출력 해시와 자원 측정치가 남는다.

모델 프로세스를 종료하고 종료 상태를 회수한 뒤 실행 잠금을 푼다. Pi의 같은 사용자로 실행한 CLI와 웹 요청이 잠금을 공유한다. 앱이 강제 종료되면 Linux 부모 종료 신호가 해당 모델 프로세스에도 전달된다. 단일 분석은 한 기록을 마치면 모델을 내린다. 비교에서는 같은 모델 조건의 모든 자료가 서버 하나를 공유하며 모델이 바뀌기 전에 종료한다. 파일 검증·버전 확인은 전체 시간에 포함되고, 모델 로드 시간은 프로세스 시작부터 준비 확인까지 잰다. 준비용 빈 추론과 템플릿의 생각 모드를 끈다. OS 파일 캐시의 상태는 실험마다 다를 수 있다.

## 실험 재현

웹의 모델 비교 화면에서 진단 기록을 선택하거나 다음 CLI를 사용한다. 지정 경로는 프로젝트의 독립 평가 입력이며, 정답은 규칙 평가기만 읽는다. 생성되는 JSON에 모델별 상태와 원본 관측·설명·시간이 담긴다.

```sh
python -m systex.benchmark --mode equal_cases evaluation/inputs/223.json
python -m systex.benchmark --mode equal_time --seconds 180 evaluation/inputs/223.json
python -m systex.benchmark --protocol representative --mode equal_cases evaluation/inputs/*.json
```

동일 사례 실험은 각 조건에서 같은 순서로 진단을 실행하고 번들 파서·상태 모델의 두 버전을 각각 96회 시험한다. 시드는 42다. 동일 시간 실험은 같은 유한 묶음에 모델별 총시간 상한을 두고, 남은 시간에 맞춰 다음 작업·검사·추론을 제한한다. 조기 완료, 예산 소진, 종료 정리에 든 시간도 결과에 남는다. 지정 묶음을 먼저 마친 경우에는 남은 시간을 채우려고 사례를 반복하지 않는다. 기본 조건은 세 가지이며 AI 없음, E2B, E4B 순이다. `--snapshots-only`를 지정하면 번들 시험을 제외한다.

전체 검사 프로토콜(`all_checks`)에서는 모든 검사 결과를 설명한다. 대표 검사 프로토콜(`representative`)도 모든 규칙과 번들 시험을 실행한다. 모델은 스냅샷마다 해당 OS의 공통·전용 규칙 중 하나만 설명한다. 입력 순번을 등록 규칙 수로 나눈 나머지가 규칙 인덱스다. 번들 시험은 각 대상의 주 계약 하나를 설명한다. 정답 파일과 판정 상태는 선택에 사용하지 않는다. 정해진 8개 스냅샷과 네 번의 번들 시험을 모두 마쳤을 때 모델당 설명 대상은 12개다. 웹과 이력을 남기는 CLI에서 실행하면 각 생성 시도와 완료한 자료가 SQLite에 저장된다.

유효 응답률의 분모는 재시도를 포함한 실제 생성 요청 수다. 근거 일치율과 불확실성 일치율은 유효 응답 수를 분모로 쓴다. 근거 일치는 검사에 연결된 ID 집합 전체와 대조한다. 불확실성은 관측·자료 부족·적용 범위 밖의 세 범주를 대조한다. 자유 서술의 의미적 정확성은 별도 검토가 필요하다. 해당 조건을 실행하지 못한 비율은 JSON의 `null`로 남긴다. 모델이 작성한 설명은 공통 규칙 엔진의 사실 판정을 수정하지 않는다.

메모리는 Linux에서 각 프로세스의 `VmHWM`, Windows에서는 peak working set을 바이트 단위로 기록한다. 앱 수치는 장기 실행 프로세스의 누적 최고치이고, 모델 수치는 해당 서버 프로세스의 최고치다. 각 프로세스가 공유 페이지를 별도로 셀 수 있어 둘을 합산한 값을 장치 전체 사용량으로 해석하면 안 된다. 전력·에너지는 미측정이다.

## 검증 범위

Windows x64에서 평가 입력 223으로 두 비교 경로를 실제 실행했다. 동일 사례와 동일 5초 상한 모두 AI 없음 조건에서 스냅샷 1건, 번들 시험 384회를 마쳤다. 같은 실행의 E2B·E4B 조건에서는 장치 확인 단계에서 멈췄고, 실제 모델 요청 수는 각각 0이었다.

Raspberry Pi 5에서도 두 GGUF의 SHA-256을 확인하고 실제 추론을 실행했다. 이 장치에 설치되어 있던 `llama-server` 1.1.0-dev(커밋 `59b716523`, Clang 22.1.8)를 사용했다. 동일 사례 대표 프로토콜에서 스냅샷 8개와 번들 시험 384회를 모델별로 수행했다. 설명은 각 모델 12개 중 12개가 구조 검증을 통과했고 근거 집합 12개와 불확실성 10개가 일치했다. E2B는 162.48초, E4B는 331.93초가 걸렸다. Pi의 CPU 부하와 메모리 상태도 별도로 기록했다. [모델별 결과, 시간 상한 실험과 재현 명령](../evidence/pi-models/README.md)

추가로 `214.json`의 규칙 9개 전부를 설명하는 앱 경로에서 E2B는 98.96초에 유효 응답 9개를 반환했다. 근거 집합은 9개, 불확실성은 8개가 일치했다. 같은 E4B 추가 실행은 마지막 관측 당시 실행 중이었고, 장치가 꺼져 종료 상태와 결과는 미확인이다. [E2B 전체 검사 원본](../evidence/pi-models/all-checks-e2b.json) · [보존된 이력 검증](../evidence/pi-models/validation.json)
