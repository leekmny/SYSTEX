# SYSTEX

SYSTEX는 Linux·Windows 설정을 담은 JSON 스냅샷을 교육용 기준과 대조하는 오프라인 도구입니다. 한국어 대시보드에서 판정을 선택하면 **어떤 입력값이 결과를 결정했는지** 확인할 수 있습니다. 저장한 입력으로 검사를 다시 실행하고, 전후 차이와 근거를 보고서로 내보낼 수 있습니다.

노트북만으로 설정 진단과 번들 시험을 실행할 수 있습니다. 모델 설명을 추가하려면 Raspberry Pi 5에서 Gemma 4 E2B 또는 E4B 기반 모델을 실행합니다. 패키지와 모델 파일을 준비한 뒤에는 외부 AI 서비스 없이 동작합니다.

[설정 진단 보고서 예시](evidence/windows/diagnosis.md) · [Pi 모델 비교 실측](evidence/pi-models/README.md)

## 시작하기

Git과 Python 3.11 이상이 필요합니다. 저장소를 내려받고 프로젝트 폴더로 이동합니다.

```sh
git clone https://github.com/leekmny/SYSTEX.git
cd SYSTEX
```

**Windows PowerShell** · 아래 예시는 Python 3.11을 사용합니다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m systex serve
```

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m systex serve
```

브라우저에서 `http://127.0.0.1:8765`를 엽니다. 서버는 로컬 주소에서 수신합니다. 종료할 때는 실행한 터미널에서 Ctrl+C를 누르세요. Windows에서 uv로 Python을 관리한다면 `uv venv --python 3.11 .venv`와 `uv pip install --python .venv -r requirements.txt`로 환경을 준비할 수 있습니다.

## 예제 하나로 진단부터 보고서까지

1. **자료 가져오기**에서 합성 예제 `linux-mismatch.json`을 선택하고 **예제 진단**을 누릅니다. 이 자료는 Debian 12의 설정을 담고 있습니다.
2. **설정 진단**에서 `LNX-03 / 감사 서비스 상태`의 근거를 엽니다. 교육용 기준은 `auditd_active = true`이고 입력의 `/facts/3`에는 `false`가 있어 **기준 불일치**로 판정합니다.
3. **저장 입력 재현**을 눌러 같은 입력으로 다시 검사합니다. **보고서**에서 원래 진단 또는 재현 기록을 선택해 HTML·Markdown·JSON·CSV로 내려받습니다.

<details>
<summary>대시보드에서 LNX-03의 원본 근거를 확인한 화면</summary>

![Windows에서 Debian 12 합성 스냅샷을 검사한 화면. LNX-03의 근거 E004가 /facts/3의 false 값을 가리킵니다.](evidence/dashboard.png)

</details>

## 검사 범위

| 기능 | 입력과 결과 |
| --- | --- |
| 설정 진단 | 공통 규칙 1개, Linux 규칙 4개, Windows 규칙 4개를 등록했습니다. Debian 12·13, Ubuntu 24.04, Windows 11 23H2·24H2 프로필을 지원합니다. 자료 누락이나 상충은 판정 보류로, 다른 OS에만 적용하는 규칙은 적용 제외로 기록합니다. |
| 교육용 Fuzz Lab | 번들 파서의 표시 이름 처리와 가상 정책 모델의 관계 수를 시험합니다. 같은 시드로 v1과 수정본 v2에 입력을 생성하고, 예상값과 관측값이 달랐던 사례를 다시 실행할 수 있습니다. 결과의 적용 범위는 이 두 교육용 대상입니다. |
| Pi 모델 분석 | Raspberry Pi 5의 CPU에서 두 모델을 하나씩 실행합니다. 모델은 기존 판정과 근거를 받아 설명을 별도로 기록합니다. 지원 환경이나 모델 파일이 없으면 결과에 `not_run`과 사유를 남깁니다. |

## Raspberry Pi 5에서 확인한 결과

16GB Pi에서 독립 평가용 합성 스냅샷 8개를 검사했습니다. 72개 규칙 판정이 정답표와 모두 일치했습니다. 번들 시험에서는 시드 42로 대상·버전마다 96건씩 실행했습니다. 파서의 불일치는 v1의 73건에서 v2의 0건으로, 가상 정책 모델은 26건에서 0건으로 줄었습니다. [규칙 평가 원본](evidence/pi/final/evaluation.json) · [파서 비교](evidence/pi/final/parser-compare.json) · [정책 모델 비교](evidence/pi/final/policy-compare.json)

두 모델에는 자료마다 대표 검사 하나씩, 총 12개의 설명을 요청했습니다. 아래 시간은 12개 자료를 처리한 실험 전체의 경과 시간입니다. 마지막 열은 별도로 실행한 180초 제한 실험의 결과입니다.

| 모델 | 유효한 설명 | 전체 경과 | 모델 최대 메모리(RSS) | 180초 안에 완료한 자료 |
| --- | ---: | ---: | ---: | ---: |
| Gemma 4 E2B 기반 GGUF | 12/12 | 162.48초 | 4.84 GiB | 12/12 |
| Gemma 4 E4B 기반 GGUF | 12/12 | 331.93초 | 8.09 GiB | 5/12 |

두 모델 모두 12개 설명에서 원본과 같은 근거 ID를 인용했습니다. 이 수치는 인용 ID의 일치 여부를 측정합니다. 추가 실험으로 스냅샷 214의 규칙 9개 전체를 설명하게 했을 때 E2B는 9개 모두 유효한 응답을 냈습니다. 같은 조건의 E4B 최종 결과는 미확인입니다. [플랫폼별 검증과 측정 한계](docs/verification.md) · [두 모델의 종류와 준비 방법](docs/models.md)

## CLI와 실행 기록

웹과 CLI는 같은 검사 엔진을 사용합니다. 아래 `python`은 가상환경의 Python입니다. `RUN_ID`에는 첫 명령이 반환한 최상위 `id`를 넣으세요. 개발 검증은 `python -m pip install -r requirements-dev.txt`로 의존성을 설치한 뒤 `python -m pytest -q`로 실행합니다.

```sh
python -m systex diagnose examples/linux-mismatch.json
python -m systex replay RUN_ID
python -m systex report RUN_ID html --out result.html
```

기본 이력 파일은 `~/.systex/history.sqlite3`입니다. 입력한 스냅샷도 보관하므로 본인만 접근할 수 있는 위치를 사용하세요. 위치는 `SYSTEX_DATA_DIR` 또는 전역 옵션 `--data-dir`로 지정합니다. 보고서에도 입력값과 근거가 포함됩니다.

- [입력 JSON 규격과 규칙별 판정 기준](docs/snapshot.md)
- [번들 시험과 재현 방법](docs/lab.md) · [전후 비교를 포함한 전체 시연](docs/demo.md)
- [Pi 설치·SSH 터널·제거](docs/deploy.md) · [기존 Pi 실험 이어서 하기](docs/resume.md)
- [설계 범위](docs/scope.md) · [조사 자료](docs/research-notes.md)
