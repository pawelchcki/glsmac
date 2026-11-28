"""Verify classic original natural and funded individual Upgrade Unit traces."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
CASES = "classic-workshop-individual-upgrade"
UNFUNDED = "classic-scout-to-laser-individual-upgrade-unfunded"
FUNDED = "classic-scout-to-laser-individual-upgrade-funded"


class ClassicWorkshopIndividualUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(UI / "cases" / f"{CASES}.json")
        cls.record = read_json(UI / "observations" / f"smac-gog-{CASES}.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.points = {mode: {step["id"]: step["locations"] for step in result["trace"]}
                      for mode, result in cls.outputs.items()}

    def nodes(self, mode, checkpoint):
        return {row["id"]: row for row in self.points[mode][checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        left, top, right, bottom = outer
        x1, y1, x2, y2 = inner
        self.assertTrue(left <= x1 < x2 <= right and top <= y1 < y2 <= bottom, (outer, inner))

    def test_original_runtime_and_funded_source_receipt(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_individual_upgrade.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        self.assertEqual(set(self.outputs), {UNFUNDED, FUNDED})
        inputs = read_json(UI / "cases/classic-workshop-laser-production.json")
        record = read_json(UI / "observations/smac-gog-classic-workshop-laser-production.json")
        prefix, = validate_observations(record, inputs)
        original_source = record["observations"][0]["output"]["source_fixture"]
        for case in self.suite["cases"]:
            mode, setting = case["id"], case["input"]
            out = self.outputs[mode]
            self.assertEqual(out["production_prefix_case"], prefix)
            self.assertEqual(out["source_fixture"], original_source)
            bonus = setting["energy_bonus"]
            self.assertEqual(out["starting_credits"], 11 + bonus)
            self.assertEqual(out["funding_source"]["added_energy_credits"], bonus)
            self.assertEqual(out["funding_source"]["applied_physics_sha256"], original_source["fixture_sha256"])
            self.assertEqual(out["funding_source"]["funded_sha256"] == original_source["fixture_sha256"], bonus == 0)
            self.assertEqual(list(self.points[mode]), ["ready", *(step["id"] for step in setting["steps"])])

    def test_action_menu_has_actual_upgrade_glyphs_and_shortcut(self):
        for mode in (UNFUNDED, FUNDED):
            action = self.points[mode]["open-action"]["menu"]
            self.assertEqual(action["menu_bounds"], [5, 346, 133, 510])
            self.assertEqual(len(action["headers"]), 9)
            self.assertEqual(action["child"]["parent_index"], 4)
            self.assertEqual(action["child"]["bounds"], [140, 1, 418, 461])
            self.assertEqual(len(action["child"]["rows"]), 23)
            command, = [row for row in action["child"]["rows"] if row.get("label") == "UPGRADE UNIT"]
            self.assertEqual(command["bounds"], [140, 301, 418, 321])
            self.assertEqual(command["command_glyph_bounds"], [152, 305, 241, 320])
            self.assertEqual(command["right_glyph_bounds"], [365, 305, 405, 317])
            self.assertEqual((command["shortcut"], command["tone"]), ("CTRL+U", "light"))

    def test_underfunded_notice_acknowledges_without_payment(self):
        refusal = self.points[UNFUNDED]["request-upgrade"]
        self.assertEqual(refusal["quote"], {
            "from": "SCOUT PATROL", "to": "LASER SQUAD", "cost": 30, "sufficient": False,
            "reserve_matches_hud": True, "reserve_glyph_rows": [333, 348],
        })
        visible = self.nodes(UNFUNDED, "request-upgrade")
        self.assertEqual(visible["dialog"]["bounds"], [172, 255, 852, 546])
        self.assertEqual(visible["portrait"]["bounds"], [177, 287, 377, 407])
        self.assertEqual(visible["message-panel"]["bounds"], [382, 287, 848, 356])
        self.assertEqual(visible["ok"]["bounds"], [182, 422, 840, 442])
        self.assertEqual([item["id"] for item in visible.values() if item["role"] == "button"
                          and item["parent"] == "dialog"], ["ok"])
        self.assertEqual(self.points[UNFUNDED]["finished"], self.points[UNFUNDED]["select-scout"])
        self.assertEqual(self.points[UNFUNDED]["acknowledge"], self.points[UNFUNDED]["open-menu"])
        self.assertEqual(self.nodes(UNFUNDED, "finished")["unit-name"]["label"], "SCOUT PATROL")
        self.assertEqual(self.points[UNFUNDED]["finished"]["credits_delta"], 0)

    def test_funded_quote_decline_and_confirmation_are_distinct(self):
        funded = self.points[FUNDED]
        self.assertEqual(funded["decline"], funded["open-menu"])
        self.assertEqual(funded["request-upgrade"], funded["reopen-quote"])
        self.assertEqual(funded["request-upgrade"]["quote"], {
            "from": "SCOUT PATROL", "to": "LASER SQUAD", "cost": 30, "sufficient": True,
            "reserve_matches_hud": True, "reserve_glyph_rows": [313, 328],
        })
        original = self.nodes(FUNDED, "request-upgrade")
        self.assertEqual(original["dialog"]["bounds"], [173, 255, 850, 546])
        self.assertEqual(original["decline"]["bounds"], [183, 420, 838, 440])
        self.assertEqual(original["confirm"]["bounds"], [183, 442, 838, 462])
        self.assertEqual(original["ok"]["bounds"], [183, 472, 838, 492])
        self.assertTrue(original["decline"]["selected"])
        self.assertTrue(self.nodes(FUNDED, "select-confirm")["confirm"]["selected"])
        self.assertEqual(funded["select-confirm"]["credits_delta"], 0)
        for name in ("confirm-upgrade", "close-upgrade-guide", "close-action-menu", "inspect-upgraded",
                     "close-defend-guide", "leave-city"):
            self.assertEqual(funded[name]["credits_delta"], -30)

    def test_upgrade_changes_the_second_stack_entry_and_records_both_guides(self):
        first = self.nodes(FUNDED, "confirm-upgrade")
        self.assertEqual(first["guide"]["bounds"], [4, 610, 644, 763])
        self.assertEqual(first["guide-close"]["bounds"], [24, 725, 624, 745])
        self.assertEqual(first["guide-origin"]["bounds"], [324, 609, 327, 610])
        second = self.nodes(FUNDED, "inspect-upgraded")
        self.assertEqual(second["guide"]["bounds"], [4, 650, 644, 763])
        self.assertEqual(second["guide-suppress"]["bounds"], [24, 725, 321, 745])
        self.assertEqual(second["guide-close"]["bounds"], [327, 725, 624, 745])
        self.assertEqual(second["guide-origin"]["bounds"], [324, 649, 327, 650])
        before = self.nodes(FUNDED, "select-scout")
        after = self.nodes(FUNDED, "close-defend-guide")
        self.assertEqual(before["scout-card"]["label"], "Scout Patrol")
        self.assertTrue(before["scout-card"]["selected"])
        self.assertEqual(before["scout-card-stats"]["label"], "1-1-1")
        self.assertTrue(after["first-laser-card"]["selected"])
        self.assertFalse(after["second-laser-card"]["selected"])
        self.assertEqual(after["first-laser-card-stats"]["label"], "2-1-1")
        self.assertEqual(after["second-laser-card-stats"]["label"], "2-1-1")
        self.assertEqual(after["unit-name"]["label"], "LASER SQUAD")
        self.assertEqual(after["year"]["label"], "MISSION YEAR 2103")
        self.assertEqual(self.points[FUNDED]["close-action-menu"], self.points[FUNDED]["close-defend-guide"])

    def test_city_project_and_completed_design_usage_after_upgrade(self):
        city = self.points[FUNDED]["city-after-upgrade"]
        self.assertEqual((city["title"]["label"], city["project"], city["turn_estimate"]),
                         ("GAIA'S LANDING", "LASER SQUAD", 10))
        nodes = self.nodes(FUNDED, "city-after-upgrade")
        self.assertEqual([nodes[f"queue-row-{i}"]["label"] for i in range(1, 9)],
                         [f"{i}. EMPTY SLOT" for i in range(1, 9)])
        completed = self.points[FUNDED]["select-upgraded-design"]
        self.assertEqual(completed["rendered_usage"], {"active": 2, "in_production": 1})
        self.assertEqual(completed["roster_selection"], ["1. LASER"])
        design = self.nodes(FUNDED, "select-upgraded-design")
        self.assertEqual(design["prototype-complete"]["bounds"], [441, 244, 576, 253])
        self.assertEqual(design["usage-active"]["label"], "2 ACTIVE")
        self.assertEqual(design["usage-production"]["label"], "1 IN PRODUCTION")

    def test_measured_viewport_hierarchy_and_actual_click_targets(self):
        for case in self.suite["cases"]:
            mode = case["id"]
            for point, location in self.points[mode].items():
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                seen = {}
                for element in location["elements"]:
                    identity, parent = element["id"], element["parent"]
                    self.assertNotIn(identity, seen, point)
                    self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], element["bounds"])
                    seen[identity] = element["bounds"]
            names = ["ready", *(step["id"] for step in case["input"]["steps"])]
            for previous, step in zip(names, case["input"]["steps"]):
                if "target" not in step:
                    continue
                target = step["target"]
                before = self.points[mode][previous]
                if target == "action-header":
                    row, = [item for item in before["menu"]["headers"] if item["label"] == "ACTION"]
                elif target == "upgrade-command":
                    row, = [item for item in before["menu"]["child"]["rows"] if item.get("label") == "UPGRADE UNIT"]
                else:
                    row = self.nodes(mode, previous)[target]
                x, y = step["input"]
                self.assert_inside(row["bounds"], (x, y, x + 1, y + 1))
