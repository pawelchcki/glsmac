from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
PROBE = "unit:player:1:probe-team"


class ProbeDrainEnergyReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/probe-drain-energy.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-drain-energy.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.menu, self.selected, self.loot, self.loss, self.final = self.states.values()

    def test_repeat_binding_and_frozen_infiltration_menu_match(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "probe-drain-energy-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        preceding = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json")
        for key in ("gaian_input_sha256", "map_sha256"):
            self.assertEqual(self.record["reference"][key], preceding["reference"][key])
        prior = preceding["observations"][0]["output"]["checkpoints"][4]["state"]
        self.assertEqual({key: value for key, value in self.menu.items() if key != "base_state_flags"}, prior)

    def test_actual_choice_and_5_energy_report_controls(self):
        rows = self.menu["probe_ui"]["choices"]
        self.assertEqual(len(rows), 6)
        self.assertTrue(rows[0]["selected"])
        self.assertFalse(rows[3]["selected"])
        picked = self.selected["probe_ui"]
        self.assertEqual((picked["view"], picked["selected"], picked["space"], picked["size"]),
                         ("selected", 3, "viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(picked["mission"], {"label": "DRAIN ENERGY RESERVES", "bounds": [183, 414, 838, 434]})
        self.assertEqual(picked["controls"], self.menu["probe_ui"]["controls"])
        x, y = self.case["input"]["actions"][1]["args"]["click"]
        left, top, right, bottom = picked["mission"]["bounds"]
        self.assertTrue(left <= x < right and top <= y < bottom)
        loot, loss = self.loot["probe_ui"], self.loss["probe_ui"]
        self.assertEqual((loot["view"], loot["caption"]["label"], loot["energy_drained"], loot["target"]["label"]),
                         ("transfer", "OPERATIONS DIRECTOR", 5, "HIVE ENERGY GRID"))
        self.assertEqual(loot["transfer_bounds"], [389, 293, 835, 308])
        self.assertEqual(loot["target"]["bounds"], [389, 313, 507, 328])
        self.assertEqual((loss["success"]["label"], loss["loss"]["label"]), ("MISSION SUCCESS", "TEAM LOST"))
        expected = [{"label": "OK", "bounds": [182, 422, 840, 442], "glyph_bounds": [501, 426, 520, 438]}]
        self.assertEqual(loot["controls"], expected)
        self.assertEqual(loss["controls"], expected)
        self.assertEqual(self.final["probe_ui"]["view"], "map")

    def test_both_credit_counters_and_all_seven_factions(self):
        initial_units = {unit["id"] for unit in self.menu["units"]}
        self.assertEqual(len(initial_units), 8)
        for index, state in enumerate(self.states.values()):
            self.assertEqual((state["turn"], state["map"]), (1, {"width": 40, "height": 80}))
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
            self.assertEqual({base["owner"] for base in state["bases"]}, OWNERS)
            self.assertEqual(state["bases"], self.menu["bases"])
            self.assertEqual(state["research"], self.menu["research"])
            self.assertEqual([base["state_flags"] for base in state["base_state_flags"]["bases"]], [0x7000] + [0] * 6)
            self.assertEqual({unit["id"] for unit in state["units"]}, initial_units - {PROBE} if index >= 3 else initial_units)
            rows = deepcopy(self.menu["diplomacy"]["relationships"])
            self.assertEqual([row["energy"] for row in rows.values()], [11, 10, 10, 110, 10, 10, 10])
            self.assertEqual([rows["player:1"]["status"][2], rows["player:2"]["status"][1]], [0, 0])
            if index >= 2:
                rows["player:1"]["energy"] = 16
                rows["player:2"]["energy"] = 5
            self.assertEqual(state["diplomacy"]["relationships"], rows)
        self.assertEqual(self.selected["probe_context"]["probe"]["probe_action"], 0)
        self.assertEqual(self.loot["probe_context"]["probe"]["probe_action"], 3)
        self.assertEqual((self.loot["units"][1]["id"], self.loss["units"][1]["id"]), (PROBE, "unit:player:2:scout-patrol"))
        self.assertIsNone(self.final["probe_context"]["probe"])
        self.assertEqual(self.final["probe_context"]["selected_native_slot"], 0)
        self.assertFalse(self.final["probe_context"]["tiles"][2]["vehicle_present"])

    def test_native_base_target_debit_credit_and_team_removal(self):
        result = self.final["probe_mission"]
        self.assertEqual((result["mission"], result["target_base"], result["energy_drained"], result["lost_unit"]),
                         ("drain-energy-reserves", "base:player:2:1:3:0", 5, PROBE))
        entry, debit, credit, removal = result["events"]
        self.assertEqual([(event["kind"], event["energy"]) for event in result["events"]], [
            ("probe", [11, 10]), ("energy-write", [11, 5]), ("energy-write", [16, 5]), ("vehicle-remove", [16, 5]),
        ])
        self.assertTrue(all((event["turn"], event["active"], event["unit_count"]) == (1, 1, 8)
                            for event in result["events"]))
        self.assertEqual((entry["target_base"], entry["target_vehicle"], entry["toggle"], entry["unit"]["mission_id"]),
                         (1, -1, 1, 0))
        self.assertEqual((debit["owner"], credit["owner"]), (2, 1))
        self.assertEqual(removal["unit"], {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6, "mission_id": 3})
