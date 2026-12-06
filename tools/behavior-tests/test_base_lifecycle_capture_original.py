"""Asset-free capture fixture, provenance, roster and boundary checks."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import capture_original as adapter, runtime
from compare import validate_observations
from generate_base_lifecycle_capture import generate
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, fingerprint
import unicorn_runtime


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/base-lifecycle-capture.json"
RECORD = ROOT / "observations/smacx-gog-2.0-base-lifecycle-capture.json"


class CaptureOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = json.loads(CASES.read_bytes())
        cls.record = json.loads(RECORD.read_bytes())
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_unique_valid_cases(self):
        cases = generate()
        self.assertEqual(CASES.read_text(), json.dumps(cases, separators=(",", ":"), sort_keys=True) + "\n")
        inputs = [fingerprint(adapter.validate_case(row)) for row in cases["cases"]]
        self.assertEqual(len(inputs), 1661)
        self.assertEqual(len(inputs), len(set(inputs)))

    def test_repeat_and_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["suite_sha256"],
                         "569dac22fbec80c5e148c489eba6bba674ca7c30f1d2d1d79ad5e4770cb55784")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "3d82ab105252b63cce72648d191bf43fb053bf6a4cfcac4d27f28c4e0980db01")
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["contract"]), (EXECUTABLE_SHA256, adapter.ALGORITHM))
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, module in (("adapter_sha256", adapter), ("runner_sha256", runtime),
                            ("runtime_sha256", unicorn_runtime)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_hash_rejection_before_optional_imports(self):
        guard = """
import runpy, sys
class Forbidden:
    def find_spec(self, name, *args):
        if name.split('.')[0] in ('unicorn', 'pefile'):
            raise AssertionError('optional dependency loaded before fingerprint check')
