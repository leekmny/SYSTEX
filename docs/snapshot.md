# 설정 스냅샷과 교육용 기준 1.0

스냅샷은 UTF-8 JSON 객체 하나이며 최대 크기는 65,536바이트입니다. 스냅샷을 작성한 사람이 자료에서 읽은 설정값을 입력합니다. SYSTEX는 해당 호스트에 접속하거나 설정을 변경하지 않습니다. [Linux 예제](../examples/linux-normal.json), [Windows 예제](../examples/windows-normal.json), [JSON 스키마](snapshot.schema.json)

## 입력 자료

| 필드 | 입력 방법 |
|---|---|
| `schema_version` | 문자열 `"1"` |
| `snapshot_id`, `asset_id` | 익명 ID. 각각 `snap-`, `asset-` 뒤에 3~12자리 숫자를 붙입니다. 동일 장비의 전후 자료는 같은 자산 ID를 씁니다. |
| `os_family`, `os_version` | `linux` 또는 `windows`. Linux 규칙은 `debian-12`, `debian-13`, `ubuntu-24.04`, Windows 규칙은 `11-23H2`, `11-24H2` 프로필에 적용합니다. 버전 미상은 JSON `null`입니다. |
| `architecture` | `aarch64`, `x86_64`, `armv7l`, `x86`, `unknown` 가운데 선택합니다. |
| `created_at` | 시간대를 포함한 자료 생성 시각입니다. 예를 들어 `2026-06-14T02:30:15Z`입니다. 앱이 가져온 시각 `imported_at`은 실행 시 UTC로 별도 기록합니다. |
| `source_kind` | 번들 예제 및 평가 자료는 `synthetic_fixture`, 사용자가 제공한 설정 자료는 `user_snapshot`입니다. 출처 표시는 작성자의 선언입니다. |
| `facts` | 최대 128개입니다. 각 항목의 `field`에는 아래 표의 키 하나를, `value`에는 JSON 부울을, `source`에는 `policy_export`, `service_export`, `audit_export`, `access_export`, `review_record` 중 하나를 입력합니다. |
| `gaps` | 최대 32개입니다. 자료가 빠지면 해당 `field`와 사유 `not_collected` 또는 `ambiguous`를 적습니다. |

문자열 `"true"`, 숫자 `1`, 중복 JSON 키, 정의되지 않은 필드, 다른 OS의 설정 키는 입력 오류입니다. 앱은 계정명·장비명·비밀번호·토큰·원본 로그를 요구하지 않습니다. `facts`의 배열 순번과 `source`가 근거의 위치와 종류를 식별합니다. 예컨대 `/facts/0`은 업로드한 문서의 첫 설정 사실입니다. 서버 파일 경로로 해석하지 않습니다.

## 판정 기준

아래 값은 이 프로젝트에서 정한 시연용 기준입니다. 공식 제품 기준 준수 여부를 평가하려면 구체적인 배포판·에디션·역할과 조직 예외에 맞춘 별도의 기준이 필요합니다.

| 검사 | 프로필 | 입력 필드 | 교육용 기대값 | 판정 범위 |
|---|---|---|---|---|
| CFG-01 | 공통 | `baseline_reviewed` | true | 작성자가 검토 기록을 확인했는지 |
| LNX-01 | Linux | `apparmor_profile_enforcing` | true | 지정한 AppArmor 프로필 하나 |
| LNX-02 | Linux | `journal_persistent` | true | journald의 영구 보관 설정 |
| LNX-03 | Linux | `auditd_active` | true | 자료 생성 당시 감사 서비스의 상태 |
| LNX-04 | Linux | `export_other_write` | false | 공유 자원의 기타 사용자 쓰기 모드 비트 |
| WIN-01 | Windows | `domain_firewall_enabled` | true | 도메인 방화벽 프로필 설정 |
| WIN-02 | Windows | `audit_logon_failure` | true | 실패한 로그온의 감사 설정 |
| WIN-03 | Windows | `eventlog_running` | true | 자료 생성 당시 이벤트 로그 서비스의 상태 |
| WIN-04 | Windows | `share_guest_write` | false | 제공한 공유 정책의 게스트 쓰기 값 |

