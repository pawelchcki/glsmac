from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
HIVE = "player:2"
POD = "unit:player:2:colony-pod"
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class AIRivalFoundingReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/ai-rival-founding.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-founding.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = [point["state"] for point in points]
        self.initial, self.second, self.before, self.after = self.states

    def test_two_independent_runs_on_declared_coastal_and_faction_inputs(self):
        metadata = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(metadata["profile"], "ai-rival-founding-v1")
        self.assertEqual(metadata["executable_sha256"], EXECUTABLE_SHA256)
        self.assertRegex(metadata["hive_input_sha256"], r"^[a-f0-9]{64}$")
        flat = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-pods.json")
        self.assertNotEqual(metadata["map_sha256"], flat["reference"]["map_sha256"])
        self.assertEqual(self.case["input"]["fixture"]["source_bonus"], {"faction": "HIVE", "starting_unit_id": 0})
        self.assertEqual(self.initial["terrain_census"], {
            "map_tiles": 1600, "altitude_counts": [[2, 240], [3, 820], [4, 237], [5, 183], [6, 120]],
            "rainfall_counts": [[0, 948], [1, 461], [2, 191]],
            "region_counts": [[1, 1326], [63, 34], [65, 234], [127, 6]],
            "farm_tiles": 1360, "nutrient_resource_tiles": 1355, "mineral_resource_tiles": 5,
        })

    def test_every_faction_and_actor_matches_through_vehicle_slot_compaction(self):
        self.assertEqual([state["turn"] for state in self.states], [1, 2, 3, 4])
        self.assertEqual([len(state["bases"]) for state in self.states], [7, 7, 7, 8])
        self.assertEqual([len(state["units"]) for state in self.states], [8, 8, 8, 7])
        base_ids = {base["id"] for base in self.initial["bases"]}
        vehicle_ids = {unit["id"] for unit in self.initial["units"]}
        human_id = "unit:player:1:scout-patrol"
        for state in self.states:
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            self.assertEqual([player["id"] for player in state["players"] if player["is_human"]], ["player:1"])
            self.assertEqual(set(state["research"]), OWNERS)
            self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
            self.assertEqual({base["owner"] for base in state["bases"]}, OWNERS)
            self.assertEqual([unit["native_slot"] for unit in state["units"]], list(range(len(state["units"]))))
            human, = [unit for unit in state["units"] if unit["id"] == human_id]
            self.assertEqual((human["x"], human["y"]), (13, 53))
            self.assertEqual({base["id"] for base in state["bases"]} - base_ids,
                             {"base:player:2:8:68:0"} if state is self.after else set())
            self.assertEqual({unit["id"] for unit in state["units"]},
                             vehicle_ids - {POD} if state is self.after else vehicle_ids)
        self.assertEqual([state["units"][2]["id"] for state in (self.before, self.after)],
                         [POD, "unit:player:3:scout-patrol"])

    def test_pod_route_and_same_tile_city_use_verified_native_locations(self):
        route = [(4, 68), (6, 68), (8, 68)]
        for state, (x, y), order in zip(self.states[:3], route, [0, 24, 0], strict=True):
            pod, = [unit for unit in state["units"] if unit["id"] == POD]
            self.assertEqual((pod["owner"], pod["prototype_id"], pod["native_slot"]), (HIVE, 0, 2))
            self.assertEqual((pod["x"], pod["y"], pod["order_code"]), (x, y, order))
            self.assertEqual((pod["home_base"], pod["home_native_slot"], pod["damage"]), (None, -1, 0))
            tile, = [row for row in state["route_tiles"]["tiles"] if (row["x"], row["y"]) == (x, y)]
            self.assertEqual((tile["region"], tile["territory_owner"], tile["occupant"], tile["items"] & 2),
                             (1, 2, 2, 2))
        before, after = [state["route_tiles"]["tiles"][-1] for state in (self.before, self.after)]
        self.assertEqual((before["items"] & 3, after["items"] & 3), (2, 1))
        self.assertEqual([row["climate"] for row in self.initial["route_tiles"]["tiles"]], [96, 104, 112])
        event = self.after["founding"]
        self.assertEqual(event["consumed_unit"], POD)
        hive_bases = [base for base in self.after["bases"] if base["owner"] == HIVE]
        previous, new_city = hive_bases
        self.assertEqual((previous["x"], previous["y"], previous["native_slot"]), (4, 68, 1))
        self.assertEqual(previous["resources"], {"minerals": 8, "nutrients": 21})
        self.assertEqual(previous["project"], {"id": 0, "name": "colony-pod"})
        self.assertEqual((new_city["id"], new_city["x"], new_city["y"], new_city["native_slot"]),
                         (event["base"], 8, 68, 7))
        self.assertEqual((new_city["name"], new_city["population"], new_city["project"]),
                         ("Proletarian Knot", 1, {"id": 2, "name": "scout-patrol"}))
        self.assertEqual(new_city["resources"], {"minerals": 10, "nutrients": 0})

    def test_hardware_evidence_links_creation_and_consumption_to_rival_turn(self):
        events = self.after["founding"]["round_events"]
        calls = [(entry["faction"], entry["active"], entry["turn"])
                 for entry in events if entry["kind"] == "enemy-turn"]
        self.assertEqual(calls, [(slot, slot, 3) for slot in range(2, 8)] + [(0, 0, 4)])
        expected = ["enemy-turn", "colony-build", "base-create", "vehicle-remove", "enemy-turn"]
        self.assertEqual([event["kind"] for event in events[:5]], expected)
        self.assertEqual([(event["base_count"], event["unit_count"]) for event in events[:5]],
                         [(7, 8), (7, 8), (7, 8), (8, 8), (8, 7)])
        for kind in ("colony-build", "base-create", "vehicle-remove"):
            event, = [entry for entry in events if entry["kind"] == kind]
            self.assertEqual((event["turn"], event["active"], event["owner"], event["x"], event["y"]),
                             (3, 2, 2, 8, 68))
        gone, = [entry for entry in events if entry["kind"] == "vehicle-remove"]
        self.assertEqual((gone["slot"], gone["prototype_id"], gone["home_native_slot"]), (2, 0, -1))
