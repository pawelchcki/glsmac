"""Asset-free regression checks for Classic base-state evidence."""

from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_deep import ecology_garrison as adapter
from compare import read_json, validate_observations
from generate_classic_smac_deep_ecology_garrison import generate
from protocol import ProtocolError, canonical, fingerprint, probe_request

ROOT = Path(__file__).resolve().parent


class ClassicBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-deep-ecology-garrison.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-deep-ecology-garrison.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_complete_reproducible_original_evidence(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(ref["functions"], [
            dict(algorithm=key, function=name, address=hex(start), end=hex(end))
            for key, ranges in sorted(adapter.FUNCTIONS.items()) for name, start, end in ranges
        ])
        self.assertEqual(fingerprint(self.record["observations"]),
                         "f4258fd5e9669a9805900292eddf9d059d98060cda7fd62454fab34061211a45")
        self.assertEqual(Counter(c["algorithm"] for c in self.suite["cases"]),
                         {adapter.ecology.ALGORITHM: 428, adapter.garrison.ALGORITHM: 906})

    def test_every_case_rejects_expansion_only_buildings_and_preserves_output_shapes(self):
        for case in self.suite["cases"]:
            data = case["input"]
            adapter.validate(case["algorithm"], data)
            output = self.outputs[case["id"]]
            if case["algorithm"] == adapter.garrison.ALGORITHM:
                self.assertEqual(len(output["vehicle_state_flags"]), len(data["units"]))
                self.assertEqual(len(output["psych_rows"]), 5)
                for row in [*output["psych_rows"], output["final"]]:
                    self.assertEqual(set(row), set(adapter.ROWS))
                    self.assertTrue(all(type(v) is int and 0 <= v <= data["population"] for v in row.values()))
                self.assertNotIn("brood_pit", data["facilities"])
            else:
                self.assertEqual(set(output), {"terraform_weight", *adapter.MINERAL_FIELDS})
                self.assertTrue(all(type(value) is int for value in output.values()))
        sample = next(case["input"] for case in self.suite["cases"]
                      if case["algorithm"] == adapter.garrison.ALGORITHM)
        with self.assertRaisesRegex(ProtocolError, "Brood Pit"):
            adapter.validate(adapter.garrison.ALGORITHM, dict(sample, facilities=["brood_pit"]))

    def test_terrain_credit_clean_threshold_and_convoy_deficit(self):
        for slot in range(21):
            self.assertEqual(self.outputs[f"ecology-single-{slot:02}"]["terraform_weight"], 10)
        self.assertEqual(self.outputs["ecology-world-002"]["terraform_weight"], -1)
        self.assertEqual([self.outputs[f"ecology-facility-{i:03}"]["eco_damage"] for i in (3, 19, 35, 51)],
                         [206, 103, 103, 67])
        points = {case["input"]["minerals"]: self.outputs[case["id"]]["eco_damage"]
                  for case in self.suite["cases"] if case["id"].startswith("ecology-clean")
                  and case["input"]["clean_mineral_modifier"] == 8 and case["input"]["planet"] == 0}
        self.assertEqual(points, {22: 0, 23: 0, 24: 0, 25: 2, 26: 5, 32: 19})
        ledger = self.outputs["ecology-ledger-0"]
        self.assertEqual((ledger["mineral_intake"], ledger["mineral_consumption"], ledger["final_mineral_surplus"]),
                         (3, 48, -45))

    def test_ordered_stack_flags_pacifism_and_citizen_checkpoints(self):
        self.assertEqual(self.outputs["support.-6.4.4"]["upkeep_minerals"], 8)
        self.assertEqual(self.outputs["support.0.4.4"]["vehicle_state_flags"], [0, 0, 16, 16])
        for pos in range(6):
            expected = [16] * 6
            expected[pos] = 0
            self.assertEqual(self.outputs[f"clean.-4.{pos}"]["vehicle_state_flags"], expected)
        aircraft = self.outputs["police.-4.1.0"]
        self.assertEqual(aircraft["pacifism_units"], 3)
        self.assertEqual([r["drones"] for r in aircraft["psych_rows"]], [7, 7, 7, 8, 8])
        self.assertEqual([r["drones"] for r in self.outputs["facility.16.0"]["psych_rows"]], [12, 12, 12, 12, 0])
        self.assertEqual(self.outputs["psych.3.16.8"]["final"], dict(talents=3, drones=12, superdrones=0))

    def test_same_size_wrong_digest_fails_in_dependency_free_python(self):
        case = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "terran.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", "-m", "classic_smac_deep.ecology_garrison", "--exe", exe],
                                    input=canonical(probe_request({"version": 1, "cases": [case]})),
                                    text=True, capture_output=True, env=dict(os.environ, PYTHONPATH=str(ROOT)))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported Classic terran.exe fingerprint", result.stderr)
