"""Asset-free integrity, boundary and rejection checks for garrison observations."""
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import economy_garrison_original as garrison
from generate_economy_garrison import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent
RECORD = ROOT / "observations/smacx-gog-2.0-economy-garrison.json"
ADAPTER = ROOT / "economy/economy_garrison_original.py"


def run_adapter(exe, data, algorithm=garrison.ALGORITHM):
    request = {"version": 1, "cases": [{"id": "test", "algorithm": algorithm, "input": data}]}
    return subprocess.run([sys.executable, "-S", str(ADAPTER), "--exe", str(exe)],
                          input=json.dumps(request), text=True, capture_output=True, timeout=10)


class GarrisonTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/economy-garrison.json")
        cls.record = read_json(RECORD)
        cls.rows = validate_observations(cls.record, cls.suite)
        cls.sample = cls.suite["cases"][0]["input"]

    def test_record_and_generator_integrity(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.suite, generate())
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(), "e358930ff77ee86af7de5c821ed8a3dfe7ff00706da0adfbd75cf10de1a2afb5")
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], garrison.ALGORITHM)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        paths = (ADAPTER, ROOT / "original.py", ROOT / "economy/blocks.py", ROOT / "economy/reference_runner.py")
        self.assertEqual(ref["source_sha256"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})

    def test_coverage(self):
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["id"].partition(".")[0] for c in cases),
                         dict(support=390, clean=60, police=156, psych=215, talent=36, empire=63, facility=128))
        self.assertEqual(len({json.dumps(c["input"], sort_keys=True) for c in cases}), len(cases))
        for field in ("support", "police", "talent", "difficulty"):
            low, high = garrison.LIMITS[field]
            self.assertEqual({c["input"][field] for c in cases}, set(range(low, high + 1)))
        subsets = {frozenset(group) for n in range(7) for group in combinations(garrison.FACILITIES, n)}
        self.assertEqual({(frozenset(c["input"]["facilities"]), c["input"]["psych"])
                          for c in cases if c["id"].startswith("facility.")},
                         {(group, psych) for group in subsets for psych in (0, 8)})

    def test_readback_invariants(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(case["algorithm"], garrison.ALGORITHM)
                data = case["input"]
                garrison.validate_input(data)
                out = self.rows[case["id"]]
                self.assertEqual(set(out), {*garrison.COUNTERS, "vehicle_state_flags", "psych_rows", "final"})
                for key in garrison.COUNTERS:
                    self.assertIs(type(out[key]), int)
                    self.assertGreaterEqual(out[key], 0)
                units = len(data["units"])
                self.assertLessEqual(out["charged_units"], out["support_eligible_units"])
                self.assertLessEqual(out["support_eligible_units"], units)
                self.assertLessEqual(out["pacifism_units"], units)
                self.assertEqual(len(out["vehicle_state_flags"]), units)
                self.assertTrue(all(type(flag) is int for flag in out["vehicle_state_flags"]))
                self.assertEqual(len(out["psych_rows"]), 5)
                for row in out["psych_rows"]:
                    self.assertEqual(set(row), {"talents", "drones", "superdrones"})
                    self.assertTrue(all(type(v) is int and 0 <= v <= data["population"] for v in row.values()))
                    self.assertLessEqual(row["superdrones"], row["drones"])
                self.assertEqual(out["psych_rows"][-1], out["final"])

    def test_support_thresholds_clean_reactor_and_vehicle_order(self):
        for rating, charged, minerals in ((-4, 4, 8), (0, 2, 2), (4, 0, 0)):
            out = self.rows[f"support.{rating}.4.4"]
            self.assertEqual((out["support_eligible_units"], out["charged_units"], out["upkeep_minerals"]),
                             (4, charged, minerals))
        self.assertEqual(self.rows["support.0.4.4"]["vehicle_state_flags"], [0, 0, 16, 16])
        clean = self.rows["clean.-4.2"]
        self.assertEqual(clean["support_eligible_units"], 5)
        self.assertEqual(clean["vehicle_state_flags"], [16, 16, 0, 16, 16, 16])

    def test_mood_and_pacifism_checkpoints(self):
        def drones(identity):
            return [r["drones"] for r in self.rows[identity]["psych_rows"]]

        self.assertEqual(drones("psych.5.16.8"), [15, 13, 13, 13, 13])
        self.assertEqual(self.rows["psych.5.16.8"]["final"]["talents"], 2)
        self.assertEqual(drones("facility.1.0"), [12, 12, 10, 11, 11])
        self.assertEqual(drones("facility.16.0"), [12, 12, 12, 12, 0])
        self.assertEqual(drones("police.0.2.0"), [7, 7, 7, 5, 5])
        self.assertEqual(drones("police.-5.1.0"), [7, 7, 7, 8, 8])
        self.assertEqual(self.rows["police.-5.1.0"]["pacifism_units"], 3)
        self.assertEqual(self.rows["empire.96.5.0"]["psych_rows"][0], dict(talents=0, drones=12, superdrones=12))

    def test_rejects_bad_inputs_before_loading_executable(self):
        invalid = ({"police": True}, {"population": 0}, {"faction_base_count": 97}, {"difficulty": 6},
                   {"talent": -5}, {"psych": 81}, {"other": 0}, {"units": ["infantry"] * 17},
                   {"units": [None]}, {"units": "infantry"}, {"facilities": ["brood_pit"] * 2},
                   {"facilities": [None]}, {"facilities": ["energy_bank"]})
        for update in invalid:
            with self.subTest(update=update), self.assertRaises(ProtocolError):
                garrison.validate_input(dict(self.sample, **update))
        result = run_adapter("missing", dict(self.sample, units=["former"]))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("garrison unit", result.stderr)
        result = run_adapter("missing", self.sample, "unknown")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported algorithm", result.stderr)

    def test_executable_rejection_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.exe"
            for size, message in ((0, "unsupported executable"), (EXECUTABLE_SIZE, "SHA-256")):
                with path.open("wb") as stream:
                    stream.truncate(size)
                result = run_adapter(path, self.sample)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
