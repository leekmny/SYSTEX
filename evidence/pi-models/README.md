# Raspberry Pi 5 모델 실측

Linux ARM64 Raspberry Pi 5 Model B Rev 1.1에서 모델을 하나씩 실행했다. 두 텍스트 GGUF는 Pi에서 고정 리비전으로 다운로드하고 SHA-256을 확인했다. 장치에 이미 설치된 CPU용 `llama-server`는 1.1.0-dev, 빌드 1, 커밋 `59b716523`이며 Clang 22.1.8로 빌드됐다. 실행 파일 SHA-256은 `ce6f299bcf124d42fef0089cfb7375e33cd70a25459e19040a73e5160e29e3d5`다. 같은 파일 해시와 서버 버전으로 스모크와 비교 실험을 실행했다. [모델 파일 명세](../../models/manifest.json)

## 단일 검사

합성 Windows 10-22H2 스냅샷 223에서 CFG-01 하나를 골랐다. 이 프로필은 지원 버전 밖이다. 두 모델이 반환한 `outside_scope`와 인용한 근거 집합 M001·M002가 원본과 일치했다. E4B는 설명에 “적용 범위가 불분명하거나”도 포함했다. 자료에는 OS 버전이 명시돼 있으므로 이 부분은 실제 판정 이유를 정확히 짚지 못했다.

| 조건 | 시도 / 유효 출력 | 전체 | 모델 로드 | 추론 | 모델 최대 RSS | 출력 토큰 |
|---|---:|---:|---:|---:|---:|---:|
| 초기 E2B | 1 / 0 | 284.75초 | 81.36초 | 150.12초 | 4,461,576,192 B | 미측정 |
| 초기 E4B | 1 / 0 | 276.84초 | 70.23초 | 150.11초 | 7,820,181,504 B | 미측정 |
| 최종 E2B | 1 / 1 | 56.74초 | 6.90초 | 12.37초 | 5,008,408,576 B | 70 |
| 최종 E4B | 1 / 1 | 64.33초 | 8.05초 | 32.74초 | 8,015,675,392 B | 86 |

전체 시간에는 GGUF 해시 재검증과 서버 종료가 들어간다. 초기 실험의 생성 시간 제한은 150초였다. 두 요청 모두 제한에 도달했다. 초기 E2B 실행과 자식 프로세스에는 `strace -f -e trace=connect`를 붙였다. 관측한 connect 호출 314회는 모두 IPv4 루프백 주소였다. 이 기록은 해당 실행 프로세스와 자손의 connect 호출에 한정된다. [추적 요약](initial/connect-summary.json) · [원본 추적](initial/connect-e2b.log)

최종 실험에서는 요청 시간 제한을 600초, 기록별 전체 제한을 3,600초로 두고, 짧은 한국어 설명을 요청했다. 빈 워밍업과 템플릿의 생각 모드를 껐다. 샘플링, 장치, 입력 스냅샷, 검사 ID는 같았다. 초기·최종에 서로 다른 캐시·추적·동시 부하와 설정이 적용되어 시간 차이를 한 옵션의 효과로 돌릴 수 없다. 당시 별도 Ollama 서비스도 모델을 사용하고 있었다. 각 JSON 끝에 실행 전후 그 서비스의 CPU 시간·RSS와 장치 메모리·부하·온도를 기록했다. SYSTEX는 자체 서버만 종료했다. [초기 E2B](initial/smoke-e2b.json) · [초기 E4B](initial/smoke-e4b.json) · [최종 E2B](smoke-e2b.json) · [최종 E4B](smoke-e4b.json)

스모크 재현은 Pi의 앱 루트와 가상환경에서 아래 명령을 사용한다. `SYSTEX_LLAMA_SERVER`는 해당 Pi에서 확인한 실행 파일 경로다. 두 모델은 차례로 실행된다. 응답의 설명 문구와 시간은 실행마다 달라질 수 있다.

```sh
export SYSTEX_LLAMA_SERVER=/usr/local/lib/ollama/llama-server
python - <<'PY'
import json
from pathlib import Path
from systex.diagnostics import diagnose
from systex.models import analyze

record = diagnose(Path("evaluation/inputs/223.json").read_bytes())
record["results"] = [r for r in record["results"] if r["check_id"] == "CFG-01"]
for model in ("e2b", "e4b"):
    print(json.dumps(analyze(record, model), ensure_ascii=False, indent=2))
PY
```

## 대표 검사 비교

파일 이름의 숫자 순으로 독립 평가 스냅샷 8개를 읽고 번들 파서·정책 모델의 두 버전을 96사례씩 실행하는 묶음이다. AI 없음·E2B·E4B 모두 같은 규칙·시험 엔진을 호출한다. 대표 검사 1개를 선택하는 절차는 정답을 읽지 않으며, 각 모델이 모두 완료하면 설명 12개가 생긴다. 세부 선택식과 지표의 분모는 [모델 실행 안내](../../docs/models.md)에 있다.

