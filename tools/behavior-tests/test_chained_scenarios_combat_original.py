"""Asset-free checks on the complete combat chain and its recorded handoffs."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from chained_scenarios import combat_chain_original as adapter
from compare import read_json, validate_observations
from economy import reference_runner
from generate_chained_scenarios_combat import suite
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class ChainedCombatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/chained-scenarios-combat.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-chained-scenarios-combat.json")
        cls.trace = validate_observations(cls.record, cls.suite)
        cls.outputs = {case_id: {step["step"]: step for step in output["checkpoints"]}
                       for case_id, output in cls.trace.items()}

    def test_matrix_and_provenance(self):
        generated = suite()
        self.assertEqual(self.suite, generated)
        self.assertEqual(suite(), generated)
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), 432)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "16ae82af65a8ed367e2e10f4e865505a336d6ae17badcabf60f6ef22bc9052e1")
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        for module in (adapter, original, reference_runner, *adapter.SOURCE_MODULES):
            path = Path(module.__file__)
            self.assertEqual(ref["source_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_selected_defender_and_round_damage_persist(self):
        selected_slots, casualties, modifiers = set(), set(), set()
        for case in self.suite["cases"]:
            values = case["input"]
            adapter.validate(values)
            out = self.outputs[case["id"]]
            trace = self.trace[case["id"]]
            self.assertEqual(set(trace), {"checkpoints"})
            self.assertEqual(tuple(s["step"] for s in trace["checkpoints"]), adapter.STAGES)
            selection = out["selection"]
            slot = selection["selected"]
            selected_slots.add(slot)
            self.assertEqual([u["slot"] for u in selection["visited"]], [2, 1] if values["reverse"] else [1, 2])
            self.assertEqual(slot, selection["visited"][-1]["leader"])
            for side in ("attacker_modifiers", "defender_modifiers"):
                modifiers.update(m["label"] for m in out["strength"][side])
            prior = [selection["roster"][i]["damage"] for i in (0, slot)]
            weights = out["weights"]["damage_weights"]
            rounds = out["rounds"]
            for after in rounds["damage"]:
                increments = tuple(x-y for x, y in zip(after, prior))
                self.assertIn(increments, ((weights[0], 0), (0, weights[1])))
                prior = after
            casualties.add(rounds["casualty"])
            self.assertEqual([out["promotion"]["roster"][i]["damage"] for i in (0, slot)], prior)
        self.assertEqual(selected_slots, {1, 2})
        self.assertEqual(casualties, {0, 1, 2})
        self.assertTrue({"jammer", "bunker", "mobile_in_open"} <= modifiers)

    def test_survivor_identity_through_compaction_and_recovery(self):
        remapped = healed = promoted = upgraded = 0
        for out in self.outputs.values():
            selection, promotion = out["selection"], out["promotion"]
            before = selection["roster"]
            victim = out["rounds"]["casualty"]
            winner = promotion["survivor"]
            self.assertEqual({victim, winner}, {0, selection["selected"]})
            promoted += promotion["roster"][winner]["morale"] > before[winner]["morale"]
            after = out["elimination"]["roster"]
            self.assertEqual({u["design"] for u in after}, {u["design"] for u in before} - {before[victim]["design"]})
            self.assertEqual(len(after), 2)
            for i, unit in enumerate(after):
                for direction, link in enumerate(unit["links"]):
                    if link != -1:
                        self.assertEqual(after[link]["links"][1-direction], i)
                        self.assertEqual(after[link]["xy"], unit["xy"])
            visit = out["monolith"]
            live = visit["slot"]
            remapped += live != winner
            self.assertEqual(after[live]["design"], before[winner]["design"])
            self.assertEqual(after[live]["morale"], promotion["roster"][winner]["morale"])
            self.assertEqual(after[live]["damage"], promotion["roster"][winner]["damage"])
            healed += after[live]["damage"] > visit["roster"][live]["damage"]
            upgraded += after[live]["morale"] < visit["roster"][live]["morale"]
            self.assertEqual(visit["roster"][1-live], after[1-live])
            self.assertEqual(visit["roster"][live]["damage"], 0)
            for slot, member in enumerate(visit["roster"]):
                level = out[f"effective_morale_slot_{slot}"]
                self.assertEqual((level["slot"], level["level"]), (slot, member["morale"]))
        self.assertTrue(all(n > 0 for n in (remapped, healed, promoted, upgraded)))

    def test_controlled_cross_stage_contrasts(self):
        healthy = self.outputs["combat-line-garrison-line-land-d0-r0-m1-s3"]
        wounded = self.outputs["combat-line-garrison-line-land-d8-r0-m1-s3"]
        reseeded = self.outputs["combat-line-garrison-line-land-d0-r0-m1-s41"]
        self.assertEqual((healthy["selection"]["selected"], wounded["selection"]["selected"]), (1, 2))
        self.assertEqual((healthy["strength"]["raw"], wounded["strength"]["raw"]), ([896, 1152], [896, 512]))
        for stage in ("selection", "strength", "weights"):
            self.assertEqual(healthy[stage], reseeded[stage])
        self.assertEqual((healthy["rounds"]["casualty"], reseeded["rounds"]["casualty"]), (0, 1))
        self.assertNotEqual(healthy["elimination"]["roster"], reseeded["elimination"]["roster"])
        self.assertNotEqual(healthy["monolith"]["roster"], reseeded["monolith"]["roster"])
        bunker = self.outputs["combat-rover-jammer-fusion-bunker-d0-r0-m1-s3"]["strength"]
        self.assertEqual(bunker["defender_modifiers"],
                         [dict(label="bunker", percent=50), dict(label="jammer", percent=50)])

    def test_validation_and_fingerprint_gate(self):
        values = self.suite["cases"][0]["input"]
        for patch in (dict(morale=True), dict(seed=-1), dict(first_damage=10), dict(reverse=1),
                      dict(defenders=[]), dict(selected=1), dict(site="unknown")):
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                adapter.validate(values | patch)
        req = canonical(probe_request({"version": 1, "cases": self.suite["cases"][:1]}))
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "terranx.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            p = subprocess.run([sys.executable, "-S", "-m", "chained_scenarios.combat_chain_original",
                                "--exe", str(exe)], cwd=HERE, input=req, text=True, capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")
        self.assertIn("unsupported executable SHA-256", p.stderr)


if __name__ == "__main__":
    unittest.main()
