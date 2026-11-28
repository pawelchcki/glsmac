from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
HIVE = "base:player:2:1:3:0"
PROBE = "unit:player:1:probe-team"


class ProbeSabotageReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/probe-sabotage.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-sabotage.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.menu, self.final = next(iter(self.states.values())), self.states["resolved"]

    def test_repeat_binding_and_frozen_probe_encounter(self):
        self.assertEqual(self.record["repeat"], 2)
        metadata = self.record["reference"]
        self.assertEqual(metadata["profile"], "probe-sabotage-hq-denial-v1")
        self.assertEqual(metadata["executable_sha256"], EXECUTABLE_SHA256)
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json")
        for key in ("gaian_input_sha256", "map_sha256"):
            self.assertEqual(metadata[key], prior["reference"][key])
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        self.assertEqual({key: value for key, value in self.menu.items() if key != "sabotage_bases"},
                         prior["observations"][0]["output"]["checkpoints"][4]["state"])

    def test_measured_scope_target_and_security_choices(self):
        choices = (
            ("select-sabotage", 2, "ACTIVATE SABOTAGE VIRUS", [183, 392, 838, 412]),
            ("specific-target", 1, "HAVE A SPECIFIC TARGET IN MIND", [183, 442, 838, 462]),
            ("select-production", 1, "SCOUT PATROL (PRODUCTION)", [182, 362, 839, 382]),
            ("select-proceed", 1, "PROCEED TO VIRAL ACTIVATION", [183, 442, 838, 462]),
        )
        actions = {act["id"]: act["args"] for act in self.case["input"]["actions"] if "args" in act}
        for identity, selection, label, bounds in choices:
            ui = self.states[identity]["probe_ui"]
            self.assertEqual((ui["space"], ui["size"]), ("viewport-pixels-top-left", [1024, 768]))
            self.assertEqual([i for i, row in enumerate(ui["choices"]) if row["selected"]], [selection])
            selected = ui["choices"][selection]
            self.assertEqual((selected["label"], selected["bounds"]), (label, bounds))
            x, y = actions[identity]["click"]
            left, top, right, bottom = bounds
            self.assertTrue(left <= x < right and top <= y < bottom)
        scope = self.states["scope-menu"]["probe_ui"]
        target = self.states["target-menu"]["probe_ui"]
        security = self.states["hq-security-warning"]["probe_ui"]
        for ui in (scope, target, security):
            self.assertTrue(ui["choices"][0]["selected"])
        self.assertEqual([row["percentages"] for row in scope["choices"]], [[100, 50], [50, 0]])
        self.assertEqual([row["label"] for row in target["choices"]],
                         ["PERIMETER DEFENSE", "SCOUT PATROL (PRODUCTION)", "ATTEMPT TO ABORT MISSION"])
        self.assertEqual((security["choices"][1]["percentages"], security["choices"][1]["minus_glyph"]),
                         ([0, -50], [543, 453, 548, 455]))
        self.assertEqual(scope["controls"][0]["bounds"], [183, 472, 838, 492])
        self.assertEqual(target["controls"][0]["bounds"], [182, 414, 839, 434])
        self.assertEqual(security["controls"][0]["bounds"], [183, 472, 838, 492])
        self.assertIn("HIVE HEADQUARTERS", [line["label"] for line in security["messages"]])

    def test_compromise_display_precedes_actual_unit_removal(self):
        expected = [0, 0, 2, 2, 10, 10, 10, 10, 10]
        for rank, state in enumerate(list(self.states.values())[:-1]):
            self.assertEqual(state["units"], self.menu["units"])
            self.assertEqual(state["probe_context"]["probe"]["probe_action"], expected[rank])
            self.assertEqual(state["probe_context"]["selected_native_slot"], 1)
        report = self.states["team-compromised"]["probe_ui"]
        self.assertEqual([line["label"] for line in report["messages"]],
                         ["PROBE TEAM HAS BEEN COMPROMISED", "ELIMINATED"])
        self.assertEqual(report["controls"][0]["label"], "OK")
        self.assertEqual(report["controls"][0]["bounds"], [182, 422, 840, 442])
        self.assertTrue(self.states["team-compromised"]["probe_context"]["tiles"][2]["vehicle_present"])
        units = deepcopy(self.menu["units"])
        self.assertEqual(units.pop(1)["id"], PROBE)
        for slot, unit in enumerate(units):
            unit["native_slot"] = slot
        self.assertEqual(self.final["units"], units)
        self.assertEqual(self.final["probe_context"]["selected_native_slot"], 0)
        self.assertIsNone(self.final["probe_context"]["probe"])
        self.assertFalse(self.final["probe_context"]["tiles"][2]["vehicle_present"])

    def test_production_and_all_player_state_remain_intact(self):
        self.assertEqual((self.menu["turn"], self.menu["map"]), (1, {"width": 40, "height": 80}))
        self.assertEqual({player["id"] for player in self.menu["players"]}, OWNERS)
        self.assertEqual({unit["owner"] for unit in self.final["units"]}, OWNERS)
        self.assertEqual({base["owner"] for base in self.menu["bases"]}, OWNERS)
        hive = next(base for base in self.menu["bases"] if base["id"] == HIVE)
        self.assertEqual(hive["resources"]["minerals"], 5)
        self.assertEqual(hive["project"]["name"], "scout-patrol")
        baseline = self.menu["diplomacy"]["relationships"]
        self.assertEqual([row["energy"] for row in baseline.values()], [11, 10, 10, 110, 10, 10, 10])
        self.assertEqual([baseline["player:1"]["status"][2], baseline["player:2"]["status"][1]], [0, 0])
        for state in self.states.values():
            for name in ("turn", "map", "players", "bases", "research", "sabotage_bases"):
                self.assertEqual(state[name], self.menu[name])
            self.assertEqual(state["diplomacy"]["relationships"], baseline)

    def test_native_probe_entry_and_removal_without_mineral_writes(self):
        result = self.final["probe_mission"]
        self.assertEqual((result["mission"], result["target_base"], result["target_project"], result["outcome"],
                          result["lost_unit"]),
                         ("targeted-production-sabotage", HIVE, "scout-patrol", "team-compromised", PROBE))
        entry, removal = result["events"]
        self.assertEqual([entry["kind"], removal["kind"]], ["probe", "vehicle-remove"])
        self.assertEqual((entry["target_base"], entry["target_vehicle"], entry["toggle"]), (1, -1, 1))
        hive = self.menu["sabotage_bases"]["bases"][1]
        self.assertEqual(hive["id"], HIVE)
        self.assertEqual((hive["minerals"], hive["mineral_mirror"], hive["facility_ids"]), (5, 5, [1, 4]))
        self.assertEqual(entry["stocks"], [5, 5])
        self.assertEqual(removal["stocks"], entry["stocks"])
        self.assertEqual(removal["unit"], {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6,
                                           "mission_id": 10, "sabotage_target_id": 0})
