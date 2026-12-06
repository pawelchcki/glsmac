"""Asset-free integrity, coverage and rejection checks for the tile yield reference."""

from copy import deepcopy
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from generate_world_yields import suite
import original
from protocol import ProtocolError, canonical, probe_request
from world_rules import world_yields_original as adapter

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/world-yields.json"
OBSERVATIONS = ROOT / "observations/smacx-gog-2.0-world-yields.json"
OBSERVATION_HASH = "caf1b167b3d3ec3db766553950642876ae7774db0c284334416e8cf181e99b8a"


class TileYields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.outputs = validate_observations(cls.record, cls.cases)

    def test_deterministic_inputs_and_matrices(self):
        self.assertEqual(self.cases, suite())
        self.assertEqual(self.cases, suite())
        cases = probe_request(self.cases)["cases"]
        self.assertEqual(len({canonical(c["input"]) for c in cases}), 1240)
        for case in cases:
            adapter.validate_case(case)
        data = [case["input"] for case in cases]
        self.assertEqual({d["altitude"] for d in data}, set(range(8)))
        self.assertEqual({d["landmark"] for d in data}, set(adapter.LANDMARKS))
        self.assertEqual({(d["altitude"], d["surface"], d["bonus"]) for d in data if d["altitude"] < 3},
                         {(a, s, b) for a in range(3) for s in adapter.SEA for b in adapter.BONUSES})
        self.assertEqual({(d["altitude"], d["rainfall"], d["rockiness"]) for d in data if d["surface"] == "bare" and d["altitude"] >= 3},
                         {(a, r, k) for a in range(3, 8) for r in range(3) for k in range(3)})

    def test_evidence_and_schema(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(hashlib.sha256(OBSERVATIONS.read_bytes()).hexdigest(), OBSERVATION_HASH)
        self.assertEqual(self.record["reference"]["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["engine_version"], "2.1.4")
        self.assertEqual(self.record["reference"]["adapter_sha256"],
                         hashlib.sha256(Path(adapter.__file__).read_bytes()).hexdigest())
        resources = {"nutrients", "minerals", "energy"}
        for output in self.outputs.values():
            self.assertEqual(set(output), {"bonus_type", "fungus_potential", "yields", "reduction", "base_energy_cache"})
            self.assertIs(type(output["bonus_type"]), int)
            self.assertIn(output["bonus_type"], range(4))
            self.assertIs(type(output["base_energy_cache"]), int)
            for key in ("yields", "reduction", "fungus_potential"):
                self.assertEqual(set(output[key]), resources)
                self.assertTrue(all(type(v) is int and v >= 0 for v in output[key].values()))

    def test_boundary_witnesses(self):
        out = self.outputs
        for mask, minerals, energy in ((0, 2, 2), (2, 6, 2), (4, 2, 6), (6, 6, 6)):
            self.assertEqual(out[f"cap-mask{mask}-borehole"]["yields"],
                             {"nutrients": 0, "minerals": minerals, "energy": energy})
        self.assertEqual(out["cap-mask0-farm-soil"]["reduction"]["nutrients"], 2)
        self.assertEqual(out["cap-mask1-farm-soil"]["reduction"]["nutrients"], 0)
        self.assertEqual(out["sea-a1-platform-mineral-early"]["bonus_type"], 0)
        self.assertEqual(out["sea-a2-platform-mineral-early"]["bonus_type"], 2)
        self.assertEqual(out["landmark-fossil-code5"]["yields"]["minerals"], 1)
        self.assertEqual(out["landmark-fossil-code6"]["yields"]["minerals"], 0)
        self.assertEqual(out["fungus-a2-p0-project0-stack"]["fungus_potential"],
                         {"nutrients": 2, "minerals": 3, "energy": 3})
        self.assertEqual(out["fungus-a2-p0-project1-stack"]["yields"]["energy"], 4)
        self.assertEqual(out["solar-a7-adjacent0-caps1"]["yields"]["energy"], 5)
        self.assertEqual(out["solar-a7-adjacent3-caps1"]["yields"]["energy"], 8)
        self.assertEqual(out["base-a3-hq-tanks-econ0"]["base_energy_cache"], 4)

    def test_rejects_bad_inputs(self):
        example = self.cases["cases"][0]
        for change in ({"altitude": 8}, {"rainfall": True}, {"extra": 0}, {"planet": -5},
                       {"bonus": []}, {"manifold_project": 1}, {"surface": "kelp"},
                       {"techs": [6, 6]}, {"techs": [7]}, {"techs": [60, 49]},
                       {"altitude": 1, "river": True}, {"mirror_neighbors": 1}):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                adapter.validate_case(example | {"input": example["input"] | change})
        with self.assertRaises(ProtocolError):
            adapter.validate_case(example | {"algorithm": "unknown"})
        corrupted = deepcopy(self.record)
        corrupted["observations"][0]["case_sha256"] = "0" * 64
        with self.assertRaises(ProtocolError):
            validate_observations(corrupted, self.cases)

    def test_cli_rejects_bad_executable_without_emulator(self):
        case = self.cases["cases"][0]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.exe"
            with path.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", adapter.__file__, "--exe", str(path)],
                input=canonical({"version": 1, "cases": [case]}), text=True, capture_output=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
