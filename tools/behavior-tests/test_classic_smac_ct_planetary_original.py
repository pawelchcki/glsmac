"""Asset-free checks of the Classic Planet Buster reference and SMAX controls."""

from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_combat import planetary_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_ct_planetary import build
from original import EXECUTABLE_SHA256 as EXPANSION_SHA256
from protocol import ProtocolError, canonical, probe_request

ROOT = Path(__file__).resolve().parent


class PlanetaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ct-planetary.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ct-planetary.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.expansion = read_json(ROOT / "cases/combat-tactical-planetary.json")
        cls.other_record = read_json(ROOT / "observations/smacx-gog-2.0-combat-tactical-planetary.json")
        cls.other = validate_observations(cls.other_record, cls.expansion)

    def test_complete_generator_and_provenance(self):
        self.assertEqual(self.suite, build())
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["input"]["stage"] for c in cases),
                         dict(interception=144, blast=844, crater=167, atrocity=145))
        self.assertEqual(len({canonical(c["input"]) for c in cases}), len(cases))
        for c in cases:
            adapter.validate(c["algorithm"], c["input"])
        for record, digest in ((self.record, EXECUTABLE_SHA256), (self.other_record, EXPANSION_SHA256)):
            self.assertEqual(record["repeat"], 2)
            self.assertEqual(record["reference"]["executable_sha256"], digest)
        self.assertEqual(self.record["reference"]["engine_version"], "2.1.4")

    def test_atrocity_returns_and_implicit_faction_scope(self):
        classic = [c for c in self.suite["cases"] if c["algorithm"] == adapter.TERRESTRIAL]
        peers = {canonical(c["input"]): self.other[c["id"]] for c in self.expansion["cases"]
                 if c["input"]["stage"] == "atrocity"}
        self.assertEqual(len(classic), 144)
        for c in classic:
            out = self.outputs[c["id"]]
            self.assertEqual(canonical(out), canonical(peers[canonical(c["input"])]), c["id"])
            self.assertEqual(len(out["diplomacy_after"]), 9)
        self.assertEqual(self.outputs["atrocity-3148"], dict(dispatched_arguments=[1, -1]))
        self.assertEqual(self.outputs["atrocity-3222"]["dispatched_arguments"], [1, 2])

    def test_expansion_facility_against_absent_site_control(self):
        controls = {canonical(c["input"]): self.outputs[c["id"]] for c in self.suite["cases"]
                    if c["input"]["stage"] == "interception"}
        compared = rolls = changed_return = 0
        for c in self.expansion["cases"]:
            v = c["input"]
            if v["stage"] != "interception" or v["flechette"] == "absent":
                continue
            other = self.other[c["id"]]
            baseline = controls[canonical(dict(v, flechette="absent", owner=2))]
            attempted = any(event["source"] == "flechette" for event in other["attempts"])
            self.assertEqual(canonical(other) != canonical(baseline), attempted, c["id"])
            compared += 1
            rolls += attempted
            changed_return += other["intercepted"] != baseline["intercepted"]
        self.assertEqual((compared, rolls, changed_return), (2160, 682, 88))
        self.assertFalse(self.outputs["interception-0000"]["intercepted"])
        self.assertEqual(self.other["interception-0036"]["attempts"], [dict(source="flechette", remainder=38)])
        self.assertTrue(self.other["interception-0036"]["intercepted"])

    def test_blast_traversal_and_crater_changes(self):
        flat = self.outputs["blast-3018"]["tiles_visited"]
        cylinder = self.outputs["blast-3039"]["tiles_visited"]
        self.assertEqual((len(flat), len(cylinder), len(set(map(tuple, cylinder)))), (79, 80, 79))
        self.assertEqual(cylinder.count([0, 8]), 2)
        actions = {o["next_action"] for o in self.outputs.values() if "next_action" in o}
        self.assertEqual(actions, {"base_kill", "stack_kill", "sweep_complete"})
        self.assertEqual(self.outputs["interception-0288"]["attempts"],
                         [dict(source="orbital", remainder=38), dict(source="orbital_sacrifice")])
        changes = {tuple(t["xy"]): t["fields"] for t in self.outputs["crater-3344"]["changed_tiles"]}
        self.assertEqual(changes[(6, 4)], dict(contour=70, faction_items=[0]*7, items=0, level=2))

    def test_reject_expansion_and_invalid_inputs(self):
        v = self.suite["cases"][0]["input"]
        for key, value in (("seed", True), ("pods", -1), ("used", 4), ("owner", 4),
                           ("wrap", 1), ("center", [False, False]), ("flechette", "target")):
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                adapter.validate(adapter.ALGORITHM, dict(v, **{key: value}))
        with self.assertRaises(ProtocolError):
            adapter.validate(adapter.TERRESTRIAL, v)

    def test_reject_wrong_content_before_importing_unicorn(self):
        cases = self.suite["cases"][:1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "terran.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "classic_smac_combat.planetary_original", "--exe", str(exe)],
                cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT)),
                input=canonical(probe_request({"version": 1, "cases": cases})),
                capture_output=True, text=True, timeout=30)
        self.assertIn("unsupported Classic terran.exe fingerprint", result.stderr)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
