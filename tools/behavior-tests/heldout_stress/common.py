"""Generate held-out protocol inputs without reading reference answers."""

from copy import deepcopy
import json
from pathlib import Path
import random

from protocol import canonical, validate_cases


HARNESS = Path(__file__).resolve().parents[1]
TOPICS = ("combat", "economy", "world", "diplomacy-units", "ai-smax")


def case_path(topic):
    if topic not in TOPICS:
        raise ValueError(f"unknown held-out suite: {topic}")
    return HARNESS / "cases" / f"heldout-stress-{topic}.json"


def input_key(case):
    return case["algorithm"], canonical(case["input"])


def existing_inputs():
    # Include nested UI, economy and state-trace corpora, and earlier blind suites.
    reserved = {case_path(topic) for topic in TOPICS}
    seen = set()
    for path in sorted(HARNESS.parents[1].rglob("cases/*.json")):
        if path not in reserved:
            suite = json.loads(path.read_text(encoding="utf-8"))
            seen.update(input_key(case) for case in suite["cases"])
    return seen


class Builder:
    def __init__(self, topic, seed):
        self.topic = topic
        self.rng = random.Random(seed)
        self.seen = existing_inputs()
        self.cases = []

    def add(self, algorithm, data):
        key = algorithm, canonical(data)
        if key in self.seen:
            return False
        self.seen.add(key)
        self.cases.append({"id": f"{self.topic}-{len(self.cases) + 1:04d}",
                           "algorithm": algorithm, "input": deepcopy(data)})
        return True

    def suite(self):
        suite = {"version": 1, "name": f"heldout-stress-{self.topic}", "cases": self.cases}
        validate_cases(suite)
        return suite


def write_suite(topic, suite):
    validate_cases(suite)
    case_path(topic).write_text(json.dumps(suite, indent=2, sort_keys=True) + "\n",
                                encoding="utf-8")