값이 일치하면 `pass`, 다르면 `fail`입니다. 값이 없거나, 상충하거나, 명시적으로 누락·불명확하다고 표시된 경우 `unknown`입니다. 같은 값의 반복은 상충으로 보지 않습니다. 버전 미상은 `unknown`, 확인된 프로필이 규칙 범위 밖이면 `not_applicable`입니다. 지원 프로필에서 일부 검사만 선택한 경우 미선택 규칙을 `not_run`으로 기록합니다.

접근 정책의 단일 항목에서 실제 유효 권한을 추론할 수 없습니다. 로그 보관 설정만으로 과거 로그 보존 상태도 확인할 수 없습니다. 보고서의 근거 ID는 해당 실행 안에서 스냅샷 필드로 연결되며, 다른 실행에서는 같은 번호라도 다른 자료를 가리킬 수 있습니다.

## 전후 비교

서로 같은 익명 자산·출처 종류·OS·버전·아키텍처·스키마·규칙 버전의 두 기록을 생성 시각 순서로 선택합니다. 양쪽 모두 `pass` 또는 `fail`을 판정한 항목만 비교합니다. 결과에는 양쪽 자료의 생성·가져오기 시각, 원본 해시와 각 항목의 근거 ID가 남습니다. 실제 설정을 바꾼 시각은 자료에 없으므로 `changed_at`은 `null`입니다. `linux-normal.json`과 `linux-mismatch.json`을 비교하면 LNX-03의 값이 달라진 것을 확인할 수 있습니다.

## 평가 자료와 지표

`examples/`의 개발 예제와 `evaluation/inputs/`의 평가 자료를 분리했습니다. 평가 자료에는 숫자 식별자만 쓰고 항목 순서와 조합도 바꿨습니다. 규칙 엔진과 별개로 정의한 기대 상태와 근거 ID는 `evaluation/truth.json`에만 들어 있습니다. 평가기는 모든 결과와 정답을 대조하며 모델 입력 함수 `input_cases()`는 평가 스냅샷만 읽습니다. 이 묶음은 합성 자료의 회귀 시험에 사용합니다. 독립 현장 표본에 대한 일반화 성능은 미측정입니다.

정탐은 기준 불일치 정답을 `fail`로 판정한 수입니다. 오탐은 `pass` 정답에 `fail`을 낸 수, 누락은 `fail` 정답에 다른 상태를 낸 수입니다. `actual_positive`와 `actual_negative`는 각각 정답 `fail`과 `pass`의 수입니다. `unknown`과 적용 제외는 따로 셉니다. 상태 일치율은 전체 상태 조합을 분모로 삼습니다. 근거 일치율은 정답 근거가 있는 행에서 예상한 ID 집합과 실제 집합이 정확히 일치하고 모든 ID가 기록에 있는 비율입니다. 의미상 올바른 AI 설명의 비율은 이 지표로 측정하지 않습니다.

## 조사 메모

2026-12-07 원문을 확인했습니다. NIST SP 800-128은 조직의 설정 관리와 변경 모니터링을 다룹니다. 이 프로젝트는 설정 기준과 변경을 자료에 연결하는 데 그 개념을 사용했습니다. 위 표의 개별 기대값은 SYSTEX가 정했습니다. [NIST SP 800-128](https://csrc.nist.gov/pubs/sp/800/128/upd1/final)

Microsoft의 지침은 Windows 보안 기준을 권장 설정 묶음으로 정의하고, 운영 환경과 역할에 따른 적용을 설명합니다. 이 버전에서는 Microsoft 보안 기준 파일을 가져오거나 전체 항목을 검사하지 않습니다. [Microsoft Security baselines](https://learn.microsoft.com/en-us/windows/security/operating-system-security/device-management/windows-security-configuration-framework/windows-security-baselines)
