import json

from systex import models
from systex.reports import cells, export
from systex.service import EXAMPLES, Service


def test_replay_source_id_resolves_and_old_embedded_id_remains_readable(tmp_path):
    svc = Service(tmp_path)
    first = svc.fuzz("parser", "v1", 42, 32, 5)
    assert first["payload"]["run_id"] == first["id"]
    # Old stores used a worker-side UUID; a stopped trial still retained complete groups.
    saved = svc.store.begin("lab", "중지한 번들 시험", "educational_model", first["config"])
    svc.store.finish(saved, "cancelled", {**first["payload"], "run_id": "old-worker-id", "status": "cancelled"})
    repeated = svc.reproduce(saved)
    assert repeated["status"] == "completed"
    assert repeated["payload"]["attempted"] == repeated["payload"]["reproduced"] > 0
    assert svc.store.get(repeated["payload"]["source_run_id"])["id"] == saved
    assert repeated["config"]["source_sha256"] == svc.store.get(saved)["output_sha256"]


def test_model_comparison_has_mixed_provenance_and_labeled_export(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "pi_device", lambda: None)
    svc = Service(tmp_path)
    sample = json.loads(EXAMPLES["linux-normal.json"].read_bytes())
    sample["source_kind"] = "user_snapshot"
    first = svc.diagnose(json.dumps(sample).encode())
    compared = svc.benchmark([first["id"]], "equal_cases", 10)
    assert compared["source_kind"] == "mixed"
    assert first["id"] in compared["config"]["source_ids"]
    model = svc.model(first["id"], "e2b")
    md = export(model, "md")[0].split("## 근거와 실행 기록")[0]
    assert model["config"]["source_id"] == first["id"]
    assert sample["snapshot_id"] in md and first["id"] in md
    assert "추론 장치" in md and (model["payload"]["reason"] or "") in md
    assert len(cells(compared)) >= 4


def test_standalone_comparison_carries_evidence_from_each_source(tmp_path):
    svc = Service(tmp_path)
    left = svc.diagnose(EXAMPLES["linux-normal.json"].read_bytes())
    right = svc.diagnose(EXAMPLES["linux-mismatch.json"].read_bytes())
    row = svc.compare(left["id"], right["id"])
    assert row["config"]["before_sha256"] == left["output_sha256"]
    assert row["config"]["after_sha256"] == right["output_sha256"]
    for change in row["payload"]["changes"]:
        for side in ("before", "after"):
            refs = row["payload"]["source_evidence"][side]
            assert all(key in refs for key in change[side + "_evidence_ids"])
    md = export(row, "md")[0].split("## 근거와 실행 기록")[0]
    assert left["id"] in md and right["id"] in md and "LNX-03" in md
