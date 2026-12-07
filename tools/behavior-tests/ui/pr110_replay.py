"""Run isolated GSE workers and compare named measurements with clean recordings."""

import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fast
from compare import iter_differences, read_json, validate_observations


def read_cases(slug):
    suite = read_json(HERE / "cases" / f"{slug}.json")
    record = read_json(HERE / "observations" / f"smacx-gog-2.0-{slug}.json")
    outputs = validate_observations(record, suite)
    return [(case, outputs[case["id"]]) for case in suite["cases"]]


def run_suite(runtime, suite_id):
    catalog = fast.load_catalog(fast.DEFAULT_CATALOG)
    suite = next(s for s in catalog["suites"] if s["id"] == suite_id)
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        snapshot = work / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()), encoding="utf-8")
        result = fast.run_suite(suite, runtime.resolve(), snapshot, work, 120)
        output = (work / f"{suite_id}.log").read_text(encoding="utf-8")
        if result["status"] != "passed":
            raise RuntimeError(f"{suite_id}: {result.get('reason')}\n{output}")
        return output


class Checkpoint:
    """Count complete field comparisons. A vector or record counts once."""

    def __init__(self, case_id, point_id):
        self.path = f"{case_id}.{point_id}"
        self.fields = set()

    def equal(self, field, actual, expected):
        path = f"{self.path}.{field}"
        if field in self.fields:
            raise ValueError(f"{path} was already compared")
        delta = next(iter_differences(expected, actual, path), None)
        if delta:
            raise ValueError(json.dumps(delta, ensure_ascii=False))
        self.fields.add(field)

    @property
    def count(self):
        return len(self.fields)
