"""Pure-data teaching fixtures and a fixed, bounded test driver."""

import hashlib
import json
import random
import sys


ENGINE = "systex-lab/1"
TARGETS = {"parser": "label_set", "policy": "relation_count"}
VERSIONS = ("v1", "v2")
MAX_STEPS = 12
LABELS = ("audit", "log", "trace")
SUBJECTS = ("s0", "s1", "s2")
RESOURCES = ("r0", "r1", "r2")


def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


class InputRejected(Exception):
    """Ordinary rejection by the teaching fixture."""


def normalize(sample, version):
    if not isinstance(sample, dict) or set(sample) != {"labels"}:
        raise InputRejected()
    labels = sample["labels"]
    if not isinstance(labels, list) or len(labels) > MAX_STEPS:
        raise InputRejected()
    values = []
    for raw in labels:
        if type(raw) is not str or raw.strip().lower() not in LABELS:
            raise InputRejected()
        # Revision 1 removes duplicates before canonicalizing display labels.
        value = raw if version == "v1" else raw.strip().lower()
        if value not in values:
            values.append(value)
    return sorted(value.strip().lower() for value in values)


def count_relations(sample, version):
    if not isinstance(sample, dict) or set(sample) != {"steps"}:
        raise InputRejected()
    steps = sample["steps"]
    if not isinstance(steps, list) or len(steps) > MAX_STEPS:
        raise InputRejected()
    relationships = set()
    display_count = 0
    history = []
    for step in steps:
        if not isinstance(step, list) or len(step) != 3:
            raise InputRejected()
        action, subject, resource = step
        if subject not in SUBJECTS or resource not in RESOURCES:
            raise InputRejected()
        pair = (subject, resource)
        if action == "add":
            if version == "v1" or pair not in relationships:
                display_count += 1
            relationships.add(pair)
        elif action == "remove":
            if pair in relationships:
                display_count -= 1
                relationships.remove(pair)
        else:
            raise InputRejected()
        history.append(display_count)
    return history


def reference(target, sample):
    """Declarative contract over the whole input, independent of target state."""
    field = "labels" if target == "parser" else "steps"
    if type(sample) is not dict or set(sample) != {field}:
        return False, None
    rows = sample[field]
    if type(rows) is not list or len(rows) > MAX_STEPS:
        return False, None
    if target == "parser":
        if any(type(s) is not str or s.strip().lower() not in LABELS for s in rows):
            return False, None
        return True, [label for label in LABELS if any(s.strip().lower() == label for s in rows)]
    history = []
    last_action = {}
    for row in rows:
        if (type(row) is not list or len(row) != 3 or row[0] not in ("add", "remove")
                or row[1] not in SUBJECTS or row[2] not in RESOURCES):
            return False, None
        last_action[row[1], row[2]] = row[0]
        history.append(sum(action == "add" for action in last_action.values()))
    return True, history


def observe(target, version, sample):
    valid, expected = reference(target, sample)
    subject = normalize if target == "parser" else count_relations
    try:
        actual = subject(sample, version)
    except InputRejected:
        return ("unexpected_rejection" if valid else "expected_rejection", valid, expected, "rejected")
    except Exception as exc:
        return ("unexpected_exception", valid, expected, type(exc).__name__)
    if not valid:
        return "unexpected_acceptance", valid, "rejected", actual
    if actual != expected:
        return "result_mismatch", valid, expected, actual
    return "pass", valid, expected, actual


def samples(target, seed, cases):
    rng = random.Random(seed)
    field = "labels" if target == "parser" else "steps"
    previous = []
    for index in range(cases):
        if index % 3 == 2:
            method = "mutation"
            rows = previous.copy()
            if rows:
                chosen = rng.choice(rows)
                if target == "parser":
                    chosen = chosen.swapcase()
                rows.insert(rng.randrange(len(rows) + 1), chosen)
                rows = rows[:MAX_STEPS]
            if not rows or index % 9 == 2:
                rows.append("unlisted")
        elif target == "parser":
            method = "generation"
            rows = []
            for _ in range(rng.randrange(MAX_STEPS + 1)):
                text = rng.choice(LABELS)
                rows.append(rng.choice((text, text.upper(), " " + text)))
            previous = rows
        else:
            method = "state_generation"
            rows = [[rng.choice(("add", "remove")), rng.choice(SUBJECTS), rng.choice(RESOURCES)]
                    for _ in range(rng.randrange(MAX_STEPS + 1))]
            previous = rows
        yield method, {field: rows}


def minimize(target, version, sample, signature):
    """Single-row deletion until a complete pass makes no further progress."""
    field, = sample
    rows = sample[field][:]
    attempts = 0
    index = 0
    while index < len(rows):
        candidate = rows[:index] + rows[index + 1:]
        attempts += 1
        if observe(target, version, {field: candidate})[0] == signature:
            rows = candidate
            index = 0
        else:
            index += 1
    return {"status": "one_minimal_by_row_deletion", "attempts": attempts,
            "minimal_input": {field: rows}, "input_sha256": digest({field: rows})}


def working_set_peak():
    """Peak RSS/working set of this worker in bytes."""
    if sys.platform.startswith("linux"):
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if sys.platform == "win32":
        import psutil
        return psutil.Process().memory_info().peak_wset
    return None


def execute(send, target, version, seed, cases):
    corpus = hashlib.sha256()
    seen = set()
    batch = []
    for case, (method, sample) in enumerate(samples(target, seed, cases), 1):
        payload = encode(sample)
        if len(payload) > 512:
            raise RuntimeError("교육용 생성기의 크기 제한을 초과했습니다.")
        corpus.update(len(payload).to_bytes(2, "big") + payload)
        outcome, valid, expected, actual = observe(target, version, sample)
        event = {"case": case, "method": method, "outcome": outcome, "valid": valid}
        group = (valid, outcome)
        if outcome in ("pass", "expected_rejection") and group not in seen:
            seen.add(group)
            event.update(original_input=sample, input_sha256=digest(sample), actual=actual,
                         expected=expected if valid else "rejected")
        if outcome not in ("pass", "expected_rejection"):
            event.update(original_input=sample, input_sha256=digest(sample))
            if group not in seen:
                seen.add(group)
                matches = sum(observe(target, version, sample) == (outcome, valid, expected, actual)
                              for _ in range(2))
                event.update(expected=expected, actual=actual, minimization=minimize(target, version, sample, outcome),
                             reproduction={"attempted": 2, "reproduced": matches})
        batch.append(event)
        if len(batch) == 16 or case == cases:
            send({"events": batch, "input_corpus_sha256": corpus.hexdigest(),
                  "peak_rss_bytes": working_set_peak(), "done": case == cases})
            batch = []


def worker(pipe, target, version, seed, cases, replay_cases):
    def send(record):
        pipe.send_bytes(encode(record))
    try:
        if replay_cases is None:
            execute(send, target, version, seed, cases)
        else:
            results = []
            for evidence_id, sample, outcome, expected, actual in replay_cases:
                observed, _, reference_value, value = observe(target, version, sample)
                results.append({"evidence_id": evidence_id, "outcome": observed, "expected": reference_value,
                                "observed": value, "input_sha256": digest(sample),
                                "reproduced": (observed, reference_value, value) == (outcome, expected, actual)})
            send({"results": results, "done": True})
    finally:
        pipe.close()
