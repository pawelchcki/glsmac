"""Replay the Classic promotion and withdrawal archive with system Python."""
from collections import Counter
import unittest

from classic_smac.edition_matrix import ROOT, evidence, CLASSIC_SHA256
from classic_smac_combat.promotion_original import ALGORITHM, validate
from compare import read_json
from generate_classic_smac_ct_promotion import suite
from protocol import ProtocolError

CASES = "cases/classic-smac-ct-promotion.json"
OBSERVATIONS = "observations/smac-gog-classic-ct-promotion.json"


class PromotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.rows = evidence(CASES, OBSERVATIONS, CLASSIC_SHA256)

    def test_grid_and_classic_ability_scope(self):
        self.assertEqual(suite(), read_json(ROOT / CASES))
        actions = Counter()
        for case in self.cases:
            self.assertEqual(case["algorithm"], ALGORITHM)
            validate(ALGORITHM, case["input"])
            actions[case["input"]["action"]] += 1
        self.assertEqual(actions, dict(promote=462, monolith=344, retreat=790, withdrawal=214, stack_order=119))
        sample = next(c["input"] for c in self.cases if c["input"]["action"] == "retreat")
        with self.assertRaisesRegex(ProtocolError, "Dissociative Wave"):
            validate(ALGORITHM, dict(sample, wave=True))

    def test_victory_roll_and_monolith_disappearance(self):
        a, b = (self.rows[f"promotion-3-0-{seed}"] for seed in (0, 1))
        self.assertEqual((a["effective_after"], a["seed_after"]), (4, 2531011))
        self.assertEqual((b["effective_after"], b["seed_after"]), (3, 2745024))
        visit = self.rows["late-visited-8"]
        self.assertEqual((visit["tile_items"], visit["owner_view_items"]), (0x02000002, 0x02000002))
        self.assertEqual((visit["want_before"], visit["want_after"], visit["morale"], visit["state"]), (1, 0, 3, 256))
        healed = self.rows["monolith-2-0-9-1-conventional"]
        self.assertEqual((healed["damage"], healed["morale"], healed["movement_spent"]), (0, 2, 3))

    def test_escape_preserves_each_hit_and_world_occupancy(self):
        escape = self.rows["escape-water-0-0"]
        self.assertEqual(escape["rounds"], [[0, 1], [0, 2], [0, 3], [1, 3], [1, 4], [1, 5]])
        self.assertEqual((escape["initial_countdown"], escape["checkpoint"]), (5, "after_relocation"))
        self.assertEqual(escape["occupied_tiles"], [[2, 4, 1], [6, 4, 2]])
        self.assertEqual(escape["units"][1]["position"], [6, 4])
        blocked = self.rows["escape-water-7-0"]
        self.assertEqual(blocked["checkpoint"], "zero_hit_points")
        self.assertEqual(blocked["units"][1], dict(position=[4, 4], links=[-1, -1], damage=10))
        self.assertEqual(blocked["rounds"][-1], [2, 10])
        self.assertEqual(self.rows["screen-1-0-1-open-0"]["withdrawal_damage_countdown"], 0)

    def test_stack_reorder_preserves_selected_identity(self):
        for case in self.cases:
            v = case["input"]
            if v["action"] != "stack_order":
                continue
            units = self.rows[case["id"]]["units"]
            order = [v["selected"], *(i for i in v["order"] if i != v["selected"])]
            for index, slot in enumerate(order):
                self.assertEqual(units[slot]["morale"], slot)
                self.assertEqual(units[slot]["position"], [0, 0])
                self.assertEqual(units[slot]["links"], [order[index+1] if index+1 < len(order) else -1,
                                                        order[index-1] if index else -1])
