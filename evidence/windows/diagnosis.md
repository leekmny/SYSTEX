# SYSTEX · 설정 진단 보고서

- 실행 ID 7e3d29fc75294026bb5e7b592a4ecd4c
- 자료 출처 합성 자료
- 상태 completed
- 시작 2026-12-07T05:10:07.196+00:00
- 실행 환경 Windows / AMD64
- 출력 SHA-256 03dd50ba0ed8574f860a4134c9cfdbc47a952c8690ef6834195d258ce8ab1e4c

설정 판정은 제공된 스냅샷 범위에 적용됩니다. 번들 시험은 프로젝트의 가상 데이터 모델을 측정합니다.

| 항목 | 판정 또는 값 | 근거 ID | 설명 |
| --- | --- | --- | --- |
| 설정 기준 검토 기록 | 일치 | E001 | 스냅샷의 값이 교육용 기준과 일치합니다. |
| AppArmor 프로필 강제 모드 | 일치 | E002 | 스냅샷의 값이 교육용 기준과 일치합니다. |
| 저널 영구 보관 설정 | 일치 | E003 | 스냅샷의 값이 교육용 기준과 일치합니다. |
| 감사 서비스 상태 | 기준 불일치 | E004 | 스냅샷의 값이 교육용 기준과 다릅니다. |
| 공유 자원의 기타 사용자 쓰기 | 일치 | E005 | 스냅샷의 값이 교육용 기준과 일치합니다. |
| 도메인 프로필 방화벽 | 적용 제외 | M001 | 다른 OS에 적용하는 규칙입니다. |
| 로그온 실패 감사 | 적용 제외 | M001 | 다른 OS에 적용하는 규칙입니다. |
| 이벤트 로그 서비스 상태 | 적용 제외 | M001 | 다른 OS에 적용하는 규칙입니다. |
| 공유 자원의 게스트 쓰기 | 적용 제외 | M001 | 다른 OS에 적용하는 규칙입니다. |

## 근거와 실행 기록

