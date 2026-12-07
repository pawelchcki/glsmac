"""Asset-free integrity, fixture and boundary tests for the planetary climate reference."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import blocks, reference_runner
from generate_planet_events_climate import generate
import original
from planet_events import climate_original as climate
from protocol import ProtocolError, canonical, fingerprint


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/planet-events-climate.json"
RECORD = ROOT / "observations/smacx-gog-2.0-planet-events-climate.json"


class ClimateReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_generation_and_distinct_matrices(self):
        self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        rows = [c["input"] for c in self.suite["cases"]]
        for row in rows:
            climate.validate_input(row)
        self.assertEqual(len(set(map(canonical, rows))), len(rows))
        self.assertEqual(Counter(row["operation"] for row in rows),
                         dict(bloom_gate=560, council=126, pearls=536, schedule=280, spawn=306, shoreline=328, warming=1008))

    def test_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["suite_sha256"], "93c56ac238ff04cf065a1e79359d50c246f27c21b3d584174fabb81f331a0cf1")
        self.assertEqual(fingerprint(self.record["observations"]), "b81a788b578c79aa2a3096f3bce0d38bad016b9290d95cdbc4bb76f92edb8cd9")
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], climate.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        expected = {}
        for module in (blocks, climate, reference_runner, original):
            path = Path(module.__file__)
            expected[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(ref["source_sha256"], expected)

    def test_ecology_search_boundaries(self):
        normal = self.outputs["bloom_gate-e99-p3-r49-g0"]
        perihelion = self.outputs["bloom_gate-e99-p3-r49-g1048576"]
        self.assertEqual(normal, dict(accumulator=419, roll=49, threshold=99, search_requested=True))
        self.assertEqual(perihelion, dict(accumulator=419, roll=49, threshold=49, search_requested=False))
        for slot in range(1, 8):
            self.assertTrue(self.outputs[f"bloom_gate-f{slot}-g9-s0"]["search_requested"])
            self.assertFalse(self.outputs[f"bloom_gate-f{slot}-g1-s0"]["search_requested"])
            self.assertFalse(self.outputs[f"bloom_gate-f{slot}-g9-s2097152"]["search_requested"])

    def test_warming_counter_and_schedule_witnesses(self):
        self.assertEqual(self.outputs["warming-s0-l4-m5-r1-1"],
                         dict(council_level=1, pending=-3, progress=12, schedule_issued=False,
                              step=3, threshold=20, warming_level=5))
        self.assertEqual(self.outputs["warming-s0-l5-m5-r1-1"],
                         dict(council_level=3, pending=0, progress=0, schedule_issued=True,
                              step=0, threshold=20, warming_level=0))
        for slot in range(1, 8):
            bypass = self.outputs[f"warming-f{slot}-d3-h0-c23"]
            self.assertEqual((bypass["warming_level"], bypass["schedule_issued"]), (12, False))
            self.assertEqual(self.outputs[f"warming-f{slot}-d3-h1-c23"], self.outputs[f"warming-f{slot}-d4-h0-c23"])
            self.assertTrue(self.outputs[f"warming-f{slot}-d4-h0-c23"]["schedule_issued"])

    def test_ice_caps_shade_and_turn_schedule(self):
        melt = self.outputs["council-a7-m5-p-5"]
        self.assertEqual(melt, dict(branch="melt", action_count=8, last_action_turn=61,
                                    council_level=-2, pending=0, progress=0, step=0, threshold=20))
        shade = self.outputs["council-a5-m5-p5"]
        self.assertEqual(shade, dict(branch="shade", action_count=6, last_action_turn=61,
                                     council_level=2, pending=0, progress=0, step=0, threshold=20))
        self.assertEqual(self.outputs["council-a6-m5-p5"], shade | {"action_count": 7})
        self.assertEqual(self.outputs["schedule-p1-s5-t20-d-1"], dict(pending=1, progress=19,
                         refresh_requested=False, sea_level=-1, step=5, threshold=20))
        self.assertEqual(self.outputs["schedule-p1-s5-t20-d0"], dict(pending=0, progress=0,
                         refresh_requested=True, sea_level=0, step=5, threshold=20))
        self.assertEqual(self.outputs["schedule-p-1-s5-t20-d1"]["sea_level"], -4)
        self.assertFalse(self.outputs["schedule-p0-s5-t20-d1"]["refresh_requested"])

    def test_shoreline_changes_and_seven_visibility_rows(self):
        flooded = self.outputs["shoreline-itemfffffffc-band3-s1"]
        emerged = self.outputs["shoreline-itemfffffffc-band2-s-1"]
        unchanged = self.outputs["shoreline-itemfffffffc-band3-s-1"]
        self.assertEqual((flooded["band"], emerged["band"], unchanged["band"]), (2, 3, 3))
        self.assertEqual(flooded, dict(band=2, climate_low_bits=6, contour=45, draw_state=4,
                                       items=2115205024, rocky_flags=128, visible_items=[2115205024] * 7))
        self.assertEqual(emerged, flooded | {"band": 3})
        self.assertEqual(unchanged, emerged | {"items": 0xFFFFFFFC, "visible_items": [4, 8, 16, 32, 64, 128, 256]})
        shoreline = [(self.outputs[c["id"]], c["input"]) for c in self.suite["cases"] if c["input"]["operation"] == "shoreline"]
        self.assertEqual({o["band"] for o, _ in shoreline}, set(range(7)))
        for output, fixture in shoreline:
            self.assertEqual(output["contour"], fixture["contour"])
            self.assertEqual(output["climate_low_bits"], fixture["climate_low_bits"])

    def test_native_spawn_requests_and_pool_boundary(self):
        for case, prototype, draw in (("r62-b0-f0-o0", 10, False), ("r65-b1-f0-o0", 9, False),
                                      ("r1-b1-f0-o0", 15, True)):
            self.assertEqual(self.outputs["spawn-" + case], dict(pool_result="reserved", random_draw_used=draw,
                             requested=dict(owner=0, prototype=prototype, x=3, y=3), vehicle_count=2048))
        bypass = dict(pool_result=None, random_draw_used=False, requested=None, vehicle_count=2047)
        self.assertEqual(self.outputs["spawn-r65-b1-f1-o2"], bypass)
        self.assertEqual(self.outputs["spawn-n4-c12-p5"], bypass)
        capped = self.outputs["spawn-d0-e1-n2048-r2"]
        self.assertEqual(capped, dict(pool_result="full", random_draw_used=True,
                         requested=dict(owner=0, prototype=15, x=7, y=7), vehicle_count=2048))
        self.assertEqual(self.outputs["spawn-d0-e1-n2047-r2"], capped | {"pool_result": "reserved"})
        self.assertEqual(self.outputs["spawn-d0-e0-n2047-r2"]["requested"]["prototype"], 8)
        self.assertEqual(self.outputs["spawn-d1-e1-n2047-r2"]["requested"]["prototype"], 8)

    def test_husk_credit_tally_and_controls(self):
        self.assertEqual(self.outputs["pearls-unit10-t89-flag2-s1"], dict(credits=77, lifecycle=5, tally=60))
        self.assertEqual(self.outputs["pearls-unit8-t330-flag3-s1"], dict(credits=87, lifecycle=6, tally=70))
        for planet in (-4, 0, 4):
            self.assertEqual(self.outputs[f"pearls-f1-v0-k1-p{planet}-sum30-apply1"], dict(credits=67, lifecycle=1, tally=50))
            self.assertEqual(self.outputs[f"pearls-f1-v2-k1-p{planet}-sum30-apply1"], dict(credits=47, lifecycle=None, tally=30))
            self.assertEqual(self.outputs[f"pearls-f1-v0-k0-p{planet}-sum0-apply1"], dict(credits=17, lifecycle=None, tally=0))
            self.assertEqual(self.outputs[f"pearls-f1-v0-k1-p{planet}-sum30-apply0"], dict(credits=17, lifecycle=1, tally=50))

    def test_malformed_inputs(self):
        examples = {c["input"]["operation"]: c["input"] for c in self.suite["cases"]}
        for op, patch in (("schedule", {"progress": True}), ("schedule", {"threshold": 0}),
                          ("council", {"action": 8}), ("warming", {"denominator": 0}),
                          ("bloom_gate", {"game_state": 4}), ("bloom_gate", {"scenario_rules": 1}),
                          ("bloom_gate", {"random_draw": 32768}), ("spawn", {"region": 64}),
                          ("spawn", {"vehicle_count": 2049}), ("spawn", {"x": 1, "y": 2}), ("shoreline", {"items": 2}),
                          ("shoreline", {"items": 1}), ("pearls", {"prototype": 11}),
                          ("pearls", {"recipient": 0}), ("pearls", {"operation": []})):
            with self.subTest(op=op, patch=patch), self.assertRaises(ProtocolError):
                climate.validate_input(examples[op] | patch)
        for row in examples.values():
            with self.assertRaises(ProtocolError):
                climate.validate_input(row | {"unknown": 2})
            with self.assertRaises(ProtocolError):
                climate.validate_input({"operation": row["operation"]})

    def test_digest_check_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('unexpected optional import')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", climate.__name__, "--exe", str(exe)], cwd=tmp,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256:", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
