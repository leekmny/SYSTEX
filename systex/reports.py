"""Standalone exports retain the audit trail even without the web application."""
import csv
import io
import json
import re
from html import escape


SOURCE = {"synthetic_fixture": "합성 자료", "educational_model": "번들 교육용 모델", "user_snapshot": "사용자 제공 자료",
          "mixed": "복합 출처"}
KIND = {"diagnosis":"설정 진단", "lab":"교육용 시험", "replay":"재현", "compare":"전후 비교",
        "model":"모델 설명", "benchmark":"모델 비교", "evaluation":"독립 평가"}
STATUS = {"completed":"완료", "pass":"일치", "fail":"기준 불일치", "unknown":"판정 보류",
          "not_applicable":"적용 제외", "not_run":"미실행", "running":"실행 중", "error":"오류",
          "unverified":"근거 미확인", "cancelled":"중지", "timeout":"시간 초과", "interrupted":"중단",
          "budget_exhausted":"예산 소진"}


def pretty(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def cells(record):
    payload = record["payload"]
    rows = [["항목", "판정 또는 값", "근거 ID", "설명"]]
    def metric(label, value, note=""):
        rows.append([label, "미측정" if value is None else value, "", note])

    if payload.get("reason"):
        metric("실행 사유", payload["reason"])
    for row in payload.get("results", []):
        if isinstance(row, dict):
            result = STATUS.get(row.get("status"), row.get("status", ""))
            if "reproduced" in row:
                result = "재현 일치" if row["reproduced"] else "재현 불일치"
            rows.append([row.get("title") or row.get("label") or row.get("check_id") or row.get("evidence_id", "재현"),
                         result, ", ".join(row.get("evidence_ids",[])), row.get("reason","")])
    if record["kind"] == "lab":
        for key, label in (("executed","실행 사례"),("valid","유효 입력"),("expected_rejections","예상한 거부"),
                           ("violations","계약 위반 발생"),("unique_findings","중복 분류 후 그룹")):
            rows.append([label, payload.get(key,"미측정"), "", ""])
    if record["kind"] == "benchmark":
        for arm in payload.get("arms", []):
            model = "AI 없음" if arm["model"] == "none" else arm["model"].upper()
            metric(model, STATUS.get(arm["status"],arm["status"]), arm.get("reason",""))
            metric(f"{model} 완료 작업", arm.get("completed_tasks"), f"전체 {payload['tasks_per_arm']}개")
            rate = arm.get("evidence_exact_rate")
            metric(f"{model} 근거 일치율", None if rate is None else f"{rate:.1%}",
                   f"근거 집합 일치 {arm.get('exact_evidence',0)}건 / 유효 설명 {arm.get('valid_responses',0)}건")
            metric(f"{model} 경과 시간(초)",arm.get("elapsed_seconds"))
    if record["kind"] == "model":
        metric("선택 모델", record["config"].get("model"))
        metric("추론 장치", payload.get("inference_device"))
        info = payload.get("metrics", {})
        for key,label in (("load_seconds","모델 로드 시간(초)"),("inference_seconds","추론 시간(초)"),
                          ("valid_responses","유효한 설명 수"),("retries","재시도 수")):
            metric(label, info.get(key))
        for annotation in payload.get("annotations", []):
            answer = annotation.get("answer")
            if answer:
                review = annotation["review"]
                rows.append([answer["check_id"], "인용 근거 확인" if review["citations_verified"] else "인용 근거 미확인",
                             ", ".join(answer["evidence_ids"]), answer["explanation"]])
            else:
                metric(annotation.get("check_id","모델 설명"),"오류",", ".join(annotation.get("errors", [])))
    if record["kind"] == "compare" and "comparable" in payload:
        metric("비교 가능 여부","가능" if payload["comparable"] else "범위 밖")
        if "compared" in payload:
            metric("비교한 항목 수", payload["compared"])
        for row in payload.get("changes", []):
            rows.append([row["check_id"]+" "+row["title"],
                         STATUS.get(row["before_status"],row["before_status"])+" → "+STATUS.get(row["after_status"],row["after_status"]),
                         "이전 "+", ".join(row["before_evidence_ids"])+" / 이후 "+", ".join(row["after_evidence_ids"]),""])
        if "violation_delta" in payload:
            metric("계약 위반 증감", payload["violation_delta"])
    if record["kind"] == "evaluation":
        for key,label in (("case_count","평가 스냅샷 수"),("true_positive","정탐"),("false_positive","오탐"),
                          ("false_negative","누락"),("unknown","판정 보류"),("excluded","적용 제외"),
                          ("evidence_matches","근거 일치 수"),("evidence_denominator","근거 평가 분모")):
            metric(label,payload.get(key))
    if record["kind"] == "replay":
        metric("재현 시도",payload.get("attempted"))
        metric("재현 일치",payload.get("reproduced"))
    return rows


def spreadsheet_safe(value):
    raw = str(value)
    if raw.lstrip().startswith(("=", "+", "-", "@")) or raw.startswith(("\t","\r","\n")):
        return "'" + raw
    return raw


def export(record, fmt):
    if fmt == "json":
        return pretty(record), "application/json"
    source = SOURCE.get(record["source_kind"], record["source_kind"])
    title = f"SYSTEX · {KIND.get(record['kind'], record['kind'])} 보고서"
    meta = [["실행 ID",record["id"]],["자료 출처",source],["상태",record["status"]],["시작",record["created_at"]],
            ["실행 환경", f"{record['runtime_os']} / {record['architecture']}"],["출력 SHA-256",record["output_sha256"] or "집계 중"]]
    config = record["config"]
    for key,label in (("source_id","원본 실행 ID"),("source_snapshot_id","원본 스냅샷 ID"),("source_sha256","원본 출력 SHA-256"),
                      ("before","이전 실행 ID"),("after","이후 실행 ID"),("before_sha256","이전 출력 SHA-256"),
                      ("after_sha256","이후 출력 SHA-256")):
        if key in config:
            meta.append([label,config[key]])
    if "source_ids" in config:
        meta.append(["원본 진단 실행 ID",", ".join(config["source_ids"])])
    rows = cells(record)
    scope = "설정 판정은 제공된 스냅샷 범위에 적용됩니다. 번들 시험은 프로젝트의 가상 데이터 모델을 측정합니다."
    if fmt == "csv":
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        for row in [*meta, ["범위",scope], [], *rows]:
            writer.writerow([spreadsheet_safe(x) for x in row])
        # One field per scalar keeps individual CSV cells small, even for large lab runs.
        def leaves(obj, path):
            if isinstance(obj, (dict,list)):
                items = obj.items() if isinstance(obj,dict) else enumerate(obj)
                for k,v in items:
                    yield from leaves(v, f"{path}/{k}")
            else:
                yield [spreadsheet_safe(path), spreadsheet_safe(pretty(obj))]
        writer.writerow([])
        writer.writerow(["기록 위치","값 (JSON)"])
        writer.writerows(leaves(record,""))
        return "\ufeff" + out.getvalue(), "text/csv"
    detail = pretty(record)
    if fmt == "md":
        def clean(x):
            text = escape(str(x)).replace("\r"," ").replace("\n"," ")
            return re.sub(r"([\\|\[\]`*_!])", r"\\\1", text)
        table = "\n".join("| " + " | ".join(map(clean, row)) + " |" for row in [rows[0], ["---"]*4, *rows[1:]])
        # Fenced JSON cannot terminate its own block.
        fence = "`" * (max([2]+[len(x) for x in re.findall(r"`+", detail)])+1)
        return (f"# {title}\n\n" + "\n".join(f"- {k} {clean(v)}" for k,v in meta)
                + f"\n\n{scope}\n\n{table}\n\n## 근거와 실행 기록\n\n{fence}json\n{detail}\n{fence}\n"), "text/markdown"
    if fmt != "html":
        raise ValueError("지원하는 보고서는 HTML, Markdown, JSON, CSV입니다.")
    header = "".join(f"<th>{escape(k)}</th>" for k in rows[0])
    body = "".join("<tr>"+"".join(f"<td>{escape(str(c))}</td>" for c in row)+"</tr>" for row in rows[1:])
    fields = "".join(f"<dt>{k}</dt><dd>{escape(str(v))}</dd>" for k,v in meta)
    return (f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title><style>body{{font:16px/1.65 system-ui,sans-serif;max-width:64rem;margin:auto;padding:2rem;color:#172a34}}
dt,th{{font-weight:700}}dd{{margin:0 0 .5rem;overflow-wrap:anywhere}}table{{width:100%;border-collapse:collapse}}
th,td{{text-align:left;border-bottom:1px solid #aab9bc;padding:.4rem}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f5f4;padding:1rem}}</style>
<main><h1>{title}</h1><dl>{fields}</dl><p>{scope}</p><table><thead><tr>{header}</tr></thead>
<tbody>{body}</tbody></table><h2>근거와 실행 기록</h2><pre>{escape(detail)}</pre></main></html>""", "text/html")
