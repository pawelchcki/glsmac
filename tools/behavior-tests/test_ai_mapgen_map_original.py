"""Asset-free provenance, validation, and tile-helper observation checks."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ai_mapgen import map_original as adapter
from compare import validate_observations
from generate_ai_mapgen_map import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/ai-mapgen-map.json"
RECORD = ROOT / "observations/smacx-gog-2.0-ai-mapgen-map.json"


class MapOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = json.loads(CASES.read_bytes())
        cls.record = json.loads(RECORD.read_bytes())
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_deterministic_generation_distinct_cases(self):
        suite = generate()
        self.assertEqual(suite, generate())
        self.assertEqual(CASES.read_bytes(), (json.dumps(suite, separators=(",", ":"), sort_keys=True) + "\n").encode())
        counts = Counter(case["algorithm"] for case in suite["cases"])
        self.assertEqual(counts, {adapter.ELEVATION: 2258, adapter.EDIT: 512, adapter.BONUS: 1664})
        inputs = [(case["algorithm"], fingerprint(adapter.validate_case(case))) for case in suite["cases"]]
        self.assertEqual(len(set(inputs)), len(suite["cases"]))

    def test_repeat_two_and_fingerprints(self):
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "0e6c6a327cbce0fd8b8a5e61a44bd465f35947b008cfa2937e8438b8fe554514")
        self.assertEqual(self.record["suite_sha256"],
                         "0ed69a40b4eee3a02a6b71c8a5d86030c6ede51cfe29c0022b8b0b6d950658d4")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "6589ff3f0b12aa026e00baa91f3b906970466b4de4a3547d7c20e3db13fc6458")
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, path in (("adapter_sha256", Path(adapter.__file__)), ("oracle_sha256", ROOT / "original.py")):
            self.assertEqual(ref[key], hashlib.sha256(path.read_bytes()).hexdigest())
        functions = {row["name"]: (int(row["entry"], 16), int(row["end"], 16)) for row in ref["functions"]}
        self.assertEqual(functions, adapter.ENTRIES)

    def test_wrong_digest_precedes_optional_dependencies(self):
        guard = """
import runpy, sys
class Forbidden:
    def find_spec(self, name, *args):
        if name.split('.')[0] in ('unicorn', 'pefile'):
            raise AssertionError('optional dependency imported before fingerprint check')
sys.meta_path.insert(0, Forbidden())
runpy.run_module('ai_mapgen.map_original', run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            request = {"version": 1, "cases": self.suite["cases"][:1]}
            process = subprocess.run([sys.executable, "-S", "-c", guard, "--exe", str(path)], cwd=ROOT,
                                     text=True, input=json.dumps(request), capture_output=True)
        self.assertEqual(process.returncode, 1)
        self.assertIn("unsupported executable SHA-256", process.stderr)
        self.assertEqual(process.stdout, "")

    def test_validation(self):
        invalid = {
            adapter.ELEVATION: (("x", True), ("x", 64), ("y", -1), ("y", 32), ("x", 2),
                                ("sea_level", -65), ("climate", 256), ("contour", -1)),
            adapter.BONUS: (("no_scattering", 0), ("map_seed", -1), ("map_seed", 65536),
                            ("altitude", 8), ("items", -1), ("items", 2**32)),
            adapter.EDIT: (("rain_to", 4), ("rock_to", -1), ("region_to", False),
                           ("rocky_flags", 256), ("region", -1), ("landmarks", 2**32),
                           ("draw_state", -1)),
        }
        for algorithm, errors in invalid.items():
            case = next(row for row in self.suite["cases"] if row["algorithm"] == algorithm)
            for key, value in (*errors, ("extra", 1)):
                with self.subTest(algorithm=algorithm, key=key, value=value), self.assertRaises(ProtocolError):
                    adapter.validate_case(dict(case, input=case["input"] | {key: value}))
            without_x = case["input"].copy()
            del without_x["x"]
            with self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, input=without_x))
            with self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, algorithm="unknown.v1"))

    def test_elevation_witnesses_and_limits(self):
        witnesses = {
            "contour-0-0": (0, 0, 1, -2990), "contour-2-60": (2, 60, 1, 16),
            "contour-3-60": (3, 60, 0, 10), "contour-3-61": (3, 61, 0, 66),
            "contour-7-255": (7, 255, 0, 3500), "sea-62-0-1-61": (3, 61, 0, 7),
            "sea-1-31--1-61": (3, 61, 0, 139),
        }
        for case_id, expected in witnesses.items():
            self.assertEqual(tuple(self.outputs[case_id][k] for k in ("altitude", "contour", "ocean", "elevation_m")),
                             expected, case_id)
        rows = [self.outputs[c["id"]] for c in self.suite["cases"] if c["algorithm"] == adapter.ELEVATION]
        self.assertEqual({row["altitude"] for row in rows}, set(range(8)))
        self.assertEqual({row["contour"] for row in rows}, set(range(256)))
        self.assertEqual((min(r["elevation_m"] for r in rows), max(r["elevation_m"] for r in rows)),
                         (-3000, 3500))

    def test_ordered_edits_and_preservation(self):
        for case in self.suite["cases"]:
            if case["algorithm"] != adapter.EDIT:
                continue
            data, output = case["input"], self.outputs[case["id"]]
            climate, rocky, region = (output[k] for k in ("climate_set", "rocky_set", "region_set"))
            self.assertEqual(climate["region"], data["region"])
            self.assertEqual(climate["rocky_flags"], data["rocky_flags"])
            self.assertEqual(climate["climate"] & 0xE7, data["climate"] & 0xE7)
            self.assertEqual(climate["landmarks"] & ~0x400000, data["landmarks"] & ~0x400000)
            self.assertEqual(climate["draw_state"] & ~1, data["draw_state"] & ~1)
            self.assertEqual(rocky, climate | {"rocky_flags": rocky["rocky_flags"]})
            self.assertEqual(rocky["rocky_flags"] & 63, data["rocky_flags"] & 63)
            self.assertEqual(region, rocky | {"region": data["region_to"]})
            self.assertEqual(output["region_at"], region["region"])
        out = self.outputs["edit-4-1-1-3"]
        self.assertEqual(out["climate_set"], {
            "climate": 141, "rocky_flags": 105, "region": 64, "draw_state": 1, "landmarks": 2151677952,
        })
        self.assertEqual(out["rocky_set"]["rocky_flags"], 233)
        self.assertEqual(out["region_at"], 255)

    def test_seeded_classification_and_marker_precedence(self):
        witnesses = {
            "grid-0-0-16-2-0": (1, 0), "grid-0-0-16-3-0": (0, 2),
            "grid-0-4-7-2-0": (2, 0), "grid-0-6-31-1-0": (0, 1),
            "grid-4-6-31-3-1": (3, 0), "markers-nutrient-0-1-31-0-0": (0, 0),
            "markers-nutrient-2-1-31-0-0": (1, 0), "markers-mixed-3-1-31-0-0": (3, 0),
            "markers-pod-3-1-31-0-0": (0, 1), "markers-pod-3-1-31-0-1": (0, 0),
            "markers-special-a-3-1-31-0-0": (0, 0), "markers-special-a-3-1-31-0-1": (0, 2),
            "markers-monolith-pod-3-1-31-0-0": (0, 0), "markers-pod-bonus-2-1-31-0-0": (3, 1),
        }
        for case_id, (bonus, pod) in witnesses.items():
            self.assertEqual(self.outputs[case_id], dict(bonus_type=bonus, pod_code=pod), case_id)


if __name__ == "__main__":
    unittest.main()
