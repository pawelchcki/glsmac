"""Cross-domain exclusion, independent regeneration and complete evidence bindings."""

import hashlib
import json
import os
import subprocess
import sys
import unittest

from audit import load_references
from compare import read_json, validate_observations
from heldout_stress.common import Builder, HARNESS
from heldout_stress.original import ADAPTERS, EXECUTABLE_SHA256
from protocol import canonical, fingerprint


class HeldOutIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_references(HARNESS / "heldout_stress/reference-catalog.json")
        cls.pins = read_json(HARNESS / "heldout_stress/fingerprints.json")

    def test_catalog_and_all_input_pairs(self):
        # Discover both corpora independently of the generator's exclusion code.
        held_out = set((HARNESS / "cases").glob("heldout-stress-*.json"))
        self.assertEqual(len(held_out), 5)
        self.assertEqual(held_out, {HARNESS / item["cases"] for item in self.catalog})
        self.assertEqual(set((HARNESS / "observations").glob("smacx-gog-2.0-heldout-stress-*.json")),
                         {HARNESS / item["observations"] for item in self.catalog})
        self.assertEqual({p.stem.removeprefix("heldout-stress-") for p in held_out}, set(self.pins))

        keys = {}
        ids = set()
        for path in sorted(held_out):
            rows = read_json(path)["cases"]
            self.assertGreaterEqual(len(rows), 1500)
            for row in rows:
                key = row["algorithm"], canonical(row["input"])
                if key in keys:
                    self.fail(f'duplicate held-out inputs: {row["id"]} and {keys[key]}')
                self.assertNotIn(row["id"], ids)
                keys[key] = row["id"]
                ids.add(row["id"])
        self.assertEqual({alg for alg, _ in keys}, set(ADAPTERS))
        for path in HARNESS.parents[1].rglob("cases/*.json"):
            if path not in held_out:
                for row in json.loads(path.read_bytes())["cases"]:
                    key = row["algorithm"], canonical(row["input"])
                    if key in keys:
                        self.fail(f'{path} {row["id"]} overlaps {keys[key]}')

    def test_builder_rejects_relabelled_existing_inputs_and_repeats(self):
        builder = Builder("combat", 0)
        existing = read_json(HARNESS / "cases/combat-psi.json")["cases"][0]
        self.assertFalse(builder.add(existing["algorithm"], dict(reversed(existing["input"].items()))))
        new = read_json(HARNESS / "cases/heldout-stress-combat.json")["cases"][0]
        self.assertTrue(builder.add(new["algorithm"], new["input"]))
        self.assertFalse(builder.add(new["algorithm"], new["input"]))
        self.assertEqual(len(builder.cases), 1)

    def test_deterministic_generation(self):
        # Different interpreter processes and hash seeds catch unordered sampling.
        for item in self.catalog:
            topic = item["id"].removeprefix("heldout-stress-")
            module = "generate_heldout_stress_" + topic.replace("-", "_")
            expected = fingerprint(read_json(HARNESS / item["cases"]))
            for seed in ("0", "577"):
                with self.subTest(topic=topic, hash_seed=seed):
                    command = [sys.executable, "-S", "-c",
                               f"from {module} import generate\n"
                               "from protocol import fingerprint\nprint(fingerprint(generate()))"]
                    env = dict(os.environ, PYTHONPATH=str(HARNESS), PYTHONHASHSEED=seed)
                    self.assertEqual(subprocess.check_output(command, env=env, text=True).strip(), expected)

    def test_repeat_two_and_third_run_fingerprints(self):
        dispatcher = hashlib.sha256((HARNESS / "heldout_stress/original.py").read_bytes()).hexdigest()
        for item in self.catalog:
            topic = item["id"].removeprefix("heldout-stress-")
            with self.subTest(topic=topic):
                pins = self.pins[topic]
                cases = read_json(HARNESS / item["cases"])
                path = HARNESS / item["observations"]
                record = read_json(path)
                validate_observations(record, cases)
                self.assertEqual(record["repeat"], 2)
                self.assertEqual(record["suite_sha256"], pins["suite_sha256"])
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), pins["record_file_sha256"])
                self.assertEqual(fingerprint(record["observations"]), pins["observations_sha256"])
                reference = record["reference"]
                self.assertEqual(reference["dispatcher_sha256"], dispatcher)
                self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
                self.assertEqual(set(reference["adapters"]), {ADAPTERS[c["algorithm"]] for c in cases["cases"]})
                for source in reference["adapters"].values():
                    self.assertEqual(source["kind"], "original-executable")
                    self.assertEqual(source["executable_sha256"], EXECUTABLE_SHA256)
                    self.assertEqual(source.get("engine_version", source.get("unicorn_version")), "2.1.4")

                # The pin came from compare.py's independent third execution. Bind it
                # to every ID, the full original provenance and an all-matched summary.
                matched_report = {
                    "version": 1, "suite_sha256": record["suite_sha256"],
                    "candidate": reference, "reference": reference,
                    "results": [{"id": c["id"], "status": "matched"} for c in cases["cases"]],
                    "summary": {"matched": len(cases["cases"]), "mismatched": 0, "errors": 0, "unsupported": 0},
                }
                self.assertEqual(fingerprint(matched_report), pins["third_compare_sha256"])
