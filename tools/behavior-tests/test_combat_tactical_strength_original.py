import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat_tactical import strength_original as adapter
from compare import read_json, validate_observations
from generate_combat_tactical_strength import suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint, probe_request

HERE = Path(__file__).resolve().parent


class TacticalStrengthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/combat-tactical-strength.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-strength.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_recording(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), 1268)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(ref["functions"][0]["entry"], "0x00501DA0")
        self.assertEqual(ref["adapter_sha256"], hashlib.sha256(Path(adapter.__file__).read_bytes()).hexdigest())
        self.assertEqual(fingerprint(self.record["observations"]),
                         "1dea2cfc08ff9053a00a69041e8e26d466eb82dd1b134a122ecc350716bfcd49")

    def test_native_strength_and_modifier_slots(self):
        seen = set()
        for case in self.suite["cases"]:
            adapter.validate_case(case)
            out = self.outputs[case["id"]]
            self.assertEqual(len(out["strengths"]), 2)
            self.assertTrue(all(type(s) is int and s > 0 for s in out["strengths"]))
            self.assertTrue(all(type(s) is int and s in range(7) for s in out["morale"]))
            for side in ("attacker", "defender"):
                row = out["modifiers"][side]
                self.assertLessEqual(len(row), 4)
                for entry in row:
                    self.assertIs(type(entry["percent"]), int)
                    seen.add(entry["label"])
        self.assertTrue({"jammer", "mobile_in_open", "tracking", "empath", "trance", "planet",
                         "resonance_attack", "resonance_defense", "in_port", "sensor", "bunker",
                         "terrain (fungus)", "fungus", "perimeter", "tachyon", "naval_yard",
                         "aerospace_complex", "uphill", "downhill", "air_to_air", "ground_strike"} <= seen)
        row = self.outputs["order-1134"]
        self.assertEqual(row["strengths"], [2808, 560])
        self.assertEqual(row["modifiers"]["attacker"], [
            {"label": "dream_twister", "percent": 50}, {"label": "resonance_attack", "percent": 25},
            {"label": "empath", "percent": 50}, {"label": "planet", "percent": 30}])

    def test_one_factor_contrasts(self):
        cases = self.suite["cases"]
        lookup = {canonical(c["input"]): self.outputs[c["id"]] for c in cases}
        planet_cases = []
        pop_cases = []
        for c in cases:
            v = c["input"]
            out = self.outputs[c["id"]]
            if c["id"].startswith("planet-"):
                neutral = dict(v, defender=dict(v["defender"], planet=0))
                self.assertEqual(out, lookup[canonical(neutral)])
                planet_cases.append(out["strengths"][0])
            if c["id"].startswith("base-") and v["base_population"] == 16:
                self.assertEqual(out, lookup[canonical(dict(v, base_population=1))])
                pop_cases.append(c["id"])
        self.assertGreater(len(set(planet_cases)), 4)
        self.assertEqual(len(pop_cases), 108)

    def test_base_facility_and_wild_lifecycle_witnesses(self):
        facilities = {}
        wild = {}
        for case in self.suite["cases"]:
            v = case["input"]
            out = self.outputs[case["id"]]
            if (case["id"].startswith("base-") and v["attacker"]["chassis"] == "infantry"
                    and v["base_population"] == 1):
                facilities[tuple(v["facilities"]), tuple(v["attacker"]["abilities"])] = out
            if (case["id"].startswith("wild-") and v["wild"] == "attacker"
                    and v["difficulty"] == 3 and v["terrain"] == "clear"):
                wild[v["turn"]] = (out["morale"][0], out["strengths"][0])
        self.assertEqual(facilities[("hq",), ()], facilities[(), ()])
        self.assertEqual(facilities[("creche",), ()]["morale"], [2, 3])
        self.assertEqual(facilities[("creche",), ()]["strengths"], [1280, 720])
        self.assertEqual(facilities[("perimeter",), ()]["strengths"], [1280, 896])
        self.assertEqual(facilities[("perimeter",), ("blink",)]["strengths"], [1280, 448])
        self.assertEqual([wild[t] for t in (44, 45, 89, 90, 169, 170, 249, 250, 329, 330)], [
            (0, 576), (1, 672), (1, 672), (2, 768), (2, 768), (3, 864), (3, 864), (4, 960),
            (4, 960), (6, 1152)])

    def test_reject_invalid_contracts(self):
        c = self.suite["cases"][0]
        v = c["input"]
        for change in ({"mode": []}, {"project": "unknown"}, {"terrain": "hill"}, {"bunker": 0},
                       {"sensor": 1}, {"facilities": ["hq"]}, {"wild": "defender"}, {"turn": -1},
                       {"attacker": dict(v["attacker"], reactor=True)},
                       {"defender": dict(v["defender"], abilities=["sam", "sam"])},
                       {"attacker": dict(v["attacker"], planet=-5)}):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(c, input=dict(v, **change)))

    def test_reject_unknown_fingerprint_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "terranx.exe"
            with image.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
            proc = subprocess.run([sys.executable, "-S", "-m", "combat_tactical.strength_original",
                                   "--exe", str(image)], input=canonical(request), capture_output=True,
                                  env={**os.environ, "PYTHONPATH": str(HERE)}, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "")
        self.assertIn("unsupported executable SHA-256", proc.stderr)
