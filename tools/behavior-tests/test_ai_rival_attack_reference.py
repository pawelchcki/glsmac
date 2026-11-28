from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
FACTIONS = {f"player:{slot}" for slot in range(1, 8)}
HUMAN, HIVE = "player:1", "player:2"


def by_owner(state):
    return {unit["owner"]: unit for unit in state["units"]}


class AIRivalAttackReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/ai-rival-attack.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-rival-attack.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.held, self.prepared, self.promoted, self.milestone, self.gallery, self.settled = self.states.values()
        self.events = self.settled["ai_attack"]["round_events"]

    def test_repeated_original_baseline_and_staged_adjacent_encounter(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "ai-rival-attack-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        natural, staged = [by_owner(state) for state in (self.held, self.prepared)]
        for owner, old_xy, new_xy, damage, order in (
            (HUMAN, (19, 67), (2, 6), 6, 2),
            (HIVE, (1, 3), (1, 5), 0, 0),
        ):
            row = natural[owner]
            self.assertEqual((row["x"], row["y"], row["damage"], row["native_morale"]), (*old_xy, 0, 1))
            row = staged[owner]
            self.assertEqual((row["x"], row["y"], row["damage"], row["order_code"]), (*new_xy, damage, order))
            self.assertEqual(row["prototype_id"], 2)
        for owner in FACTIONS - {HUMAN, HIVE}:
            self.assertEqual(natural[owner], staged[owner])
        self.assertEqual(self.held["bases"], self.prepared["bases"])
        self.assertEqual(self.held["research"], self.prepared["research"])
        for row in self.prepared["encounter"]["relations"]:
            self.assertEqual(row["flags"] & 24, 24)
        tiles = self.prepared["encounter"]["tiles"]
        self.assertEqual([(tile["territory_owner"], tile["occupant"], tile["visible_mask"] & 4, tile["items"] & 3)
                          for tile in tiles], [(2, 2, 4, 2), (2, 1, 4, 2)])

    def test_exact_hive_turn_evaluation_execution_and_removal_calls(self):
        self.assertEqual(len(self.events), 14)
        self.assertEqual([row["kind"] for row in self.events[:8]], [
            "enemy-turn", "battle-fight", "battle-compute", "battle-compute", "battle-fight", "battle-compute",
            "battle-compute", "vehicle-remove",
        ])
        self.assertEqual([(row["faction"], row["active"], row["turn"], row["unit_count"])
                          for row in self.events if row["kind"] == "enemy-turn"],
                         [(2, 2, 1, 7)] + [(slot, slot, 1, 6) for slot in range(3, 8)] + [(0, 0, 2, 6)])
        for i, option, order in ((1, 0, 24), (4, 1, 88)):
            event = self.events[i]
            self.assertEqual((event["turn"], event["active"], event["option"], event["offset"], event["table_offset"]),
                             (1, 2, option, 2, 0))
            self.assertEqual(event["target"], [2, 6])
            self.assertEqual(event["attacker"], {"slot": 1, "owner": 2, "x": 1, "y": 5, "damage": 0,
                                                 "order": order, "prototype_id": 2, "morale": 1})
        for i in (2, 3, 5, 6):
            event = self.events[i]
            self.assertEqual(event["defender"], {"slot": 0, "owner": 1, "x": 2, "y": 6, "damage": 6,
                                                 "order": 2, "prototype_id": 2, "morale": 1})
            self.assertEqual((event["active"], event["combat_type"], event["base_count"], event["unit_count"]),
                             (2, 0, 7, 7))
        killed = self.events[7]["unit"]
        self.assertEqual((killed["slot"], killed["owner"], killed["damage"], killed["x"], killed["y"]), (1, 2, 10, -2, -2))

    def test_damage_survivor_promotion_and_other_factions_accounted_for(self):
        self.assertEqual([state["turn"] for state in self.states.values()], [1, 1, 1, 1, 1, 2])
        self.assertEqual([len(state["units"]) for state in self.states.values()], [7, 7, 7, 6, 6, 6])
        initial_bases = {base["id"] for base in self.held["bases"]}
        for state in self.states.values():
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual({player["id"] for player in state["players"]}, FACTIONS)
            self.assertEqual([player["id"] for player in state["players"] if player["is_human"]], [HUMAN])
            self.assertEqual(set(state["research"]), FACTIONS)
            self.assertEqual({base["id"] for base in state["bases"]}, initial_bases)
            expected = FACTIONS if state in (self.held, self.prepared, self.promoted) else FACTIONS - {HIVE}
            self.assertEqual(set(by_owner(state)), expected)
        self.assertEqual(by_owner(self.promoted)[HIVE]["damage"], 10)
        for state in (self.promoted, self.milestone, self.gallery, self.settled):
            defender = by_owner(state)[HUMAN]
            self.assertEqual((defender["x"], defender["y"], defender["damage"], defender["native_morale"]), (2, 6, 9, 2))
        self.assertEqual(self.promoted["units"][1]["owner"], HIVE)
        self.assertEqual(self.settled["units"][1]["owner"], "player:3")
        self.assertEqual([(unit["owner"], unit["x"], unit["y"]) for unit in self.settled["units"][1:]], [
            ("player:3", 14, 8), ("player:4", 39, 53), ("player:5", 35, 19), ("player:6", 11, 13), ("player:7", 16, 60),
        ])

    def test_live_original_notice_locations_and_confirmations(self):
        for state, label, bounds in (
            (self.promoted, "OK", [182, 422, 840, 442]),
            (self.milestone, "BACK", [824, 748, 1024, 767]),
            (self.gallery, "CLOSE", [824, 748, 1024, 767]),
        ):
            notice = state["combat_notice"]
            self.assertEqual(notice["space"], "viewport-pixels-top-left")
            self.assertEqual(notice["size"], [1024, 768])
            self.assertEqual(notice["control"], {"label": label, "bounds": bounds})
        promoted = self.promoted["combat_notice"]
        self.assertEqual((promoted["title"], promoted["status"]), ("SECURITY CHIEF", "GREEN"))
        self.assertEqual(promoted["title_bounds"], [454, 266, 569, 276])
        self.assertEqual(promoted["status_bounds"], [389, 307, 567, 325])
        milestone = self.milestone["combat_notice"]
        self.assertEqual((milestone["title"], milestone["winner"], milestone["opponent"]),
                         ("FIRST PLANETARY BATTLE", "LADY DEIRDRE", "CHAIRMAN YANG"))
        self.assertEqual(milestone["title_bounds"], [257, 132, 739, 143])
        self.assertNotIn("combat_notice", self.settled)
