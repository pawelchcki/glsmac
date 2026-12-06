from collections import Counter
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat_tactical import resolution_original as adapter
from compare import read_json, validate_observations
from generate_combat_tactical_resolution import build
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, probe_request

ROOT = Path(__file__).resolve().parent


class ResolutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT/"cases/combat-tactical-resolution.json")
        cls.record = read_json(ROOT/"observations/smacx-gog-2.0-combat-tactical-resolution.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.by_input = {canonical(c["input"]): cls.outputs[c["id"]] for c in cls.suite["cases"]}

    def stage(self, stage):
        for c in self.suite["cases"]:
            if c["input"]["stage"] == stage:
                yield c["input"], self.outputs[c["id"]]

    def test_complete_generator_and_provenance(self):
        self.assertEqual(self.suite, build())
        counts = Counter(c["input"]["stage"] for c in self.suite["cases"])
        self.assertEqual(counts, {"round":972, "bombard":1296, "collateral":243, "base":320, "adjust":1000,
                                  "gas_decision":240, "air_battle":432, "elimination":222, "amphibious":144})
        self.assertEqual(len(self.by_input), sum(counts.values()))
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        modules = (adapter, adapter.crt, adapter.air_battle, adapter.elimination, adapter.assault, adapter.diplomacy)
        for mod in modules:
            path = Path(mod.__file__)
            self.assertEqual(ref["source_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
        for c in self.suite["cases"]:
            adapter.validate(c["input"])

    def test_odds_and_round_damage(self):
        conventional, psi = [self.outputs[k] for k in ("round-0444", "round-0480")]
        self.assertEqual(conventional["displayed_odds"], [1,15])
        self.assertEqual(psi["displayed_odds"], [1,15])
        self.assertEqual([conventional["damage_weights"],psi["damage_weights"]], [[1,1],[2,3]])
        self.assertEqual(conventional["damage_after"], [19,1])
        self.assertEqual(psi["damage_after"], [19,3])
        for v, o in self.stage("round"):
            prev = [v[k]["damage"] for k in ("attacker","defender")]
            changes = [n-p for n,p in zip(o["damage_after"],prev)]
            self.assertIn(changes, ([o["damage_weights"][0],0], [0,o["damage_weights"][1]]))

    def test_bombardment_caps(self):
        for v, o in self.stage("bombard"):
            self.assertLessEqual(o["applied_damage"], o["rolled_damage"])
            self.assertGreaterEqual(o["applied_damage"], 0)
            self.assertEqual(v["defender"]["damage"]+o["applied_damage"], o["damage_after"])
        self.assertEqual(self.outputs["bombard-0977"]["rolled_damage"], 9)
        self.assertEqual(self.outputs["bombard-0977"]["applied_damage"], 1)
        self.assertEqual(self.outputs["bombard-0978"]["applied_damage"], 0)
        self.assertEqual({o["minimum_hp"] for v,o in self.stage("bombard") if v["caps"] == [50,50,100]
                          and v["defender"]["reactor"] == 2 and v["defender"]["triad"] == "sea"
                          and v["site"] == "clear"}, {0})

    def test_stack_disposition_and_casualties(self):
        for v, o in self.stage("collateral"):
            self.assertEqual(o["visited"], list(range(1,1+len(v["stack"]))))
            self.assertEqual(len(o["damage_after"]), len(o["casualty_decisions"]))
        self.assertEqual(self.outputs["collateral-2466"]["casualty_decisions"], ["battle_kill","battle_kill","keep"])
        self.assertEqual(self.outputs["collateral-2466"]["damage_after"], [23,4,33])
        self.assertEqual({o["stack_disposition"] for _,o in self.stage("collateral")}, {"keep","wipe"})
        self.assertEqual({o["next_action"] for _,o in self.stage("base")}, {"base_kill","continue","spot_base"})
        self.assertEqual(self.outputs["base-2671"]["intel_for_attacker"], 2)
        self.assertEqual(self.outputs["base-2679"]["intel_for_attacker"], 0)

    def test_native_faction_and_gas_boundaries(self):
        self.assertEqual(self.outputs["adjust-3813"]["final_strengths"], [255,64])
        self.assertEqual(self.outputs["adjust-3817"]["final_strengths"], [255,129])
        active = 0
        for v,o in self.stage("gas_decision"):
            if o["activated"]:
                active += 1
                self.assertTrue(v["ability"] and v["apply"])
                self.assertFalse(v["weapon_psi"] or v["armor_psi"])
                self.assertEqual(o["offense"], 382)
                self.assertEqual(o["atrocity_arguments"], [1,2,int(v["base"]),0])
                self.assertIn("victim_status", o["diplomacy_after"])
            else:
                self.assertEqual(o["offense"], 255)
                self.assertEqual(o["atrocity_arguments"], [])
        self.assertGreater(active, 0)

    def test_full_evaluator_and_round_trajectory(self):
        for v, o in self.stage("air_battle"):
            slot = o["defender_slot"]
            self.assertIn(slot, range(1,len(v["defenders"])+1))
            self.assertTrue(o["round_damage"])
            hp = 20 if v["defenders"][slot-1] == "fusion" else 10
            prev = [0, v["damage"] if slot == 1 else 0]
            for pair in o["round_damage"]:
                changes = [a-b for a,b in zip(pair,prev)]
                self.assertIn(changes, ([o["damage_weights"][0],0], [0,o["damage_weights"][1]]))
                prev = pair
            self.assertTrue(prev[0] >= 10 or prev[1] >= hp)
        fixture = dict(stage="air_battle", attacker="jet", defenders=["jet"], site="land", damage=0, morale=1, seed=19)
        direct = self.by_input[canonical(fixture)]
        interception = self.by_input[canonical(dict(fixture, defenders=["fighter"]))]
        self.assertEqual((direct["mode"], interception["mode"]), (0,26))
        self.assertEqual((direct["evaluation_score"], interception["evaluation_score"]), (41,6))
        self.assertEqual(interception["round_damage"][-1], [10,3])

    def test_invalid_fixtures(self):
        def rejects(v, changes):
            for change in changes:
                with self.subTest(change=change), self.assertRaises(ProtocolError):
                    adapter.validate(dict(v, **change))
        v, _ = next(self.stage("round"))
        rejects(v, [{"seed":True}, {"offense":0}, {"attacker":dict(v["attacker"], reactor=0)},
                    {"attacker":dict(v["attacker"], plan=[])}, {"psi_source":"both"}])
        v, _ = next(self.stage("bombard"))
        rejects(v, [{"caps":[50]}, {"caps":[True,50,50]}, {"site":"sea"}])
        v, _ = next(self.stage("collateral"))
        rejects(v, [{"primary":0}, {"stack":[]}, {"owner":8}])

    def test_fingerprint_gate_without_site_packages(self):
        request = canonical(probe_request({"version":1,"cases":self.suite["cases"][:1]}))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"terranx.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            p = subprocess.run([sys.executable, "-S", "-m", "combat_tactical.resolution_original", "--exe", str(path)],
                               cwd=ROOT, env=dict(os.environ,PYTHONPATH=str(ROOT)), input=request, text=True, capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("unsupported executable SHA-256", p.stderr)
            self.assertEqual(p.stdout, "")
