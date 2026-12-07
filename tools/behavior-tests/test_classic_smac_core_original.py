"""Asset-free regressions for the Classic core rules and executable fingerprint gate."""

from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac import core
from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from compare import read_json, validate_observations
from generate_classic_smac_core import CASES, generate
from protocol import ProtocolError, fingerprint


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES / "classic-smac-core.json")
        cls.record = read_json(CASES.parent / "observations/smac-gog-classic-core.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_recording(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["engine_version"], "2.1.4")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "007dc8c8d328cd8161cd90359fdbe7643e84f78be5a7e428eecda94e6ebd7310")
        counts = Counter(case["algorithm"] for case in self.suite["cases"])
        self.assertEqual(counts, {
            core.original.VECTOR_DISTANCE: 160, core.original.RAW_VECTOR_DISTANCE: 136,
            core.original.HAS_TECH: 216, core.original.TECH_PREREQUISITE: 128,
            core.original.TECH_CATEGORY: 96, core.research.ALGORITHM: 340,
            core.factors.NUTRIENT: 764, core.factors.MINERAL: 4655,
            core.factors.CUSTOM_NUTRIENT: 12, core.factors.CUSTOM_MINERAL: 12,
            core.original.PROTOTYPE_BASE_COST: 1099,
        })
        declared = {entry["algorithm"]: (entry["function"], int(entry["address"], 16),
                                          int(entry["end"], 16)) for entry in self.record["reference"]["functions"]}
        self.assertEqual(declared, {a: row for a, (row,) in core.FUNCTIONS.items()})

    def test_recorded_witnesses(self):
        for case_id, expected in {
            "vector-small-0-000": {"distance": 0}, "raw-small-00-00": {"distance": 5},
            "has-f0-p0-o1": {"has_tech": False}, "has-f1-p0-o1": {"has_tech": True},
            "category-grid-003": {"category": 2}, "prerequisite-g0-q01": {"is_prerequisite": False},
            "prototype-0002": {"rows": 5}, "research-cost-difficulty-1": {"science_required": 10},
            "v2-f1-m0-g-8-r1": {"factor": 0}, "v2-f1-m0-g-8-r2": {"factor": 1},
        }.items():
            with self.subTest(case=case_id):
                self.assertEqual(self.outputs[case_id], expected)

    def test_fixture_rejection(self):
        prototype = next(row["input"] for row in self.suite["cases"]
                         if row["algorithm"] == core.original.PROTOTYPE_BASE_COST)
        for key, value in (("weapon_id", 21), ("armor_id", 10), ("reactor", 0), ("missile", 1)):
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                core.validate(core.original.PROTOTYPE_BASE_COST, dict(prototype, **{key: value}))
        with self.assertRaises(ProtocolError):
            core.validate(core.original.RAW_VECTOR_DISTANCE, {"dx": True, "dy": 0})
        with self.assertRaises(ProtocolError):
            core.validate("unknown", {})

    def test_same_size_impostor_rejected_before_optional_imports(self):
        # A fresh interpreter without site packages exercises the real adapter import graph.
        script = """
import importlib, sys
from pathlib import Path
def guard(event, args):
    if event == 'import' and args[0].split('.')[0] in ('unicorn', 'pefile'):
        raise AssertionError('optional dependency imported before fingerprint verification')
sys.addaudithook(guard)
for topic in ('core', 'combat', 'economy', 'tiles'):
    importlib.import_module('classic_smac.' + topic)
from classic_smac.runtime import ClassicOracle, ProbeError
try:
    ClassicOracle(Path(sys.argv[1]))
except ProbeError as error:
    assert 'fingerprint' in str(error)
else:
    raise AssertionError('accepted same-size impostor')
"""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "terran.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            completed = subprocess.run([sys.executable, "-S", "-c", script, str(path)],
                                       env={**os.environ, "PYTHONPATH": str(CASES.parent)},
                                       capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
