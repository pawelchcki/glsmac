from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
GAIANS, HIVE, UNIVERSITY, MORGAN, SPARTANS, BELIEVERS, PEACE = (
    f"player:{slot}" for slot in range(1, 8)
)


def base_for(state, owner):
    base, = [base for base in state["bases"] if base["owner"] == owner]
    return base


def units_by_observed_signature(state):
    return Counter((u["owner"], u["prototype"], u["home_native_slot"]) for u in state["units"])


class AIRivalExpansionStockReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/ai-rival-expansion-stock.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-expansion-stock.json")
        outputs = validate_observations(self.record, suite)
        self.case, = suite["cases"]
        points = validate_reference_output(outputs[self.case["id"]], self.case["input"])
        self.states = {2100 + point["state"]["turn"]: point["state"] for point in points}

    def test_repeat_and_native_inventory_in_every_selected_year(self):
        self.assertEqual(self.record["reference"]["profile"], "ai-rival-expansion-stock-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(len(self.case["input"]["actions"]), 32)
        self.assertEqual(list(self.states),
                         [2109, 2112, 2114, 2115, 2116, 2118, 2119, 2120, 2121, 2122, 2126,
                          2127, 2128, 2129, 2130, 2131, 2132])
        self.assertEqual([len(s["units"]) for s in self.states.values()],
                         [9, 9, 9, 10, 10, 10, 11, 11, 11, 12, 12, 8, 7, 7, 8, 8, 9])
        first = self.states[2109]
        bases = [(base["id"], base["owner"], base["x"], base["y"]) for base in first["bases"]]
        for state in self.states.values():
            self.assertEqual({row["id"] for row in state["players"]}, OWNERS)
            self.assertEqual(set(state["research"]), OWNERS)
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual([(base["id"], base["owner"], base["x"], base["y"]) for base in state["bases"]],
                             bases)
            self.assertEqual([base["native_slot"] for base in state["bases"]], list(range(7)))
            self.assertEqual([unit["native_slot"] for unit in state["units"]], list(range(len(state["units"]))))
            for unit in state["units"]:
                self.assertIn(unit["owner"], OWNERS)
                home = unit["home_native_slot"]
                if home == -1:
                    self.assertIsNone(unit["home_base"])
                else:
                    self.assertIn(home, range(7))
                    self.assertEqual(unit["home_base"], state["bases"][home]["id"])

    def test_my2109_agrees_with_the_previous_opening_trace(self):
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-later-opening-turns.json")
        expected = prior["observations"][0]["output"]["checkpoints"][-1]["state"]
        observed = self.states[2109]
        for field in ("turn", "map", "players", "research"):
            self.assertEqual(observed[field], expected[field])
        unit_fields = ("owner", "x", "y", "prototype", "home_base", "damage",
                       "order_code", "movement_spent_thirds")
        self.assertEqual(
            [tuple(unit[field] for field in unit_fields) for unit in observed["units"]],
            [tuple(unit[field] for field in unit_fields) for unit in expected["units"]],
        )
        for base, earlier in zip(observed["bases"], expected["bases"], strict=True):
            for field in ("id", "owner", "x", "y", "project", "population", "worked_tile_mask"):
                self.assertEqual(base[field], earlier[field])
            self.assertEqual(base["resources"]["minerals"], earlier["resources"]["minerals"])

    def test_stock_end_keeps_seven_size_one_bases_and_only_a_human_pod(self):
        for year, state in self.states.items():
            self.assertEqual([base["population"] for base in state["bases"]], [1] * 7)
            if year <= 2128:
                self.assertEqual([base["resources"]["nutrients"] for base in state["bases"]], [0] * 7)
            pods = [unit for unit in state["units"] if unit["prototype"] == "colony-pod"]
            if year < 2132:
                self.assertEqual(pods, [])
            else:
                pod, = pods
                self.assertEqual((pod["owner"], pod["x"], pod["y"], pod["home_native_slot"]), (GAIANS, 19, 67, 0))
        self.assertEqual(base_for(self.states[2129], HIVE)["resources"]["nutrients"], 1)
        self.assertEqual(base_for(self.states[2130], PEACE)["resources"]["nutrients"], 1)
        final = self.states[2132]
        self.assertEqual(base_for(final, HIVE)["resources"]["nutrients"], 4)
        self.assertEqual(base_for(final, PEACE)["resources"]["nutrients"], 3)
        for owner in (UNIVERSITY, BELIEVERS):
            base = base_for(final, owner)
            self.assertEqual(base["project"], {"id": 0, "name": "colony-pod"})
            self.assertEqual(base["resources"]["minerals"], 36)

    def test_unit_births_pair_with_the_original_home_project_and_stock(self):
        for year, owner, prototype, position, home, expected in (
            (2115, PEACE, "formers", (14, 58), 6, (1, 19, 0, 0)),
            (2119, SPARTANS, "scout-rover", (32, 20), 4, (320, 21, 0, 0)),
            (2122, HIVE, "formers", (1, 1), 1, (1, 25, 0, 8)),
            (2130, MORGAN, "synthmetal-sentinels", (37, 53), 3, (256, 19, -3, 0)),
            (2132, GAIANS, "colony-pod", (19, 67), 0, (0, 23, -3, 0)),
        ):
            before, after = self.states[year - 1], self.states[year]
            prior, current = base_for(before, owner), base_for(after, owner)
            self.assertEqual((prior["project"]["id"], prior["resources"]["minerals"],
                              current["project"]["id"], current["resources"]["minerals"]), expected)
            signature = (owner, prototype, home)
            earlier_types = Counter((unit["owner"], unit["prototype"]) for unit in before["units"])
            later_types = Counter((unit["owner"], unit["prototype"]) for unit in after["units"])
            self.assertEqual(later_types - earlier_types, Counter({(owner, prototype): 1}))
            birth = after["units"][-1]
            self.assertEqual((birth["owner"], birth["prototype"], birth["home_native_slot"]), signature)
            self.assertEqual((birth["x"], birth["y"]), position)

    def test_inventory_reconciles_across_slot_compaction(self):
        before, first, second = (units_by_observed_signature(self.states[year]) for year in (2126, 2127, 2128))
        self.assertEqual(before - first, Counter({(owner, "scout-patrol", -1): 1
                                                for owner in (HIVE, UNIVERSITY, MORGAN, PEACE)}))
        self.assertEqual(first - second, Counter({(BELIEVERS, "scout-patrol", -1): 1}))
        self.assertEqual(first - before, Counter())
        self.assertEqual(second - first, Counter())
        peace = {}
        for year in (2115, 2116, 2126, 2127, 2128):
            unit, = [u for u in self.states[year]["units"] if (u["owner"], u["prototype"]) == (PEACE, "formers")]
            peace[year] = (unit["native_slot"], unit["home_native_slot"], (unit["x"], unit["y"]))
        self.assertEqual([peace[year][1] for year in (2115, 2116)], [6, 3])
        self.assertEqual([peace[year] for year in (2126, 2127, 2128)],
                         [(9, 1, (16, 60)), (5, 1, (16, 60)), (4, 1, (16, 60))])
