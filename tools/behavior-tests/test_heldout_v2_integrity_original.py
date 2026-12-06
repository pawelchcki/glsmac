"""Asset-free corpus exclusion, independent regeneration and original evidence checks."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from audit import load_references
from compare import read_json, validate_observations, validate_reference_metadata
from heldout_stress_v2 import original
from heldout_stress_v2.common import Builder, HARNESS
from protocol import canonical, fingerprint


PACKAGE = HARNESS / "heldout_stress_v2"
TOPICS = {"combat-tactical", "base-lifecycle", "ai-strategy", "planet-events", "classic-smac"}


class WaveTwoIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_references(PACKAGE / "reference-catalog.json")

    def test_catalog_and_all_case_directories(self):
        own = {HARNESS / entry["cases"] for entry in self.catalog}
        self.assertEqual(own, {HARNESS / "cases" / f"heldout-v2-{topic}.json" for topic in TOPICS})
        self.assertEqual(own, set((HARNESS / "cases").glob("heldout-v2-*.json")))
        self.assertEqual({HARNESS / entry["observations"] for entry in self.catalog},
                         set((HARNESS / "observations").glob("*-heldout-v2-*.json")))
        keys = {}
        ids = set()
        for path in sorted(own):
            cases = read_json(path)["cases"]
            self.assertGreaterEqual(len(cases), 1500)
            for case in cases:
                identity = case["algorithm"], canonical(case["input"])
                if identity in keys:
                    self.fail(f"{case['id']} repeats {keys[identity]}")
                keys[identity] = case["id"]
                self.assertNotIn(case["id"], ids)
                ids.add(case["id"])

        # Scan the checkout independently of the generator, including nested corpora.
        for directory, _, filenames in os.walk(HARNESS.parents[1]):
            if Path(directory).name == "cases":
                for name in filenames:
                    path = Path(directory) / name
                    if path.suffix == ".json" and path not in own:
                        for case in json.loads(path.read_bytes())["cases"]:
                            key = case["algorithm"], canonical(case["input"])
                            if key in keys:
                                self.fail(f"{keys[key]} repeats {path} {case['id']}")

    def test_builder_reserves_old_cases_and_siblings(self):
        builder = Builder("combat-tactical", 1)
        for filename in ("classic-smac-ct-defender.json", "heldout-v2-classic-smac.json"):
            row = read_json(HARNESS / "cases" / filename)["cases"][0]
            reordered = dict(reversed(row["input"].items()))
            self.assertFalse(builder.add(row["algorithm"], reordered))
        own = read_json(HARNESS / "cases/heldout-v2-combat-tactical.json")["cases"][0]
        self.assertTrue(builder.add(own["algorithm"], own["input"]))
        self.assertFalse(builder.add(own["algorithm"], own["input"]))

    def test_regeneration_across_hash_seeds(self):
        for item in self.catalog:
            topic = item["id"].removeprefix("heldout-v2-")
            module = "generate_heldout_v2_" + topic.replace("-", "_")
            expected = fingerprint(read_json(HARNESS / item["cases"]))
            for seed in ("0", "2427"):
                with self.subTest(topic=topic, seed=seed):
                    env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(HARNESS))
                    code = f"from {module} import build\nfrom protocol import fingerprint\nprint(fingerprint(build()))"
                    digest = subprocess.check_output([sys.executable, "-S", "-c", code], env=env, text=True)
                    self.assertEqual(digest.strip(), expected)

    def test_recordings_and_third_original_replays(self):
        pins = read_json(PACKAGE / "fingerprints.json")
        self.assertEqual(set(pins), TOPICS)
        dispatcher_digest = hashlib.sha256(Path(original.__file__).read_bytes()).hexdigest()
        for item in self.catalog:
            topic = item["id"].removeprefix("heldout-v2-")
            with self.subTest(topic=topic):
                cases = read_json(HARNESS / item["cases"])
                path = HARNESS / item["observations"]
                record = read_json(path)
                validate_observations(record, cases)
                self.assertEqual(record["repeat"], 2)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), pins[topic]["record_file_sha256"])
                meta = record["reference"]
                digest = original.CLASSIC if topic == "classic-smac" else original.SMAX
                self.assertEqual(meta["executable_sha256"], digest)
                self.assertEqual(meta["dispatcher_sha256"], dispatcher_digest)
                self.assertEqual(set(meta["adapters"]), {original.ROUTES[topic][c["algorithm"]] for c in cases["cases"]})
                for source in meta["adapters"].values():
                    validate_reference_metadata(source)
                    self.assertEqual(source["executable_sha256"], digest)
                    self.assertEqual(source.get("engine_version", source.get("unicorn_version")), "2.1.4")

                # Compare the digest of the saved third run with the complete report
                # implied by an exact replay, including order and fresh runner metadata.
                report = {
                    "version": 1, "suite_sha256": record["suite_sha256"],
                    "candidate": meta, "reference": meta,
                    "results": [{"id": row["id"], "status": "matched"} for row in cases["cases"]],
                    "summary": dict(matched=len(cases["cases"]), mismatched=0, unsupported=0, errors=0),
                }
                self.assertEqual(fingerprint(report), pins[topic]["third_compare_sha256"])
