# Pi를 다시 켠 뒤 이어서 하기

이 작업에서 남은 실기 확인은 합성 스냅샷 214의 **E4B 전체 규칙 9개** 결과 회수입니다. 연결이 끊어졌을 때 이 실행은 진행 중이었습니다. 같은 자료의 E2B 결과는 9/9 유효, 근거 일치 9/9, 불확실성 일치 8/9로 노트북에 보존했습니다. 대표 검사 12개를 사용한 동일 사례·동일 시간 실험은 두 모델 모두 기록이 있습니다. [E2B 전체 결과](../evidence/pi-models/all-checks-e2b.json) · [모델 실험 기록](../evidence/pi-models/README.md)

## 이 노트북에서 실행

Pi를 켜고 노트북을 Pi에 접근할 수 있는 네트워크에 연결합니다. 프로젝트 폴더에서 다음 명령을 한 번 실행하세요.

```powershell
.\.venv\Scripts\python.exe scripts\reconnect_pi.py --run-missing --wait 3600
```

이 명령은 로컬 접속 설정으로 지정한 Pi의 기존 릴리스 `r-32831fdb3c6c4ac9`를 확인합니다. 재부팅 후 앱이 내려가 있다면 저장된 포트 8766, 모델 런타임, SQLite 이력을 재사용해 시작합니다. 임시 SSH 터널을 열고 원본 진단 ID와 해시를 대조한 뒤 E4B 이력을 확인합니다. 완료된 결과는 회수하고, 실행 중이면 기다리며, 재실행이 필요한 경우에만 E4B 평가를 제출합니다. 대기 종료나 연결 단절 뒤에는 같은 명령으로 다시 조회하세요. 실행을 마치면 이 명령이 연 터널은 닫힙니다.

저장 위치는 `evidence/pi-models/all-checks-e4b.json`입니다. 해시 검증에 성공한 기록만 저장합니다. 저장 파일과 서버 결과가 충돌하면 기존 파일을 보존합니다. 이 파일을 새 커밋에 포함하는 일은 별도 Git 작업입니다.

| 하려는 일 | 명령 |
| --- | --- |
| Pi가 꺼진 상태에서 노트북 설정만 확인 | `.\.venv\Scripts\python.exe scripts\reconnect_pi.py --local-check` |
| Pi가 켜진 뒤 기존 결과만 확인·회수 | `.\.venv\Scripts\python.exe scripts\reconnect_pi.py` |
| 이미 열어 둔 8766번 SSH 터널 사용 | `.\.venv\Scripts\python.exe scripts\resume_pi.py --port 8766 --run-missing --wait 3600 --out evidence/pi-models/all-checks-e4b.json` |

조회 결과의 종료 코드 0은 검증된 완료, 2는 미완료, 1은 접속 또는 검증 오류입니다. 네트워크 오류 직후에는 서버가 요청을 받았을 수도 있습니다. 재개 도구로 이력을 먼저 확인하세요. 여러 노트북에서 같은 평가를 동시에 제출하지 마세요.

## 접속 설정

이 노트북에는 이전에 확인한 접속 대상과 SSH 키의 **경로**를 `.systex/pi-connection.json`에 저장했습니다. 이 파일은 Git에서 제외합니다. Pi의 주소가 변경되면 Pi에서 확인한 주소로 `target`만 갱신하세요. 새 노트북에서는 아래 구조로 파일을 만들고 자신의 SSH 설정에 맞게 값을 채웁니다. 키 본문이나 비밀번호를 넣을 필드는 없습니다.

```json
{
  "target": "USER@PI_HOST",
  "identity": "~/.ssh/PI_KEY_FILENAME"
}
```

도구는 OpenSSH의 기존 신뢰 기록을 사용합니다. 새 주소의 호스트 키를 확인하라는 오류가 나면 Pi에서 직접 확인한 지문과 대조한 뒤 해당 주소를 등록하세요. 다른 호스트를 탐색하는 단계는 없습니다.

## 복구 기준

| 항목 | 저장값 |
| --- | --- |
| 마지막 검증 릴리스 | `~/systex/releases/r-32831fdb3c6c4ac9` |
| 원래 DB | 위 릴리스의 `data/history.sqlite3` |
| 스냅샷 214 진단 ID | `b68c0902d896414a81c461b7b2591751` |
| 진단 출력 SHA-256 | `6bb0c4a620d02e9e21a557f42a5dc307272d6d314b71b58d0637bde7cb7ff185` |
| 회수한 E2B 실행 ID | `5ce5eaac2d1040e5994305b2c16eaf56` |
| 원격에 별도로 저장됐을 수 있는 파일 | `~/systex/model-tests/run-vBD62O8x/measured/all-checks-e4b.json` |

원본 진단 또는 DB를 찾지 못하면 기록과 백업부터 확인하세요. 새 DB에 같은 이름의 자료를 넣어도 원래 실험의 실행 ID와 해시는 복원되지 않습니다. E4B 원본을 회수한 뒤 최신 소스로 전환하려면 배포 안내의 `--from-release`로 기존 DB를 승계하세요. GitHub 소스에는 실험 이후 수정한 상태·처리율 표시와 노트북용 재개 도구가 포함됩니다. [배포 안내](deploy.md) · [실기 검증 당시의 배포 해시](../evidence/pi/final/deployment.json)

다음 명령은 회수 이후 별도로 실행하는 **새 버전 배포**입니다. 새 릴리스에 이전 DB와 모델 런타임 설정을 승계합니다. 출력된 새 릴리스 ID와 상태 응답을 보관하세요. 위의 재개 명령은 원래 실험 릴리스를 기준으로 하므로 새 버전 전환 전에 결과 회수를 끝내세요.

```powershell
$piConnection = Get-Content -Raw .systex/pi-connection.json | ConvertFrom-Json
$piIdentity = (Resolve-Path -LiteralPath $piConnection.identity).Path
.\.venv\Scripts\python.exe scripts\deploy.py $piConnection.target --identity $piIdentity --from-release r-32831fdb3c6c4ac9 --port 8766
```
