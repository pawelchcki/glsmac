"""Generate deterministic inputs while reserving every other case corpus."""

from copy import deepcopy
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from protocol import canonical, validate_cases


HARNESS = Path(__file__).resolve().parents[1]
TOPICS = ("combat-tactical", "base-lifecycle", "ai-strategy", "planet-events", "classic-smac")


def case_path(topic):
    if topic not in TOPICS:
        raise ValueError(f"unknown Wave 2 topic: {topic}")
    return HARNESS / "cases" / f"heldout-v2-{topic}.json"


class Builder:
    def __init__(self, topic, seed):
        self.topic = topic
        self.rng = random.Random(seed)
        self.cases = []
        self.seen = set()
        own = case_path(topic)
        for path in sorted(HARNESS.parents[1].rglob("cases/*.json")):
            if path != own:
                corpus = json.loads(path.read_bytes())
                self.seen.update((c["algorithm"], canonical(c["input"])) for c in corpus["cases"])

    def add(self, algorithm, data):
        key = algorithm, canonical(data)
        if key in self.seen:
            return False
        self.seen.add(key)
        self.cases.append({"id": f"v2-{self.topic}-{len(self.cases) + 1:04d}",
                           "algorithm": algorithm, "input": deepcopy(data)})
        return True

    def suite(self):
        suite = {"version": 1, "name": f"heldout-v2-{self.topic}", "cases": self.cases}
        validate_cases(suite)
        return suite


def write_suite(topic, suite):
    validate_cases(suite)
    target = case_path(topic)
    # Sibling generators may be scanning the corpus while this suite is written.
    with TemporaryDirectory(dir=target.parent) as temp:
        staged = Path(temp) / target.name
        staged.write_text(json.dumps(suite, indent=2, sort_keys=True, allow_nan=False) + "\n",
                          encoding="utf-8")
        staged.replace(target)
