"""Asset-free integrity, coverage and rejection checks for the base energy record."""
from itertools import product
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import economy_energy_original as energy
from generate_economy_energy import BASE, MULTIPLIERS, generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/economy-energy.json"
RECORD = ROOT / "observations/smacx-gog-2.0-economy-energy.json"
ADAPTER = ROOT / "economy/economy_energy_original.py"


def run_adapter(exe, data, algorithm=energy.ALGORITHM):
    request = {"version": 1, "cases": [{"id": "test", "algorithm": algorithm, "input": data}]}
    return subprocess.run([sys.executable, "-S", str(ADAPTER), "--exe", str(exe)],
                          input=json.dumps(request), text=True, capture_output=True, timeout=10)


class EnergyTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.rows = validate_observations(cls.record, cls.suite)

    def test_record_and_generator_integrity(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(generate(), generate())
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(), "276ba63180b7ff814dadd17fa6fca3328b9c3bd4940514734f1efcd685d2181e")
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], energy.ALGORITHM)
        self.assertEqual(reference["engine_version"], "2.1.4")
        for path in (ADAPTER, ROOT / "economy/blocks.py"):
            self.assertEqual(reference["source_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_coverage(self):
        families = {}
        for case in self.suite["cases"]:
            families.setdefault(case["id"].partition("-")[0], []).append(case["input"])
        self.assertEqual({key: len(rows) for key, rows in families.items()},
                         dict(split=726, facilities=256, extra=30, hq=420, imbalance=165, convoy=28))
        self.assertEqual({(d["psych_tenths"], d["labs_tenths"]) for d in families["split"]},
                         {(p, l) for p in range(11) for l in range(11 - p)})
        self.assertEqual({(frozenset(d["facilities"]), d["intake"]) for d in families["facilities"]},
                         {(frozenset(name for name, flag in zip(MULTIPLIERS, flags) if flag), intake)
                          for flags in product((False, True), repeat=7) for intake in (11, 37)})

    def test_readback_invariants(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                data = case["input"]
                energy.validate_input(data)
                out = self.rows[case["id"]]
                self.assertEqual(set(out), {"intake", "consumption", "inefficiency", "surplus",
                                            "allocation", "with_facilities", "final"})
                for key in ("intake", "consumption", "inefficiency", "surplus"):
                    self.assertIs(type(out[key]), int)
                self.assertEqual(out["intake"], data["intake"] + data["convoy_in"])
                self.assertEqual(out["consumption"], data["convoy_out"])
                self.assertGreaterEqual(out["inefficiency"], 0)
                self.assertEqual(out["surplus"], out["intake"] - out["consumption"] - out["inefficiency"])
                for key in ("allocation", "with_facilities", "final"):
                    self.assertEqual(set(out[key]), {"economy", "psych", "labs"})
                    self.assertTrue(all(type(v) is int and v >= 0 for v in out[key].values()))
                if 0 <= out["surplus"] <= 9999:
                    self.assertEqual(sum(out["allocation"].values()), out["surplus"])
                if data["base_xy"] == data["hq_xy"]:
                    self.assertEqual(out["inefficiency"], 0)
                if not data["facilities"]:
                    self.assertEqual(out["allocation"], out["with_facilities"])

    def test_original_checkpoints(self):
        self.assertEqual(self.rows["split-5-5-5"]["allocation"], dict(economy=0, psych=2, labs=3))
        self.assertEqual(self.rows["split-0-0-10000"]["allocation"]["economy"], 9999)
        self.assertEqual(self.rows["facilities-127-11"]["with_facilities"], dict(economy=14, psych=5, labs=15))
        self.assertEqual(self.rows["imbalance--4-8"]["final"], dict(economy=4, psych=0, labs=49))
        self.assertEqual(self.rows["hq-64-0-0-0-seam"]["inefficiency"], 3)
        self.assertEqual(self.rows["hq-64-1-0-0-seam"]["inefficiency"], 37)
        self.assertEqual(self.rows["hq-64-0-0-1-absent"]["inefficiency"], 12)
        self.assertEqual(self.rows["hq-64-0-0-0-absent"]["inefficiency"], 18)

    def test_input_rejection(self):
        bad = ({"intake": True}, {"extra": 0}, {"width": 33}, {"hq_xy": [2, 1]}, {"flat": 1},
               {"base_xy": [64, 0]}, {"base_xy": None}, {"efficiency": 9}, {"faction_id": 0},
               {"labs_tenths": 9}, {"convoy_out": -1}, {"facilities": ["tree_farm"] * 2},
               {"facilities": ["HQ"]}, {"facilities": [None]}, {"facilities": [[]]})
        for update in bad:
            with self.subTest(update=update), self.assertRaises(ProtocolError):
                energy.validate_input(dict(BASE, **update))
        result = run_adapter("missing", dict(BASE, intake=-1))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("intake", result.stderr)
        result = run_adapter("missing", BASE, "unknown")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown energy contract", result.stderr)

    def test_executable_rejection_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.exe"
            path.touch()
            for size, message in ((0, "unsupported executable"), (EXECUTABLE_SIZE, "SHA-256")):
                with path.open("wb") as stream:
                    stream.truncate(size)
                result = run_adapter(path, BASE)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
