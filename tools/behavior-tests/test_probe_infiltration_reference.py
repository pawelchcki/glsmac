from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
PROBE = "unit:player:1:probe-team"
INFILTRATION = 0x1000


class ProbeInfiltrationReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/probe-infiltration.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.initial, self.selected, self.unstacked, self.staged, self.menu, self.files, self.loss, self.final = self.states.values()

    def test_original_faction_bonus_selection_and_legal_unstack_before_placement(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "probe-infiltration-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertRegex(self.record["reference"]["gaian_input_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        self.assertEqual(self.case["input"]["fixture"]["faction_starting_unit_id"], 6)
        self.assertEqual([state["probe_context"]["selected_native_slot"] for state in self.states.values()],
                         [0, 1, 1, 1, 1, 1, -1, 0])
        for state, x, y, spent in ((self.initial, 19, 67, 0), (self.selected, 19, 67, 0), (self.unstacked, 21, 67, 3),
                                   (self.staged, 1, 5, 3), (self.menu, 1, 5, 3), (self.files, 1, 5, 3)):
            probe, = [unit for unit in state["units"] if unit["id"] == PROBE]
            self.assertEqual((probe["native_slot"], probe["owner"], probe["prototype_id"]), (1, "player:1", 6))
            self.assertEqual((probe["x"], probe["y"], probe["movement_spent_thirds"], probe["damage"]), (x, y, spent, 0))
            self.assertEqual(state["probe_context"]["probe"], {"native_morale": 1, "visibility_mask": 0,
                             "probe_action": 0, "probe_sabotage": 0, "home_native_slot": -1})
        open_tile = self.unstacked["probe_context"]["tiles"][1]
        stationed = self.staged["probe_context"]["tiles"][2]
        self.assertEqual((open_tile["x"], open_tile["y"], open_tile["vehicle_present"], open_tile["base_present"]),
                         (21, 67, True, False))
        self.assertFalse(self.staged["probe_context"]["tiles"][1]["vehicle_present"])
        self.assertEqual((stationed["x"], stationed["y"], stationed["territory_owner"], stationed["occupant"],
                          stationed["vehicle_present"], stationed["base_present"], stationed["visible_mask"] & 2),
                         (1, 5, 2, 1, True, False, 0))

    def test_real_mission_menu_report_and_loss_controls(self):
        menu, files, loss = [state["probe_ui"] for state in (self.menu, self.files, self.loss)]
        for ui, phase in zip((menu, files, loss), ("mission", "intelligence", "loss"), strict=True):
            self.assertEqual((ui["view"], ui["space"], ui["size"]), (phase, "viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(menu["caption"]["label"], "OPERATIONS DIRECTOR")
        self.assertEqual(menu["caption"]["bounds"], [428, 194, 592, 204])
        self.assertEqual(menu["network"]["label"], "LINKED TO THE HIVE NETWORK")
        self.assertEqual([row["label"] for row in menu["choices"]], [
            "INFILTRATE DATALINKS", "PROCURE RESEARCH DATA", "ACTIVATE SABOTAGE VIRUS", "DRAIN ENERGY RESERVES",
            "INCITE DRONE RIOTS", "ASSASSINATE PROMINENT RESEARCHERS",
        ])
        for i, row in enumerate(menu["choices"]):
            top = 348 + 22 * i
            self.assertEqual((row["bounds"], row["selected"]), ([183, top, 838, top + 20], i == 0))
        self.assertEqual([(button["label"], button["bounds"]) for button in menu["controls"]],
                         [("OK", [184, 488, 508, 508]), ("CANCEL", [514, 488, 838, 508])])
        self.assertEqual(files["caption"], {"text": "GAIAN INTELLIGENCE FILES", "bounds": [423, 13, 601, 24]})
        self.assertEqual(files["leader"]["text"], "CHAIRMAN YANG OF THE HIVE")
        self.assertEqual(files["headquarters"]["text"], "THE HIVE")
        self.assertEqual(files["base_row"]["bounds"], [789, 599, 836, 608])
        self.assertEqual(files["technology_row"]["text"], "DOCTRINE: LOYALTY (*)")
        self.assertEqual(files["energy"], {"text": "10", "bounds": [503, 149, 516, 158]})
        self.assertEqual([(button["label"], button["bounds"]) for button in files["controls"]],
                         [("DATALINKS", [265, 510, 511, 530]), ("CLOSE", [513, 510, 759, 530])])
        self.assertEqual((loss["success"]["label"], loss["loss"]["label"]), ("MISSION SUCCESS", "TEAM LOST"))
        self.assertEqual(loss["controls"], [{"label": "OK", "bounds": [182, 422, 840, 442],
                                              "glyph_bounds": [501, 426, 520, 438]}])
        self.assertEqual(self.final["probe_ui"]["view"], "map")

    def test_report_visibility_costs_roster_and_persistent_directed_infiltration(self):
        starting_ids = {unit["id"] for unit in self.initial["units"]}
        self.assertEqual(len(starting_ids), 8)
        self.assertEqual(self.initial["research"]["player:1"]["owned_tech_ids"], [6])
        self.assertEqual(self.initial["research"]["player:2"]["owned_tech_ids"], [43])
        for index, state in enumerate(self.states.values()):
            self.assertEqual((state["turn"], state["map"]), (1, {"width": 40, "height": 80}))
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            self.assertEqual([player["id"] for player in state["players"] if player["is_human"]], ["player:1"])
            self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
            self.assertEqual(state["bases"], self.initial["bases"])
            self.assertEqual(state["research"], self.initial["research"])
            self.assertEqual({unit["id"] for unit in state["units"]}, starting_ids - {PROBE} if index >= 6 else starting_ids)
            relations = deepcopy(self.initial["diplomacy"]["relationships"])
            self.assertEqual([relations["player:1"]["energy"], relations["player:2"]["energy"]], [11, 10])
            if index >= 5:
                relations["player:1"]["status"][2] = INFILTRATION
            self.assertEqual(state["diplomacy"]["relationships"], relations)
        self.assertEqual((self.files["units"][1]["id"], self.loss["units"][1]["id"]), (PROBE, "unit:player:2:scout-patrol"))
        self.assertIsNone(self.final["probe_context"]["probe"])
        self.assertFalse(self.final["probe_context"]["tiles"][2]["vehicle_present"])
        self.assertEqual((self.final["diplomacy"]["modal"], self.final["diplomacy"]["session"]), (0, 0))

    def test_original_infiltration_write_and_probe_removal_are_ordered(self):
        outcome = self.final["probe_mission"]
        self.assertEqual((outcome["mission"], outcome["target_base"], outcome["lost_unit"]),
                         ("infiltrate-datalinks", "base:player:2:1:3:0", PROBE))
        events = outcome["events"]
        self.assertEqual([event["kind"] for event in events],
                         ["probe", "infiltration-status-write", "intelligence-report", "vehicle-remove"])
        self.assertTrue(all((event["turn"], event["active"], event["unit_count"]) == (1, 1, 8) for event in events))
        entry, write, report, removal = events
        unit = {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6, "mission_id": 0}
        self.assertEqual((entry["unit"], entry["target_base"], entry["target_vehicle"], entry["toggle"], entry["pair_status"]),
                         (unit, 1, -1, 1, [0, 0]))
        self.assertEqual((write["direction"], write["pair_status"]), ([1, 2], [INFILTRATION, 0]))
        self.assertEqual((report["peer"], report["pair_status"]), (2, [INFILTRATION, 0]))
        self.assertEqual((removal["unit"], removal["pair_status"]), (unit, [INFILTRATION, 0]))