```json
{
  "id": "7e3d29fc75294026bb5e7b592a4ecd4c",
  "kind": "diagnosis",
  "label": "linux · snap-101",
  "status": "completed",
  "source_kind": "synthetic_fixture",
  "created_at": "2026-12-07T05:10:07.196+00:00",
  "finished_at": "2026-12-07T05:10:07.205+00:00",
  "app_version": "1.0.0",
  "architecture": "AMD64",
  "runtime_os": "Windows",
  "config": {
    "engine": "snapshot-1.0",
    "input_sha256": "4596255009da1da6469db671108d63bf8ac9d74adff927a9b5805d4ecc6b6f7f"
  },
  "config_sha256": "ca32004a90229bbcb3c5edc61a98f3f5580ab07a04adb51b578ee7b2ef22b11e",
  "payload": {
    "elapsed_seconds": 0.0,
    "engine_version": "snapshot-1.0",
    "evidence": {
      "E001": {
        "field": "baseline_reviewed",
        "kind": "fact",
        "pointer": "/facts/0",
        "source": "review_record",
        "value": true
      },
      "E002": {
        "field": "apparmor_profile_enforcing",
        "kind": "fact",
        "pointer": "/facts/1",
        "source": "policy_export",
        "value": true
      },
      "E003": {
        "field": "journal_persistent",
        "kind": "fact",
        "pointer": "/facts/2",
        "source": "audit_export",
        "value": true
      },
      "E004": {
        "field": "auditd_active",
        "kind": "fact",
        "pointer": "/facts/3",
        "source": "service_export",
        "value": false
      },
      "E005": {
        "field": "export_other_write",
        "kind": "fact",
        "pointer": "/facts/4",
        "source": "access_export",
        "value": false
      },
      "M001": {
        "field": "os_family",
        "kind": "scope",
        "pointer": "/os_family",
        "value": "linux"
      },
      "M002": {
        "field": "os_version",
        "kind": "scope",
        "pointer": "/os_version",
        "value": "debian-12"
      },
      "M003": {
        "field": "facts_count",
        "kind": "inventory",
        "pointer": "/facts",
        "value": 5
      }
    },
    "input_sha256": "4596255009da1da6469db671108d63bf8ac9d74adff927a9b5805d4ecc6b6f7f",
    "results": [
      {
        "applicable_os": "both",
        "applicable_versions": [
          "debian-12",
          "debian-13",
          "ubuntu-24.04",
          "11-23H2",
          "11-24H2"
        ],
        "assumption": "같은 기준을 검토했는지 자료 작성자가 표시합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "CFG-01",
        "condition": "baseline_reviewed = true",
        "evidence_ids": [
          "E001"
        ],
        "expected_value": true,
        "reason": "스냅샷의 값이 교육용 기준과 일치합니다.",
        "required_field": "baseline_reviewed",
        "status": "pass",
        "title": "설정 기준 검토 기록"
      },
      {
        "applicable_os": "linux",
        "applicable_versions": [
          "debian-12",
          "debian-13",
          "ubuntu-24.04"
        ],
        "assumption": "지정한 시험 프로필 하나에 적용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "LNX-01",
        "condition": "apparmor_profile_enforcing = true",
        "evidence_ids": [
          "E002"
        ],
        "expected_value": true,
        "reason": "스냅샷의 값이 교육용 기준과 일치합니다.",
        "required_field": "apparmor_profile_enforcing",
        "status": "pass",
        "title": "AppArmor 프로필 강제 모드"
      },
      {
        "applicable_os": "linux",
        "applicable_versions": [
          "debian-12",
          "debian-13",
          "ubuntu-24.04"
        ],
        "assumption": "제공한 journald 저장 설정을 사용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "LNX-02",
        "condition": "journal_persistent = true",
        "evidence_ids": [
          "E003"
        ],
        "expected_value": true,
        "reason": "스냅샷의 값이 교육용 기준과 일치합니다.",
        "required_field": "journal_persistent",
        "status": "pass",
        "title": "저널 영구 보관 설정"
      },
      {
        "applicable_os": "linux",
        "applicable_versions": [
          "debian-12",
          "debian-13",
          "ubuntu-24.04"
        ],
        "assumption": "수집 당시의 auditd 상태를 사용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "LNX-03",
        "condition": "auditd_active = true",
        "evidence_ids": [
          "E004"
        ],
        "expected_value": true,
        "reason": "스냅샷의 값이 교육용 기준과 다릅니다.",
        "required_field": "auditd_active",
        "status": "fail",
        "title": "감사 서비스 상태"
      },
      {
        "applicable_os": "linux",
        "applicable_versions": [
          "debian-12",
          "debian-13",
          "ubuntu-24.04"
        ],
        "assumption": "표시된 모드 비트 한 항목만 비교합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "LNX-04",
        "condition": "export_other_write = false",
        "evidence_ids": [
          "E005"
        ],
        "expected_value": false,
        "reason": "스냅샷의 값이 교육용 기준과 일치합니다.",
        "required_field": "export_other_write",
        "status": "pass",
        "title": "공유 자원의 기타 사용자 쓰기"
      },
      {
        "applicable_os": "windows",
        "applicable_versions": [
          "11-23H2",
          "11-24H2"
        ],
        "assumption": "도메인 프로필의 설정값을 사용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "WIN-01",
        "condition": "domain_firewall_enabled = true",
        "evidence_ids": [
          "M001"
        ],
        "expected_value": true,
        "reason": "다른 OS에 적용하는 규칙입니다.",
        "required_field": "domain_firewall_enabled",
        "status": "not_applicable",
        "title": "도메인 프로필 방화벽"
      },
      {
        "applicable_os": "windows",
        "applicable_versions": [
          "11-23H2",
          "11-24H2"
        ],
        "assumption": "자료에 기록된 로그온 실패 감사 값을 사용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "WIN-02",
        "condition": "audit_logon_failure = true",
        "evidence_ids": [
          "M001"
        ],
        "expected_value": true,
        "reason": "다른 OS에 적용하는 규칙입니다.",
        "required_field": "audit_logon_failure",
        "status": "not_applicable",
        "title": "로그온 실패 감사"
      },
      {
        "applicable_os": "windows",
        "applicable_versions": [
          "11-23H2",
          "11-24H2"
        ],
        "assumption": "수집 당시의 Windows Event Log 서비스 상태를 사용합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "WIN-03",
        "condition": "eventlog_running = true",
        "evidence_ids": [
          "M001"
        ],
        "expected_value": true,
        "reason": "다른 OS에 적용하는 규칙입니다.",
        "required_field": "eventlog_running",
        "status": "not_applicable",
        "title": "이벤트 로그 서비스 상태"
      },
      {
        "applicable_os": "windows",
        "applicable_versions": [
          "11-23H2",
          "11-24H2"
        ],
        "assumption": "자료에 명시된 게스트 공유 쓰기 설정 한 항목만 비교합니다.",
        "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        "check_id": "WIN-04",
        "condition": "share_guest_write = false",
        "evidence_ids": [
          "M001"
        ],
        "expected_value": false,
        "reason": "다른 OS에 적용하는 규칙입니다.",
        "required_field": "share_guest_write",
        "status": "not_applicable",
        "title": "공유 자원의 게스트 쓰기"
      }
    ],
    "snapshot": {
      "architecture": "aarch64",
      "asset_id": "asset-100",
      "created_at": "2026-05-02T09:00:00+09:00",
      "facts": [
        {
          "field": "baseline_reviewed",
          "source": "review_record",
          "value": true
        },
        {
          "field": "apparmor_profile_enforcing",
          "source": "policy_export",
          "value": true
        },
        {
          "field": "journal_persistent",
          "source": "audit_export",
          "value": true
        },
        {
          "field": "auditd_active",
          "source": "service_export",
          "value": false
        },
        {
          "field": "export_other_write",
          "source": "access_export",
          "value": false
        }
      ],
      "gaps": [],
      "imported_at": "2026-12-07T05:10:07.196068+00:00",
      "os_family": "linux",
      "os_version": "debian-12",
      "schema_version": "1",
      "snapshot_id": "snap-101",
      "source_kind": "synthetic_fixture"
    },
    "summary": {
      "fail": 1,
      "not_applicable": 4,
      "not_run": 0,
      "pass": 4,
      "unknown": 0
    }
  },
  "output_sha256": "03dd50ba0ed8574f860a4134c9cfdbc47a952c8690ef6834195d258ce8ab1e4c",
  "stop_requested": 0
}
```