sys.meta_path.insert(0, Forbidden())
runpy.run_module('base_lifecycle.capture_original', run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "wrong.exe"
            image.write_bytes(b"synthetic fixture")
            request = dict(version=1, cases=self.suite["cases"][:1])
            process = subprocess.run([sys.executable, "-S", "-c", guard, "--exe", str(image)], cwd=ROOT,
                                     input=json.dumps(request), text=True, capture_output=True)
        self.assertEqual(process.returncode, 1)
        self.assertIn("unsupported executable SHA-256", process.stderr)
        self.assertEqual(process.stdout, "")

    def test_input_boundaries_and_incompatible_observation_points(self):
        baseline = self.suite["cases"][0]
        for field, value in (("population", 0), ("population", 128), ("population", True),
                             ("other_base_pops", [4, 7, 1]), ("other_base_pops", [False]),
                             ("other_base_pops", None), ("market_reserve", -1), ("market_deadline", 101),
                             ("defender_credits", -101), ("captor_credits", -1), ("protected_home", 1),
                             ("objective", "foreign"), ("facilities", [1, 1]), ("facilities", [3, 2]),
                             ("facilities", [0]), ("facilities", [[3]]), ("facilities", [42]),
                             ("rng_seed", 2**32), ("defender_only_techs", -1), ("shared_techs", 33),
                             ("follow_acquisition", True), ("extra", "value")):
            row = deepcopy(baseline)
            row["input"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                adapter.validate_case(row)
        row = deepcopy(self.suite["cases"][-1])
        row["input"].update(spoils_of_war=True, defender_only_techs=2)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(row)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(baseline, algorithm="other.v1"))
        row = deepcopy(baseline)
        del row["input"]["visible"]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(row)

    def test_roster_counts_slot_identity_and_project_locations(self):
        for row in self.suite["cases"]:
            data = row["input"]
            out = self.outputs[row["id"]]
            bases = out["bases"]
            with self.subTest(row["id"]):
                self.assertEqual(out["captor_bases"], sum(b["owner"] == 1 for b in bases))
                self.assertEqual(out["defender_bases"], sum(b["owner"] == 2 for b in bases))
                self.assertEqual([(b["x"], b["y"]) for b in bases].count((12, 2)), 1)
                merchant = bases[out["merchant_exchange_base"]]
                self.assertEqual((merchant["x"], merchant["y"], merchant["owner"]), (12, 2, 1))
                self.assertEqual(len(set((b["x"], b["y"]) for b in bases)), len(bases))
                if out["genome_project_base"] >= 0:
                    genome = bases[out["genome_project_base"]]
                    self.assertTrue(data["host_project"])
                    self.assertEqual((genome["x"], genome["y"], genome["owner"]), (6, 4, 1))
                for base in bases:
                    self.assertGreater(base["population"], 0)
                    self.assertEqual(base["facilities"], sorted(set(base["facilities"])))

    def test_size_one_project_and_visibility_witnesses(self):
        destroyed = self.outputs["population-1-none-11000"]
        self.assertEqual((destroyed["genome_project_base"], destroyed["merchant_exchange_base"],
                          destroyed["captor_bases"]), (-2, 2, 1))
        for key in ("population-1-none-10000", "population-1-none-11001",
                    "population-1-none-11100", "population-1-project_bases-11000"):
            out = self.outputs[key]
            self.assertEqual(out["genome_project_base"], 0)
            self.assertEqual(out["bases"][0]["population"], 1)
        baseline = self.outputs["baseline"]
        target = baseline["bases"][0]
        self.assertEqual((target["owner"], target["former_owner"], target["population"],
                          target["assimilation_turns"], target["nerve_staple_turns"]), (1, 2, 3, 50, 0))

    def test_hq_threshold_relocation_rounding_and_active_market(self):
        for key, defender, captor, quote, new_hq in (
            ("hq-999-2x12-7-51", 793, 236, 210, []),
            ("hq-1000-2x12-7-51", 0, 233, 210, [2]),
            ("hq-1000-5x5-0-50", 0, 289, 266, [1]),
            ("hq-1000-last-7-50", 200, 823, 800, []),
            ("hq-1000-last-7-51", 204, 826, 800, []),
        ):
            out = self.outputs[key]
            hqs = [index for index, base in enumerate(out["bases"])
                   if base["owner"] == 2 and 1 in base["facilities"]]
            self.assertEqual((out["defender_credits"], out["captor_credits"], out["energy_quote"], hqs),
                             (defender, captor, quote, new_hq), key)
        self.assertEqual(self.outputs["hq-1000-last-7-51"]["market_reserve"], 0)
        self.assertEqual(self.outputs["hq-1000-last-7-50"]["market_reserve"], 7)

    def test_seeded_facility_survival(self):
        masks = []
        for seed in range(32):
            facilities = self.outputs[f"facilities-41-seed-{seed}"]["bases"][0]["facilities"]
            self.assertIn(26, facilities)
            self.assertTrue({1, 3, 6}.isdisjoint(facilities))
            masks.append(tuple(facilities))
        self.assertEqual(len(set(masks)), 32)
        self.assertIn(8, masks[0])
        self.assertNotIn(8, masks[1])

    def test_theft_dispatch_research_and_sole_tech_acquisition(self):
        positive, absent = 0, 0
        for row in self.suite["cases"]:
            data = row["input"]
            out = self.outputs[row["id"]]
            picker = out["tech_picker"]
            if picker is not None:
                self.assertEqual(picker, dict(captor=1, source=2, mode=0))
                self.assertEqual(out["captor_research"], 13)
            if data["follow_acquisition"]:
                result = out["acquisition"]
                self.assertEqual((result["captor"], result["source"]), (1, 2))
                observed = (result["selected"], result["tech_77_owners"], result["tech_77_source"])
                if data["defender_only_techs"]:
                    self.assertEqual(observed, (77, 6, 2))
                    positive += 1
                else:
                    self.assertEqual(observed, (9999, 0, 0))
                    absent += 1
            else:
                self.assertIsNone(out["acquisition"])
        self.assertEqual((positive, absent), (36, 36))
        self.assertEqual(self.outputs["technology-15-1-7-00"]["captor_research"], 78)
        self.assertIsNone(self.outputs["technology-15-1-7-00"]["tech_picker"])


if __name__ == "__main__":
    unittest.main()
