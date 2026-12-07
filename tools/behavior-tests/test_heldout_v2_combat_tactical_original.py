"""Asset-free checks on tactical fixture coverage and the recorded combat decisions."""

from collections import Counter, defaultdict
from pathlib import Path
import unittest

from combat_tactical import defender_original as defender
from combat_tactical import planetary_original as planetary
from combat_tactical import promotion_original as promotion
from combat_tactical import resolution_original as resolution
from combat_tactical import strength_original as strength
from compare import read_json, validate_observations


HERE = Path(__file__).resolve().parent


class TacticalHeldoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(HERE / "cases/heldout-v2-combat-tactical.json")
        record = read_json(HERE / "observations/smacx-gog-2.0-heldout-v2-combat-tactical.json")
        outputs = validate_observations(record, suite)
        cls.rows = defaultdict(list)
        for case in suite["cases"]:
            cls.rows[case["algorithm"]].append((case, outputs[case["id"]]))

    def test_declared_fixture_domains(self):
        validators = {strength.ALGORITHM: strength.validate_case, defender.ALGORITHM: defender.validate_case,
                      promotion.ALGORITHM: lambda c: promotion.validate(c["input"]),
                      resolution.ALGORITHM: lambda c: resolution.validate(c["input"]),
                      planetary.ALGORITHM: lambda c: planetary.validate(c["input"])}
        self.assertEqual(self.rows.keys(), validators.keys())
        for algorithm, rows in self.rows.items():
            self.assertEqual(len(rows), 320)
            for case, _ in rows:
                validators[algorithm](case)

    def test_strength_modifiers_and_defender_visits(self):
        labels = set()
        for case, out in self.rows[strength.ALGORITHM]:
            for entries in out["modifiers"].values():
                self.assertLessEqual(len(entries), 4, case["id"])
                labels.update(e["label"] for e in entries)
        self.assertTrue({"trance", "empath", "jammer", "fanatic"} <= labels)

        selections, skipped = defaultdict(set), 0
        for case, out in self.rows[defender.ALGORITHM]:
            fixture = case["input"]
            visits = out["visits"]
            self.assertEqual([v["vehicle"] for v in visits], fixture["chain"], case["id"])
            skipped += sum(v["strengths"] is None for v in visits)
            if len(fixture["stack"]) == 2:
                first, second = fixture["stack"]
                gap = second["damage"] - first["damage"]
                selections[gap].add((tuple(fixture["chain"]), out["selected"]))
        self.assertEqual(selections[0], {((1, 2), 2), ((2, 1), 2)})
        self.assertEqual(selections[1], {((1, 2), 1), ((2, 1), 1)})
        self.assertGreater(skipped, 0)

    def test_promotion_and_withdrawal_endpoints(self):
        outcomes = defaultdict(set)
        for case, out in self.rows[promotion.ALGORITHM]:
            v = case["input"]
            action = v["action"]
            if action == "withdrawal":
                outcomes[action].add(out["checkpoint"])
                self.assertTrue(out["rounds"], case["id"])
                if out["checkpoint"] == "after_relocation":
                    self.assertNotEqual(out["units"][1]["position"], [4, 4], case["id"])
            elif action == "retreat":
                outcomes[action].add(out["withdrawal_damage_countdown"] > 0)
            elif action == "monolith":
                outcomes[action].add(out["tile_items"])
            elif action == "promote":
                outcomes[action].add(out["morale"] > v["morale"])
        self.assertEqual(outcomes["withdrawal"], {"zero_hit_points", "after_relocation"})
        self.assertEqual(outcomes["retreat"], {True, False})
        self.assertEqual(outcomes["promote"], {True, False})
        self.assertGreater(len(outcomes["monolith"]), 1)

    def test_resolution_and_assault_endpoints(self):
        outcomes = defaultdict(set)
        messages = set()
        for case, out in self.rows[resolution.ALGORITHM]:
            v = case["input"]
            stage = v["stage"]
            if stage == "amphibious":
                outcomes[v["gate"]].add(out["decision"])
                messages.add(out["message"])
            elif stage == "bombard":
                self.assertEqual(out["damage_after"], v["defender"]["damage"] + out["applied_damage"], case["id"])
                outcomes[stage].add(out["applied_damage"] > 0)
            elif stage == "base":
                outcomes[stage].add(out["population_after"] < v["population"])
            elif stage == "round":
                outcomes[stage].add(out["damage_after"][0] != v["attacker"]["damage"])
        for key in ("bombard", "base", "round"):
            self.assertEqual(outcomes[key], {True, False}, key)
        for gate in ("origin", "destination"):
            self.assertEqual(outcomes[gate], {"deny", "continue"}, gate)
        self.assertEqual(messages, {None, "AMPHIBBASE", "NOTAMPHIB"})

    def test_strategic_defenses_and_blast_checkpoints(self):
        attempts, actions, victims = set(), set(), set()
        counts = Counter()
        changed_seam = False
        for case, out in self.rows[planetary.ALGORITHM]:
            v = case["input"]
            stage = v["stage"]
            counts[stage] += 1
            if stage == "interception":
                attempts.update(a["source"] for a in out["attempts"])
                self.assertLessEqual(out["pods_after"], v["pods"], case["id"])
            elif stage == "blast":
                actions.add(out["next_action"])
            elif stage == "atrocity":
                victims.add(tuple(out["dispatched_arguments"]))
                self.assertIn("diplomacy_after", out)
            elif stage == "crater":
                self.assertEqual(len(out["passes"]), v["steps"], case["id"])
                if v["wrap"] and v["center"][0] == 0:
                    changed_seam |= any(tile["xy"][0] >= 10 for tile in out["changed_tiles"])
        self.assertEqual(counts, {"interception": 120, "blast": 60, "crater": 80, "atrocity": 60})
        self.assertEqual(attempts, {"orbital", "flechette", "orbital_sacrifice"})
        self.assertEqual(actions, {"base_kill", "stack_kill", "sweep_complete"})
        self.assertEqual(victims, {(1, 2), (1, 3)})
        self.assertTrue(changed_seam)


if __name__ == "__main__":
    unittest.main()
