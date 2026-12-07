# SYSTEX

**기존 Pi 작업을 이어서 하려면** Pi를 다시 켠 뒤 노트북에서 `.\.venv\Scripts\python.exe scripts\reconnect_pi.py --run-missing --wait 3600`을 실행하세요. 스냅샷 214의 E4B 이력을 먼저 확인합니다. [재개 절차와 접속 설정](docs/resume.md)

Linux·Windows 설정 스냅샷을 교육용 기준과 대조하고, 번들 파서와 가상 정책 모델의 동작을 시험하는 한국어 연구 도구입니다. 웹과 CLI에서 같은 검사를 실행합니다. 판정마다 실제 입력 필드 또는 시험 기록이 연결됩니다. 모델 설명과 재현 결과는 원래 판정을 보존한 채 별도 실행으로 저장합니다.

## 시작하기

Python 3.11 이상을 사용합니다. Windows PowerShell에서는 프로젝트 폴더에서 다음 명령을 실행하세요.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m systex serve
```

Python 3.11이 uv 관리형이라면 첫 줄은 `uv venv --python 3.11 .venv`, 설치는 `uv pip install --python .venv -r requirements.txt`로 실행할 수 있습니다. Linux에서는 해당 OS의 Python으로 가상환경을 새로 만드세요.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m systex serve
```

브라우저에서 `http://127.0.0.1:8765`를 엽니다. 앱은 기본적으로 loopback에서만 수신합니다. 대시보드의 **자료 가져오기**에서 JSON 파일이나 명시적으로 표시된 합성 예제를 선택하세요. 의존성 설치와 GGUF 준비는 온라인에서 수행합니다. 검사·보고서·모델 비교에는 외부 AI 서비스가 필요하지 않습니다.

## CLI 시연

아래 `python`은 가상환경의 인터프리터입니다. 각 명령이 반환한 최상위 `id`를 다음 명령에 넣으세요. 검사 결과의 `source_kind`, `runtime_os`, `architecture`는 출처와 실행 위치를 나타냅니다.

```sh
python -m systex diagnose examples/linux-normal.json
python -m systex diagnose examples/linux-mismatch.json
python -m systex compare BEFORE_ID AFTER_ID
python -m systex lab parser --version v1 --seed 42 --cases 96
python -m systex replay LAB_RUN_ID
python -m systex lab parser --version v2 --seed 42 --cases 96
python -m systex compare V1_RUN_ID V2_RUN_ID
python -m systex report LAB_RUN_ID html --out result.html
python -m systex evaluate
python -m systex model DIAGNOSIS_ID e2b
python -m systex benchmark DIAGNOSIS_ID --mode equal_time --seconds 180
```

`lab policy`는 가상 허용 관계의 표시 개수를 검사합니다. 각 실행에는 최대 사례 수와 시간이 있으며, 대시보드 또는 별도 터미널의 `python -m systex stop RUN_ID`에서 중지할 수 있습니다. 검사 결과의 불일치와 실행 오류는 별도 상태입니다. 모델 실행 환경이 없으면 CLI는 JSON에 `not_run`을 기록하고 종료 코드 2를 반환합니다.

## 기록과 운영

기본 이력 위치는 사용자 홈의 `.systex/history.sqlite3`입니다. `SYSTEX_DATA_DIR` 또는 전역 옵션 `--data-dir`로 바꿀 수 있습니다. 검증을 통과한 스냅샷 원본도 이 DB에 저장되므로 접근 권한이 제한된 디렉터리를 사용하세요. 출력 해시는 저장 결과의 동일성을 비교하는 용도입니다. 다운로드 보고서에는 스냅샷의 설정값과 근거가 포함됩니다. 서버를 종료하려면 실행한 터미널에서 Ctrl+C를 누르세요. 제거할 때는 서버 종료 후 자신이 만든 가상환경과 앱 디렉터리를 제거하고, 이력 DB는 원하는 보존 기간에 맞춰 따로 관리하세요.

- [Pi 배포, SSH 터널, 중지와 제거](docs/deploy.md)
- [모델 준비, SHA-256과 런타임](docs/models.md)
- [스냅샷 규격·지원 버전·규칙](docs/snapshot.md)
- [번들 시험과 재현 계약](docs/lab.md)
- [설계 범위와 적용 순서](docs/scope.md)
- [플랫폼별 검증 결과](docs/verification.md) · [시연 안내](docs/demo.md) · [조사 기록](docs/research-notes.md)
- [실물 Pi의 설정 진단 보고서](evidence/pi/final/report.html) · [Pi 모델 실험과 재현 명령](evidence/pi-models/README.md) · [180초 실험 화면](evidence/pi-models/equal-time-dashboard.png)

개발 검증은 `python -m pip install -r requirements-dev.txt` 후 `python -m pytest -q`로 실행합니다. Windows 프로필 자료 처리, Windows 네이티브 실행, 실물 Pi에서의 모델 추론은 검증표에서 구분합니다.
