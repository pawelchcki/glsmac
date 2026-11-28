from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
HIVE, UNIVERSITY, PEACE = "player:2", "player:3", "player:7"


def pods(state):
    return {unit["owner"]: unit for unit in state["units"] if unit["prototype_id"] == 0}


class AIRivalPodsReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/ai-rival-pods.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-pods.json")
        outputs = validate_observations(self.record, suite)
        self.case, = suite["cases"]
        points = validate_reference_output(outputs[self.case["id"]], self.case["input"])
        self.states = {2100 + point["state"]["turn"]: point["state"] for point in points}

    def test_repeated_map_loader_readback_matches_declared_resource_tiles(self):
        reference = self.record["reference"]
        self.assertEqual(reference["profile"], "ai-rival-pods-v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-expansion-stock.json")
        self.assertNotEqual(reference["map_sha256"], prior["reference"]["map_sha256"])
        initial = self.states[2101]
        sites = self.case["input"]["fixture"]["mineral_resource_sites"]
        self.assertEqual(sorted([base["x"], base["y"]] for base in initial["bases"]), sites)
        self.assertEqual(initial["initial_tile_census"], {
            "map_tiles": 1600, "rainy_tiles": 0, "farm_tiles": 1600,
            "nutrient_resource_tiles": 1593, "mineral_resource_tiles": 7,
            "mineral_sites_xy": sites,
        })

    def test_all_factions_and_base_records_remain_accounted_for(self):
        self.assertEqual(list(self.states), [2101, 2108, 2109, 2110, 2111, 2112, 2113, 2114])
        self.assertEqual([len(state["units"]) for state in self.states.values()], [7, 9, 11, 13, 13, 14, 15, 15])
        initial = self.states[2101]
        keys = ("id", "owner", "x", "y", "native_slot")
        bases = [tuple(base[key] for key in keys) for base in initial["bases"]]
        for state in self.states.values():
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            self.assertEqual(set(state["research"]), OWNERS)
            self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
            self.assertEqual([tuple(base[key] for key in keys) for base in state["bases"]], bases)
            self.assertEqual([unit["native_slot"] for unit in state["units"]], list(range(len(state["units"]))))
            pod_count = sum(unit["prototype_id"] == 0 for unit in state["units"])
            self.assertEqual(pod_count, len(pods(state)))

    def test_three_rival_pods_appear_with_their_original_home_production(self):
        self.assertEqual(pods(self.states[2108]), {})
        self.assertEqual(set(pods(self.states[2109])), {HIVE})
        self.assertEqual(set(pods(self.states[2110])), {HIVE, UNIVERSITY, PEACE})
        for year, owner, vehicle_slot, home_slot, earlier_minerals, project in (
            (2109, HIVE, 9, 1, 26, "colony-pod"),
            (2110, UNIVERSITY, 11, 2, 29, "scout-patrol"),
            (2110, PEACE, 12, 6, 29, "scout-patrol"),
        ):
            earlier, later = self.states[year - 1], self.states[year]
            prior_home = earlier["bases"][home_slot]
            home = later["bases"][home_slot]
            unit = pods(later)[owner]
            self.assertEqual(unit["prototype"], "colony-pod")
            self.assertEqual(unit["native_slot"], vehicle_slot)
            self.assertEqual(unit["home_native_slot"], home_slot)
            self.assertEqual(unit["home_base"], home["id"])
            self.assertEqual(prior_home["owner"], owner)
            self.assertEqual(prior_home["project"], {"id": 0, "name": "colony-pod"})
            self.assertEqual(prior_home["resources"]["minerals"], earlier_minerals)
            self.assertEqual(home["resources"]["minerals"], 2)
            self.assertEqual(home["project"]["name"], project)
            self.assertEqual((prior_home["population"], home["population"]), (2, 1))

    def test_each_pod_route_keeps_a_home_and_native_slot(self):
        for owner, first_year, native_slot, home_slot, route in (
            (HIVE, 2109, 9, 1, [(1, 5), (1, 7), (1, 9), (1, 11), (1, 13), (1, 15)]),
            (UNIVERSITY, 2110, 11, 2, [(12, 10), (12, 12), (12, 14), (12, 16), (12, 18)]),
            (PEACE, 2110, 12, 6, [(14, 62), (14, 64), (12, 64), (10, 64), (8, 64)]),
        ):
            actual = []
            for year in range(first_year, 2115):
                unit = pods(self.states[year])[owner]
                self.assertEqual((unit["native_slot"], unit["home_native_slot"]), (native_slot, home_slot))
                self.assertEqual((unit["order_code"], unit["movement_spent_thirds"], unit["damage"]), (0, 3, 0))
                actual.append((unit["x"], unit["y"]))
            self.assertEqual(actual, route)
