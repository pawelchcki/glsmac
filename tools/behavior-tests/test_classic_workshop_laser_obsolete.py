"""Verify repeat-backed classic Obsolete and return to production availability."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


class ClassicWorkshopLaserObsoleteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-workshop-laser-obsolete.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-workshop-laser-obsolete.json")
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["id"]: row["locations"] for row in cls.output["trace"]}

    def nodes(self, checkpoint):
        return {element["id"]: element for element in self.points[checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        x1, y1, x2, y2 = outer
        left, top, right, bottom = inner
        self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, (outer, inner))

    def test_original_repeat_shares_proven_classic_production_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_laser_obsolete.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        prefix_cases = read_json(UI / "cases/classic-workshop-laser-production.json")
        prefix = read_json(UI / "observations/smac-gog-classic-workshop-laser-production.json")
        prefix_id, = validate_observations(prefix, prefix_cases)
        self.assertEqual((self.case["input"]["production_prefix"], self.output["production_prefix_case"]),
                         (prefix_id, prefix_id))
        self.assertEqual(self.output["source_fixture"], prefix["observations"][0]["output"]["source_fixture"])
        self.assertEqual(list(self.points), ["ready", *(step["id"] for step in self.case["input"]["steps"])])

    def test_obsolete_creates_a_white_card_and_retains_the_built_design_usage(self):
        self.assertEqual(self.nodes("ready")["obsolete"]["bounds"], [459, 515, 564, 535])
        self.assertEqual(self.points["ready"]["roster_selection"], ["1. LASER"])
        empty = self.nodes("mark-obsolete")
        marked = self.nodes("select-obsolete")
        self.assertEqual(self.points["mark-obsolete"]["roster_selection"], ["EMPTY SLOT #2"])
        self.assertEqual((empty["roster-2"]["label"], empty["roster-2"]["bounds"]),
                         ("OBSOLETE (1)", [171, 706, 241, 756]))
        self.assertFalse(empty["roster-2"]["selected"])
        self.assertTrue(marked["roster-2"]["selected"])
        self.assertEqual(marked["roster-2-name"]["bounds"], [176, 710, 232, 719])
        self.assertEqual(marked["draft-name"]["label"], "LASER SQUAD")
        self.assertEqual(marked["draft-quote"]["label"], "COST: 20")
        self.assertEqual(marked["usage-active"]["label"], "1 ACTIVE")
        self.assertEqual(marked["usage-production"]["label"], "1 IN PRODUCTION")
        self.assertEqual(marked["context-obsolete"]["bounds"], [150, 641, 212, 650])
        self.assertEqual(self.output["obsolete_banner"], {
            "label": "OBSOLETE", "visible_bounds": [479, 244, 541, 253],
        })

    def test_marked_picker_hides_laser_but_preserves_current_project_and_completed_unit(self):
        marked = self.points["marked-picker"]
        restored = self.points["restored-picker"]
        city = self.points["marked-city"]
        self.assertEqual(city, self.points["cancel-marked-picker"])
        self.assertEqual(city, self.points["restored-city"])
        self.assertEqual(city, self.points["cancel-restored"])
        self.assertEqual((city["project"], city["turn_estimate"]), ("LASER SQUAD", 10))
        self.assertEqual([self.nodes("marked-city")[f"queue-row-{i}"]["label"] for i in range(1, 9)],
                         [f"{i}. EMPTY SLOT" for i in range(1, 9)])
        for picker in (marked, restored):
            self.assertEqual(picker["project"], {"label": "LASER SQUAD", "bounds": [29, 643, 110, 654]})
            self.assertEqual(len(picker["cards"]), 20)
            self.assertEqual(picker["frame_bounds"], [176, 69, 848, 498])
            self.assertEqual(picker["buttons"]["cancel"]["bounds"], [615, 505, 715, 525])
        other = ["SCOUT PATROL", "COLONY POD", "STOCKPILE ENERGY"]
        self.assertEqual([card["option"]["label"] for card in marked["cards"] if card["option"]], other)
        self.assertIsNone(marked["selected_index"])
        self.assertTrue(all(card["focus_outline"] is None for card in marked["cards"]))
        self.assertEqual([card["option"]["label"] for card in restored["cards"] if card["option"]],
                         ["LASER SQUAD", *other])
        self.assertEqual(restored["selected_index"], 0)
        laser = restored["cards"][0]
        self.assertEqual(laser["focus_outline"], [177, 70, 307, 173])
        self.assertEqual(laser["option"]["label_rgb"], [218, 134, 119])
        self.assertEqual(laser["option"]["icon_bounds"], [221, 98, 249, 142])
        end = self.points["end-map"]
        for checkpoint in ("leave-marked", "leave-marked-city", "close-reactivated"):
            self.assertEqual(self.points[checkpoint], end)
        self.assertEqual(end["year"], 2103)
        self.assertEqual(self.nodes("end-map")["home"]["label"], "GAIA'S LANDING")
        self.assertEqual(self.nodes("end-map")["moves"]["label"], "MOVES:1")
        self.assertTrue(self.nodes("end-map")["laser-card"]["selected"])
        self.assertEqual(end["visible_miniatures"], [
            {"id": "unit-icon", "label": "Laser Squad", "parent": "unit-pane"},
            {"id": "laser-card-icon", "label": "Laser Squad", "parent": "laser-card"},
            {"id": "scout-card-icon", "label": "Scout Patrol", "parent": "scout-card"},
        ])
        self.assertTrue(self.output["treasury_unchanged"])

    def test_reopen_and_manual_toggle_restore_the_normal_roster_card(self):
        reopened = self.nodes("reopen-workshop")
        self.assertEqual(reopened["roster-4"]["label"], "1. LASER")
        self.assertEqual(self.points["ready"], self.points["select-restored"])
        self.assertEqual(self.points["mark-obsolete"], self.points["mark-again"])
        self.assertEqual(self.points["select-obsolete"], self.points["select-again"])
        applied = self.nodes("apply-marked")
        self.assertEqual(self.points["apply-marked"]["roster_selection"], ["OBSOLETE (1)"])
        self.assertTrue(applied["roster-5"]["selected"])
        self.assertEqual(applied["roster-5-name"]["bounds"], [392, 710, 448, 719])
        self.assertEqual(applied["context-obsolete"]["label"], "OBSOLETE")
        self.assertEqual(applied["usage-active"]["label"], "1 ACTIVE")
        restored = self.nodes("reactivate")
        self.assertEqual(self.points["reactivate"]["roster_selection"], ["* COLONY"])
        self.assertEqual(restored["draft-name"]["label"], "COLONY POD")
        self.assertEqual(restored["roster-7-name"]["bounds"], [537, 710, 573, 717])
        self.assertEqual(restored["roster-7-name"]["label"], "1. LASER")

    def test_measured_viewport_hierarchy_and_actual_click_targets(self):
        for checkpoint, location in self.points.items():
            self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for element in location.get("elements", []):
                identity, parent = element["id"], element["parent"]
                self.assertNotIn(identity, seen, checkpoint)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], element["bounds"])
                seen[identity] = element["bounds"]
            for image in location.get("visible_miniatures", []):
                self.assertIn(image["parent"], seen, checkpoint)
                self.assertNotIn(image["id"], seen, checkpoint)
        step_ids = ["ready", *(step["id"] for step in self.case["input"]["steps"])]
        for prior, step in zip(step_ids, self.case["input"]["steps"]):
            if "target" not in step:
                continue
            before = self.points[prior]
            identity = step["target"]
            region = (self.nodes(prior)[identity]["bounds"] if "elements" in before
                      else before["buttons"][identity]["bounds"])
            x, y = step["input"]
            self.assert_inside(region, (x, y, x + 1, y + 1))
