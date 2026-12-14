"""Portable regression tests against the frozen pre-extension run."""
import csv
import json
import math
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[1] / "reference"


def reference():
    """This lightweight manifest contains no sensor observations."""
    return json.loads((REFERENCE / "baseline.json").read_text(encoding="utf-8"))


def check_inputs(audit):
    """Fail early on variant files, including newline or orientation changes."""
    for name, digest in reference()["files"].items():
        if audit[name]["sha256"] != digest:
            raise ValueError(f"{name} differs from the benchmark. See README for version checks.")


def compare(actual, expected, key):
    """Allow floating-point roundoff but require exact keys and integer counts."""
    if isinstance(expected, dict) and isinstance(actual, dict) and actual.keys() == expected.keys():
        for field in expected:
            compare(actual[field], expected[field], f"{key}.{field}")
    elif isinstance(expected, float) and actual is not None:
        if not math.isclose(float(actual), expected, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(f"{key}: got {actual}, expected {expected}")
    elif actual != expected:
        raise ValueError(f"Reference mismatch at {key}")


def verify(params, hashes, rows, timing, events, tables):
    """Independently check the archived baseline and the sensitivity run counts."""
    ref = reference()
    compare(params, ref["models"], "models")
    compare(hashes, ref["alarms"], "alarm flags")
    for file, values in (("comparison", rows), ("alarm_persistence", timing)):
        with (REFERENCE / (file + ".csv")).open(encoding="utf-8") as stream:
            expected = list(csv.DictReader(stream))
        compare(len(values), len(expected), file)
        for i, (a, b) in enumerate(zip(values, expected)):
            compare(a, {k: v if k == "model" else float(v) for k, v in b.items()}, f"{file}.{i}")

    compare(len(events), len(ref["events"]), "events")
    for entry in events:
        name = "{fault:02}_{model}".format(**entry)
        event = entry["first_alarm_window"]
        start, end, shares = ref["events"][name]
        compare([event["start"], event["end"]], [start, end], name)
        compare({i["variable"]: i["q_share_pct"] for i in event["top_variables"]}, shares, name)

    for study, size in (("lag", 36), ("threshold", 48), ("persistence", 48)):
        table = tables[study]
        unique = {(r["fault"], r["lag"], r["quantile"], r["consecutive"]) for r in table}
        compare(len(table), size, study)
        compare(len(unique), size, study)
        for r in table:
            compare(r["fault_points"], 800, study)
            compare(r["normal_points"], 955 if study == "lag" else 958, study)
            compare(r["pre_points"], r["normal_points"] - 800, study)
            if study != "lag" and r["quantile"] == 0.95 and r["consecutive"] == 1:
                base = next(x for x in rows if x["model"] == r["model"] and x["fault"] == r["fault"])
                compare({k: r[k] for k in base}, base, study)
    return dict(status="PASS", baseline_rows=len(rows), alarm_flags=12 * 958,
                event_windows=len(events), three_hit_rows=len(timing),
                sensitivity_rows={k: len(v) for k, v in tables.items()})