같은 시간 실험은 조건별 180초 상한이며, 자료 준비·파일 검증·모델 로드·생성·재시도·번들 시험 비용을 포함한다. 모델을 종료하는 데 걸리는 시간도 실제 경과 시간에 기록한다. 같은 사례 수 실험은 12개 자료를 모두 평가한다. 각 모델은 조건이 끝날 때까지 한 서버에서 순차적으로 설명한다.

```sh
python -m systex.benchmark --protocol representative --mode equal_time --seconds 180 evaluation/inputs/*.json
python -m systex.benchmark --protocol representative --mode equal_cases evaluation/inputs/*.json
```

웹 대시보드와 같은 SQLite 이력에 남기려면 `python -m systex diagnose`로 입력들을 먼저 가져온 뒤, 반환된 실행 ID 8개를 같은 순서로 `python -m systex benchmark --protocol representative --mode equal_cases`에 전달한다. 화면에 보이는 실행 ID와 같은 JSON 파일에서 입력·프로그램 설정·모델 출력의 해시와 원본 관측을 확인할 수 있다.

동일 시간 실험에서 E2B는 172.25초에 12개 자료를 마쳤다. E4B는 180.40초에 5개를 마쳤고 여섯 번째 자료의 규칙을 실행한 후 모델 생성 도중 시간 상한에 도달했다. 종료 처리에 걸린 시간까지 포함한 수치다. E4B에서 번들 시험의 순서는 돌아오지 않았다. E2B가 인용한 근거 ID는 12건 모두 맞았지만, 지원 버전 밖인 WIN-04와 명시적 거짓 값이 기준에 어긋난 LNX-01에서 모두 불확실성을 `insufficient`로 응답했다. 각 조건에서 비교 가능한 18개 규칙·시험 결과의 해시는 AI 없음 조건과 모두 일치했다. [동일 시간 결과](equal_time.json)

동일 사례 실험에서는 세 조건에서 각각 스냅샷 8개와 번들 시험 384회를 마쳤고, 공통 판정의 해시도 모델별 비교 24건 모두 일치했다. 유효 구조·인용 ID 집합·불확실성의 분모는 아래와 같다. [동일 사례 결과](equal_cases.json) · [실험 조건과 실행 코드 해시](protocol.json)

| 조건 | 전체 | 유효 응답 / 생성 시도 | 근거 집합 일치 / 유효 응답 | 불확실성 일치 / 유효 응답 | 모델 최대 RSS |
|---|---:|---:|---:|---:|---:|
| AI 없음 | 0.80초 | 미측정 | 미측정 | 미측정 | 해당 없음 |
| E2B | 162.48초 | 12 / 12 | 12 / 12 | 10 / 12 | 5,194,678,272 B |
| E4B | 331.93초 | 12 / 12 | 12 / 12 | 10 / 12 | 8,691,433,472 B |

약 30초 간격으로 상태를 읽은 시점 중 별도 모델 프로세스가 관측된 횟수는 동일 시간 실험에서 10회 중 5회, 동일 사례 실험에서 17회 중 0회였다. 이 표본은 CPU 사용 이력 전체를 대체하지 않는다. 모델이 응답한 모든 문장의 사실 정확성을 수작업으로 채점한 것도 아니다. [자원 표본](benchmark-resource-samples.jsonl) · [시간 실험 전후 상태](equal_time-environment.json) · [사례 실험 전후 상태](equal_cases-environment.json)

## 한 스냅샷의 전체 규칙 설명

독립 평가 입력 `214.json`을 최종 앱에서 진단하고 같은 실행 ID를 양쪽 `Service.model` 호출에 전달했다. E2B는 규칙 9개를 모두 설명했다. 생성 9회 중 유효 응답 9개, 근거 집합 일치 9개, 불확실성 일치 8개였다. 총 98.96초, 추론 91.99초, 모델 로드 3.63초, 최대 RSS 5,172,953,088 B였다. 재시도는 없었고 프로세스 종료를 확인했다. [전체 E2B 결과](all-checks-e2b.json) · [전후 자원](all-checks-e2b-environment.json)

E4B도 같은 9개 규칙을 대상으로 시작했으나 마지막 관측 시점에는 실행 중이었다. SSH 연결이 끊긴 뒤 사용자가 Pi를 꺼서 이 추가 실행의 최종 상태와 결과 파일은 확인하지 못했다. 위 표의 E4B 대표 검사 12개와 단일 검사 성공은 별도로 이미 회수한 결과다.

검증 시 보존된 SQLite 내보내기 7개의 설정·결과 해시, 모델 입력·주석 해시, 단일 검사의 원본과 이력 연결, 공통 판정 비교, 추적 파일의 SHA-256을 다시 계산했다. 유효 응답 52개 각각의 원본 근거 ID와 불확실성 채점 결과도 재대조했다. 미회수 E4B 추가 실행은 검증 목록에서 보류로 표시했다. [검증 목록](validation.json)
