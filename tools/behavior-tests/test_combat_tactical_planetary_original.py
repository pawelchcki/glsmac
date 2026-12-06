import os
from collections import Counter
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat_tactical import planetary_original as adapter
from compare import read_json, validate_observations
from generate_combat_tactical_planetary import build
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, probe_request

ROOT = Path(__file__).resolve().parent


class PlanetaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT/"cases/combat-tactical-planetary.json")
        cls.record = read_json(ROOT/"observations/smacx-gog-2.0-combat-tactical-planetary.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.cases = cls.suite["cases"]

    def test_complete_generator_and_provenance(self):
        self.assertEqual(self.suite, build())
        self.assertEqual(len({canonical(c["input"]) for c in self.cases}), len(self.cases))
        self.assertEqual(Counter(c["input"]["stage"] for c in self.cases),
                         {"interception":2304, "blast":844, "atrocity":145, "crater":167})
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        for path in (adapter.__file__, adapter.crt.__file__, adapter.crater.__file__, adapter.diplomacy.__file__):
            self.assertEqual(ref["source_sha256"][Path(path).name], hashlib.sha256(Path(path).read_bytes()).hexdigest())
        for c in self.cases:
            adapter.validate(c["input"])

    def test_sequenced_interception_and_wrap(self):
        observed = {canonical(c["input"]): self.outputs[c["id"]] for c in self.cases}
        witness = self.outputs["interception-0327"]
        self.assertEqual(witness["attempts"], [{"source":"orbital", "remainder":41},
                                               {"source":"flechette", "remainder":67}, {"source":"orbital_sacrifice"}])
        self.assertEqual([witness[k] for k in ("intercepted","pods_after","used_after")], [True,0,0])
        probe = dict(stage="interception", pods=0, used=0, flechette="other_side", owner=2,
                     seed=1, center=[0,0], wrap=False)
        self.assertEqual(observed[canonical(probe)]["attempts"], [])
        self.assertEqual(observed[canonical(dict(probe, wrap=True))]["attempts"], [{"source":"flechette", "remainder":41}])
        self.assertEqual(observed[canonical(dict(probe, wrap=True, owner=1))]["attempts"], [])
        for c in self.cases:
            if c["input"]["stage"] == "interception":
                out = self.outputs[c["id"]]
                self.assertLessEqual(out["used_after"], out["pods_after"])
                self.assertGreaterEqual(out["used_after"], 0)

    def test_blast_traversal_and_removal_boundaries(self):
        dispatch = set()
        for c in self.cases:
            v = c["input"]
            if v["stage"] != "blast":
                continue
            o = self.outputs[c["id"]]
            dispatch.add(o["next_action"])
            xy = [tuple(p) for p in o["tiles_visited"]]
            self.assertEqual(list(xy[0]), v["center"])
            if not v["wrap"]:
                self.assertEqual(len(set(xy)), len(xy))
            self.assertTrue(all(0 <= x < 16 and 0 <= y < 16 and (x-y)%2 == 0 for x,y in xy))
            if v["plan"] == "buster" and v["center"] == [8,8] and v["occupant"] == "empty":
                self.assertEqual(o["search_positions"], {1:9, 2:25, 3:49, 4:81}[v["reactor"]])
                if v["reactor"] == 4:
                    self.assertEqual((len(xy), len(set(xy))), (80 if v["wrap"] else 79, 79))
                else:
                    self.assertEqual(len(xy), o["search_positions"])
            if o["next_action"] != "sweep_complete":
                self.assertEqual(o["target_slot"], 0)
                self.assertEqual(xy[-1], tuple((c+d)%16 for c,d in zip(v["center"],v["offset"])))
        self.assertEqual(dispatch, {"sweep_complete", "stack_kill", "base_kill"})

    def test_original_atrocity_dispatch(self):
        for c in self.cases:
            v = c["input"]
            if v["stage"] != "atrocity":
                continue
            o = self.outputs[c["id"]]
            if v["base_owner"] >= 0:
                self.assertEqual(o["dispatched_arguments"], [1, v["base_owner"]])
            elif v["unit_owner"] >= 0:
                self.assertEqual(o["dispatched_arguments"], [1, v["unit_owner"]])
            else:
                self.assertEqual(o, {"dispatched_arguments":[1,-1]})
        self.assertEqual(self.outputs["atrocity-3222"]["diplomacy_after"]["major_atrocities"], 1)

    def test_invalid_fixtures(self):
        for field, value in (("seed", True), ("pods", -1), ("used", 4), ("owner", 4), ("wrap", 1),
                             ("center", [False,False]), ("flechette", [])):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                adapter.validate(dict(self.cases[0]["input"], **{field:value}))

    def test_fingerprint_gate_without_site_packages(self):
        request = canonical(probe_request({"version":1,"cases":self.cases[:1]}))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"terranx.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            p = subprocess.run([sys.executable, "-S", "-m", "combat_tactical.planetary_original", "--exe", str(path)],
                               cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT)), input=request, text=True, capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("unsupported executable SHA-256", p.stderr)
            self.assertEqual(p.stdout, "")
