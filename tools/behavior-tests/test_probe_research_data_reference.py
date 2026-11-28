from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
PROBE = "unit:player:1:probe-team"


class ProbeResearchDataReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/probe-research-data.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-research-data.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.menu, self.selected, self.extraction, self.acquisition, self.loss, self.final = self.states.values()

    def test_repeat_binding_and_frozen_infiltration_menu_match(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "probe-research-data-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        preceding = read_json(DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json")
        for key in ("gaian_input_sha256", "map_sha256"):
            self.assertEqual(self.record["reference"][key], preceding["reference"][key])
        prior = preceding["observations"][0]["output"]["checkpoints"][4]["state"]
        self.assertEqual({key: value for key, value in self.menu.items()
                          if key not in ("base_state_flags", "research_data")}, prior)

    def test_measured_selection_and_three_acknowledgments(self):
        rows = self.menu["probe_ui"]["choices"]
        self.assertEqual([index for index, row in enumerate(rows) if row["selected"]], [0])
        self.assertEqual(len(rows), 6)
        selected = self.selected["probe_ui"]
        self.assertEqual((selected["view"], selected["selected"], selected["space"], selected["size"]),
                         ("selected", 1, "viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(selected["mission"], {"label": "PROCURE RESEARCH DATA", "bounds": [183, 370, 838, 390]})
        self.assertEqual(selected["controls"], self.menu["probe_ui"]["controls"])
        x, y = self.case["input"]["actions"][1]["args"]["click"]
        left, top, right, bottom = selected["mission"]["bounds"]
        self.assertTrue(left <= x < right and top <= y < bottom)

        files, acquired, loss = (state["probe_ui"] for state in (self.extraction, self.acquisition, self.loss))
        self.assertEqual((files["caption"]["label"], files["extraction"]["label"], files["technology"]["label"]),
                         ("OPERATIONS DIRECTOR", "HIVE FILES", "DOCTRINE: LOYALTY"))
        self.assertEqual(files["extraction"]["bounds"], [389, 293, 801, 308])
        self.assertEqual(files["technology"]["bounds"], [389, 313, 507, 328])
        self.assertEqual((acquired["title"], acquired["technology"]),
                         ("WE HAVE ACQUIRED TECHNOLOGY", "DOCTRINE: LOYALTY"))
        self.assertEqual(acquired["title_bounds"], [382, 104, 637, 117])
        self.assertEqual(acquired["technology_bounds"], [386, 136, 641, 175])
        self.assertEqual(acquired["ok"], {"label": "OK", "bounds": [252, 649, 772, 669],
                                         "glyph_bounds": [502, 654, 521, 664]})
        self.assertEqual((loss["success"]["label"], loss["loss"]["label"]), ("MISSION SUCCESS", "TEAM LOST"))
        ok = [{"label": "OK", "bounds": [182, 422, 840, 442], "glyph_bounds": [501, 426, 520, 438]}]
        self.assertEqual(files["controls"], ok)
        self.assertEqual(loss["controls"], ok)
        self.assertEqual(self.final["probe_ui"]["view"], "map")

    def test_acquisition_preserves_hive_ownership_and_guards_all_players(self):
        initial = self.menu
        initial_units = {unit["id"] for unit in initial["units"]}
        self.assertEqual(len(initial_units), 8)
        self.assertEqual([initial["research"][f"player:{owner}"]["owned_tech_ids"]
                          for owner in range(1, 8)], [[6], [43], [2], [1], [5], [4], [0]])
        relationships = initial["diplomacy"]["relationships"]
        self.assertEqual([relationships[f"player:{owner}"]["energy"] for owner in range(1, 8)],
                         [11, 10, 10, 110, 10, 10, 10])
        self.assertEqual([relationships["player:1"]["status"][2], relationships["player:2"]["status"][1]], [0, 0])
        for index, state in enumerate(self.states.values()):
            self.assertEqual((state["turn"], state["map"]), (1, {"width": 40, "height": 80}))
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
            self.assertEqual({base["owner"] for base in state["bases"]}, OWNERS)
            self.assertEqual(state["bases"], initial["bases"])
            self.assertEqual(state["diplomacy"]["relationships"], relationships)
            ownership = deepcopy(initial["research"])
            if index >= 3:
                ownership["player:1"]["owned_tech_ids"].append(43)
            self.assertEqual(state["research"], ownership)
            self.assertEqual(state["research_data"]["ownership_mask"], 6 if index >= 3 else 4)
            self.assertEqual({unit["id"] for unit in state["units"]},
                             initial_units - {PROBE} if index >= 4 else initial_units)
        self.assertEqual([self.menu["probe_context"]["probe"]["probe_action"],
                          self.selected["probe_context"]["probe"]["probe_action"],
                          self.extraction["probe_context"]["probe"]["probe_action"],
                          self.acquisition["probe_context"]["probe"]["probe_action"]], [0, 0, 1, 1])
        self.assertIsNone(self.loss["probe_context"]["probe"])
        self.assertEqual(self.loss["units"][1]["id"], "unit:player:2:scout-patrol")
        self.assertEqual(self.final["probe_context"]["selected_native_slot"], 0)
        self.assertFalse(self.final["probe_context"]["tiles"][2]["vehicle_present"])

    def test_theft_counter_and_base_flag_change_at_different_acknowledgments(self):
        for index, state in enumerate(self.states.values()):
            counters = {owner: [0] * 8 for owner in OWNERS}
            if index >= 2:
                counters["player:2"][1] = 1
            self.assertEqual(state["research_data"]["stolen_data_counts"], counters)

            flags = deepcopy(self.menu["base_state_flags"]["bases"])
            self.assertEqual([base["state_flags"] for base in flags], [0x7000] + [0] * 6)
            self.assertEqual(flags[1]["id"], "base:player:2:1:3:0")
            if index >= 4:
                flags[1]["state_flags"] = 0x40
            self.assertEqual(state["base_state_flags"]["bases"], flags)

    def test_native_research_ownership_write_precedes_team_removal(self):
        result = self.final["probe_mission"]
        self.assertEqual((result["mission"], result["target_base"], result["technology"], result["lost_unit"]),
                         ("procure-research-data", "base:player:2:1:3:0", {"id": 43, "name": "Doctrine: Loyalty"}, PROBE))
        entry, achieved, owned, removal = result["events"]
        self.assertEqual([(event["kind"], event["ownership_mask"]) for event in result["events"]], [
            ("probe", 4), ("technology-achieved", 4), ("technology-ownership-write", 6), ("vehicle-remove", 6),
        ])
        self.assertTrue(all((event["turn"], event["active"], event["unit_count"]) == (1, 1, 8)
                            for event in result["events"]))
        self.assertEqual((entry["target_base"], entry["target_vehicle"], entry["toggle"], entry["unit"]["mission_id"]),
                         (1, -1, 1, 0))
        self.assertEqual((achieved["faction"], achieved["technology"], achieved["source"], achieved["option"]),
                         (1, 43, 2, 0))
        self.assertEqual(owned["technology"], 43)
        team = {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6, "mission_id": 1}
        self.assertEqual(owned["unit"], team)
        self.assertEqual(removal["unit"], team)
