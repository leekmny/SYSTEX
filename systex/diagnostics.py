"""입력으로 받은 설정 사실을 SYSTEX 교육용 기준과 비교한다."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


MAX_BYTES = 64 * 1024
ENGINE_VERSION = "snapshot-1.0"
STATUSES = ("pass", "fail", "unknown", "not_applicable", "not_run")
VERSIONS = {"linux": ("debian-12", "debian-13", "ubuntu-24.04"), "windows": ("11-23H2", "11-24H2")}
FactKey = Literal[
    "baseline_reviewed", "apparmor_profile_enforcing", "journal_persistent",
    "auditd_active", "export_other_write", "domain_firewall_enabled",
    "audit_logon_failure", "eventlog_running", "share_guest_write",
]
Origin = Literal["policy_export", "service_export", "audit_export", "access_export", "review_record"]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class Fact(StrictModel):
    field: FactKey
    value: bool
    source: Origin


class Gap(StrictModel):
    field: FactKey
    reason: Literal["not_collected", "ambiguous"]


class Snapshot(StrictModel):
    schema_version: Literal["1"]
    snapshot_id: str = Field(pattern=r"^snap-[0-9]{3,12}$")
    asset_id: str = Field(pattern=r"^asset-[0-9]{3,12}$")
    os_family: Literal["linux", "windows"]
    os_version: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{0,31}$")] | None
    architecture: Literal["aarch64", "x86_64", "armv7l", "x86", "unknown"]
    created_at: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?(Z|[+-][0-9]{2}:[0-9]{2})$")
    source_kind: Literal["synthetic_fixture", "user_snapshot"]
    facts: list[Fact] = Field(max_length=128)
    gaps: list[Gap] = Field(max_length=32)

    @field_validator("created_at")
    @classmethod
    def valid_timestamp(cls, value):
        # Python 3.10 does not parse the Z suffix with fromisoformat().
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if not re.fullmatch(r".*(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)", value):
            raise ValueError("시차가 올바르지 않습니다.")
        stamp.astimezone(timezone.utc)
        return value

    @model_validator(mode="after")
    def profile_fields(self):
        fields = {r.field for r in RULES if r.family in (None, self.os_family)}
        if any(item.field not in fields for item in [*self.facts, *self.gaps]):
            raise ValueError("선택한 OS에서 사용할 수 없는 필드입니다.")
        return self


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    family: str | None
    field: str
    expected: bool
    assumption: str


RULES = (
    Rule("CFG-01", "설정 기준 검토 기록", None, "baseline_reviewed", True, "같은 기준을 검토했는지 자료 작성자가 표시합니다."),
    Rule("LNX-01", "AppArmor 프로필 강제 모드", "linux", "apparmor_profile_enforcing", True, "지정한 시험 프로필 하나에 적용합니다."),
    Rule("LNX-02", "저널 영구 보관 설정", "linux", "journal_persistent", True, "제공한 journald 저장 설정을 사용합니다."),
    Rule("LNX-03", "감사 서비스 상태", "linux", "auditd_active", True, "수집 당시의 auditd 상태를 사용합니다."),
    Rule("LNX-04", "공유 자원의 기타 사용자 쓰기", "linux", "export_other_write", False, "표시된 모드 비트 한 항목만 비교합니다."),
    Rule("WIN-01", "도메인 프로필 방화벽", "windows", "domain_firewall_enabled", True, "도메인 프로필의 설정값을 사용합니다."),
    Rule("WIN-02", "로그온 실패 감사", "windows", "audit_logon_failure", True, "자료에 기록된 로그온 실패 감사 값을 사용합니다."),
    Rule("WIN-03", "이벤트 로그 서비스 상태", "windows", "eventlog_running", True, "수집 당시의 Windows Event Log 서비스 상태를 사용합니다."),
    Rule("WIN-04", "공유 자원의 게스트 쓰기", "windows", "share_guest_write", False, "자료에 명시된 게스트 공유 쓰기 설정 한 항목만 비교합니다."),
)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("중복된 JSON 키가 있습니다.")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("JSON 표준 숫자만 허용합니다.")


def _read(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("스냅샷 크기는 1~65,536바이트여야 합니다.")
    try:
        value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise ValueError("UTF-8 JSON 스냅샷을 읽을 수 없습니다.") from None
    try:
        return Snapshot.model_validate(value).model_dump()
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_context=False)[0]
        allowed_names = set(Snapshot.model_fields) | {"field", "value", "source", "reason"}
        path = ".".join(str(key) if isinstance(key, int) or key in allowed_names else "추가필드" for key in error["loc"])
        raise ValueError(f"스냅샷 형식 오류 ({path or '문서'}, {error['type']})") from None
    except OverflowError:
        raise ValueError("표현 가능한 UTC 시각 범위를 벗어났습니다.") from None


def _judge(rule, snapshot, evidence, observations, selected):
    family, version = snapshot["os_family"], snapshot["os_version"]
    if rule.family not in (None, family):
        return "not_applicable", ["M001"], "다른 OS에 적용하는 규칙입니다."
    if version is None:
        return "unknown", ["M002"], "OS 버전을 알 수 없어 적용 여부를 판정할 수 없습니다."
    if version not in VERSIONS[family]:
        return "not_applicable", ["M001", "M002"], "이 버전은 규칙의 적용 범위 밖입니다."
    if selected is not None and rule.id not in selected:
        return "not_run", [], "이번 실행에서 이 규칙을 선택하지 않았습니다."
    ids = observations.get(rule.field, [])
    facts = {evidence[key]["value"] for key in ids if evidence[key]["kind"] == "fact"}
    if len(facts) > 1:
        return "unknown", ids, "같은 항목에 서로 다른 값이 기록됐습니다."
    if not facts or any(evidence[key]["kind"] == "gap" for key in ids):
        return "unknown", ids or ["M003"], "필요한 자료가 빠졌거나 작성자가 불명확하다고 표시했습니다."
    if rule.expected in facts:
        return "pass", ids, "스냅샷의 값이 교육용 기준과 일치합니다."
    return "fail", ids, "스냅샷의 값이 교육용 기준과 다릅니다."


def diagnose(raw: bytes, *, selected_checks=None) -> dict:
    snapshot = _read(raw)
    if selected_checks is not None:
        selected_checks = frozenset(selected_checks)
        if not selected_checks <= {r.id for r in RULES}:
            raise ValueError("등록하지 않은 검사 ID입니다.")
    snapshot["imported_at"] = datetime.now(timezone.utc).isoformat()
    evidence = {
        "M001": {"kind": "scope", "pointer": "/os_family", "field": "os_family", "value": snapshot["os_family"]},
        "M002": {"kind": "scope", "pointer": "/os_version", "field": "os_version", "value": snapshot["os_version"]},
        "M003": {"kind": "inventory", "pointer": "/facts", "field": "facts_count", "value": len(snapshot["facts"])},
    }
    observations = {}
    counter = 0
    for group, kind, value_field in (("facts", "fact", "value"), ("gaps", "gap", "reason")):
        for index, item in enumerate(snapshot[group]):
            counter += 1
            key = f"E{counter:03d}"
            evidence[key] = {**item, "kind": kind, "pointer": f"/{group}/{index}", "value": item[value_field]}
            observations.setdefault(item["field"], []).append(key)
    results = []
    for rule in RULES:
        status, ids, reason = _judge(rule, snapshot, evidence, observations, selected_checks)
        scope = list(VERSIONS[rule.family]) if rule.family else [v for versions in VERSIONS.values() for v in versions]
        results.append({
            "check_id": rule.id, "title": rule.title, "status": status, "reason": reason,
            "evidence_ids": ids, "required_field": rule.field, "applicable_os": rule.family or "both",
            "applicable_versions": scope, "expected_value": rule.expected, "assumption": rule.assumption,
            "condition": f"{rule.field} = {str(rule.expected).lower()}",
            "baseline_source": "SYSTEX 교육용 설정 기준 1.0 · docs/snapshot.md",
        })
    counts = Counter(item["status"] for item in results)
    return {
        "snapshot": snapshot, "engine_version": ENGINE_VERSION, "input_sha256": hashlib.sha256(raw).hexdigest(),
        "evidence": evidence, "results": results, "summary": {s: counts[s] for s in STATUSES},
    }


def compare(before: dict, after: dict) -> dict:
    left, right = before["snapshot"], after["snapshot"]
    keys = ("asset_id", "os_family", "os_version", "architecture", "source_kind", "schema_version")
    metadata_keys = (*keys, "snapshot_id", "created_at", "imported_at")
    report = {
        "before": {k: left[k] for k in metadata_keys}, "after": {k: right[k] for k in metadata_keys},
        "before_sha256": before["input_sha256"], "after_sha256": after["input_sha256"],
        "comparable": False, "changes": [], "compared": 0, "excluded": [],
        "changed_at": None, "reason": "", "scope": "동일 자산·프로필에서 양쪽 모두 값이 확정된 항목",
    }
    if any(left[k] != right[k] for k in keys) or before["engine_version"] != after["engine_version"]:
        report["reason"] = "자산, 자료 출처, 프로필 또는 규칙 버전이 달라 비교할 수 없습니다."
        return report
    if datetime.fromisoformat(right["created_at"].replace("Z", "+00:00")) <= datetime.fromisoformat(left["created_at"].replace("Z", "+00:00")):
        report["reason"] = "변경 후 자료의 생성 시각이 이전 자료보다 늦어야 합니다."
        return report
    prior = {r["check_id"]: r for r in before["results"]}
    for r in after["results"]:
        p = prior[r["check_id"]]
        row = {"check_id": r["check_id"], "title": r["title"], "before_status": p["status"], "after_status": r["status"],
               "before_evidence_ids": p["evidence_ids"], "after_evidence_ids": r["evidence_ids"]}
        if p["status"] not in ("pass", "fail") or r["status"] not in ("pass", "fail"):
            report["excluded"].append(row)
            continue
        report["compared"] += 1
        if p["status"] != r["status"]:
            report["changes"].append(row)
    report["comparable"] = report["compared"] > 0
    report["reason"] = "두 자료의 생성 시각 사이에 관측값이 달라진 항목을 표시합니다. 정확한 변경 시각은 미상입니다." if report["comparable"] else "양쪽 모두 판정할 수 있는 항목이 없습니다."
    return report
