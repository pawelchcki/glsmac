"""Asset-free checks of world-rule boundaries and their recorded effects."""

from collections import defaultdict
from itertools import combinations, product
import unittest

from compare import read_json, validate_observations
from heldout_stress.common import HARNESS, case_path


class WorldStressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("world"))
        record = read_json(HARNESS / "observations/smacx-gog-2.0-heldout-stress-world.json")
        outputs = validate_observations(record, suite)
        cls.inputs = defaultdict(list)
        cls.outputs = defaultdict(list)
        for case in suite["cases"]:
            cls.inputs[case["algorithm"]].append(case["input"])
            cls.outputs[case["algorithm"]].append(outputs[case["id"]])

    def test_world_surface_and_work_boundaries(self):
        tiles = self.inputs["world.tile_yields.v1"]
        self.assertEqual({row["altitude"] for row in tiles}, set(range(8)))
        self.assertEqual({row["bonus"] for row in tiles}, {"none", "nutrient", "mineral", "energy"})
        self.assertEqual({row["mirror_neighbors"] for row in tiles}, set(range(4)))
        former = self.inputs["world.former_work_estimate.v1"]
        self.assertEqual({row["action"] for row in former}, set(range(19)))
        self.assertTrue({0, 1, 127, 128, 254, 255} <= {row["work_done"] for row in former})
        turns = {row["remaining_turns"] for row in self.outputs["world.former_work_estimate.v1"]}
        self.assertLess(min(turns), 0)
        self.assertIn(0, turns)
        self.assertGreater(max(turns), 0)
        fees = self.inputs["world.elevation_fee.v1"]
        self.assertEqual({len(r["bases"]) for r in fees}, {1, 2, 3})
        self.assertTrue({(False, 255), (True, 255), (False, 0), (True, 0)} <=
                        {(row["flat_map"], base["x"]) for row in fees for base in row["bases"]})
        distances = {r["final_base_search_distance"] for r in self.outputs["world.elevation_fee.v1"]}
        self.assertTrue({0, 9999} <= distances)

    def test_designs_and_movement(self):
        designs = self.inputs["unit.prototype_ability_cost.v1"]
        slots = {tuple(a["slot"] for a in row["abilities"]) for row in designs}
        self.assertEqual(slots, {(s,) for s in range(29)} | set(combinations(range(29), 2)))
        self.assertEqual({a["cost_code"] for r in designs for a in r["abilities"]}, set(range(-7, 9)))
        self.assertTrue({98, 99, 100} <= {r["components"]["offense"] for r in designs if r["components"]["missile"]})
        targets = [row["target"] for row in self.inputs["unit.upgrade_energy_quote.v1"]]
        self.assertTrue({0, 63, 64, 511} <= {t["design_id"] for t in targets})
        self.assertTrue({0, 1, 127, 128, 254, 255} <= {t["stored_rows"] for t in targets})
        moves = self.inputs["world.movement_step_cost.v1"]
        self.assertEqual({(row["chassis"], row["step"]) for row in moves},
                         set(product(range(9), ("east", "diagonal", "seam", "north"))))
        costs = {row["movement_subunits"] for row in self.outputs["world.movement_step_cost.v1"]}
        self.assertTrue({0, 1} <= costs)
        self.assertGreater(max(costs), 12)

    def test_faction_actions_and_scores(self):
        odds = self.inputs["world.probe_success.v1"]
        self.assertEqual({r["probe_rating"] for r in odds}, {-3, 1, 3})
        self.assertTrue(all(row["dialog_odds"] for row in self.outputs["world.probe_success.v1"]))
        quotes = {r["energy_quote"] for r in self.outputs["world.base_mind_control_cost.v1"]}
        self.assertIn(-1, quotes)
        self.assertGreater(max(quotes), 100000)
        votes = self.inputs["world.council_votes.v1"]
        self.assertEqual({len(r["bases"]) for r in votes}, set(range(17)))
        self.assertTrue({32767, 32768, 65535, 65536, 999999, 1000000} <=
                        {r["score_points"] for r in self.inputs["score.endgame_rating.v1"]})
        objectives = self.inputs["score.scenario_objective_count.v1"]
        for field in ("bases", "vehicles"):
            self.assertEqual({len(r[field]) for r in objectives}, set(range(5)))
