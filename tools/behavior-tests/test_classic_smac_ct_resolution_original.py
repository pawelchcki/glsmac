"""Asset-free checks on the full Classic resolution archive."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE, load_image
from classic_smac_combat.resolution_original import ALGORITHM, validate
from compare import read_json, validate_observations
from generate_classic_smac_ct_resolution import build
from original import ProbeError
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent
COUNTS = {
    "round": 972, "bombard": 1296, "collateral": 243, "base": 320, "adjust": 1000,
    "gas_decision": 240, "air_battle": 432, "elimination": 222, "amphibious": 144,
}


class ClassicResolutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ct-resolution.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ct-resolution.json")
        cls.observed = validate_observations(cls.record, cls.suite)

    def stage(self, stage):
        for case in self.suite["cases"]:
            if case["input"]["stage"] == stage:
                yield case["input"], self.observed[case["id"]]

    def test_exact_generator_provenance_and_scope(self):
        self.assertEqual(self.suite, build())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        counts = Counter()
        for case in self.suite["cases"]:
            validate(case["algorithm"], case["input"])
            counts[case["input"]["stage"]] += 1
        self.assertEqual(counts, COUNTS)

    def test_seeded_round_and_bombardment_boundaries(self):
        conventional, psi = [self.observed[k] for k in ("round-0444", "round-0480")]
        self.assertEqual(conventional["displayed_odds"], psi["displayed_odds"])
        self.assertEqual(psi["displayed_odds"], [1, 15])
        self.assertEqual(conventional["damage_after"], [19, 1])
        self.assertEqual(psi["damage_after"], [19, 3])
        self.assertEqual([self.observed[f"bombard-{i:04d}"]["applied_damage"] for i in (977, 978)], [1, 0])
        for v, out in self.stage("bombard"):
            self.assertLessEqual(out["applied_damage"], out["rolled_damage"])
            self.assertEqual(out["damage_after"], v["defender"]["damage"] + out["applied_damage"])
        for v, out in self.stage("air_battle"):
            slot = out["defender_slot"]
            self.assertIn(slot, range(1, len(v["defenders"]) + 1))
            old = [0, v["damage"] if slot == 1 else 0]
            for step in out["round_damage"]:
                changes = [now - before for now, before in zip(step, old)]
                self.assertIn(changes, ([out["damage_weights"][0], 0], [0, out["damage_weights"][1]]))
                old = step
            maximum = 20 if v["defenders"][slot - 1] == "fusion" else 10
            self.assertTrue(old[0] >= 10 or old[1] >= maximum)

    def test_stack_and_assault_decisions(self):
        for v, out in self.stage("collateral"):
            self.assertEqual(out["visited"], list(range(1, len(v["stack"]) + 1)))
            self.assertEqual(len(out["casualty_decisions"]), len(v["stack"]))
        self.assertEqual(self.observed["collateral-2466"]["casualty_decisions"], ["battle_kill", "battle_kill", "keep"])
        for v, out in self.stage("elimination"):
            self.assertEqual(len(out["survivors"]), out["vehicle_count"])
            self.assertEqual(len(out["removal_order"]) + out["vehicle_count"], len(v["profiles"]) + 2)
            removed = set(out["removal_order"])
            self.assertTrue(removed.isdisjoint(row["original_slot"] for row in out["survivors"]))
        self.assertEqual({o["next_action"] for _, o in self.stage("base")}, {"continue", "base_kill", "spot_base"})
        self.assertEqual({o["message"] for _, o in self.stage("amphibious")}, {None, "AMPHIBBASE", "NOTAMPHIB"})
        for v, out in self.stage("amphibious"):
            if out["message"]:
                self.assertEqual((out["decision"], v["feedback"], out["substitution"]),
                                 ("deny", "local", "amphibious_pods"))

    def test_gas_dispatch_and_notice(self):
        self.assertEqual(self.observed["adjust-3813"]["final_strengths"], [255, 64])
        self.assertEqual(self.observed["adjust-3817"]["final_strengths"], [255, 129])
        active = []
        for v, out in self.stage("gas_decision"):
            if out["activated"]:
                self.assertTrue(v["ability"] and v["apply"])
                self.assertEqual(out["offense"], 382)
                self.assertEqual(out["atrocity_arguments"], [1, 2, int(v["base"])])
                active.append(out["diplomacy_after"]["checkpoint"])
            else:
                self.assertEqual(out["atrocity_arguments"], [])
                self.assertNotIn("diplomacy_after", out)
        self.assertEqual(Counter(active), {"before_sanction_notice": 4, "return": 10})
        notice = self.observed["gas_decision-3952"]["diplomacy_after"]
        self.assertEqual((notice["atrocities"], notice["blemishes"], notice["reputation"]), (1, 1, 1))
        self.assertEqual((notice["sanctions"], notice["notice_turns_slot"], notice["sanctions_after_notice"]),
                         (0, 10, 10))

    def test_rejects_wrong_image_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "terran.exe"
            with image.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            with self.assertRaisesRegex(ProbeError, "fingerprint"):
                load_image(image)
        v, _ = next(self.stage("round"))
        for changes in ({"seed": True}, {"offense": 0}, {"psi_source": "both"}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                validate(ALGORITHM, dict(v, **changes))
