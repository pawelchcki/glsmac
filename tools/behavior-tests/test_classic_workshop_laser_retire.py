"""Verify classic retirement of a built and actively produced Laser Squad."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


class ClassicWorkshopLaserRetireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-workshop-laser-retire.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-workshop-laser-retire.json")
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["id"]: row["locations"] for row in cls.output["trace"]}

    def nodes(self, checkpoint):
        return {element["id"]: element for element in self.points[checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        x1, y1, x2, y2 = outer
        left, top, right, bottom = inner
        self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, (outer, inner))

    def test_production_and_retirement_live_evidence_have_the_same_classic_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_laser_retire.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        prefix_cases = read_json(UI / "cases/classic-workshop-laser-production.json")
        prefix_record = read_json(UI / "observations/smac-gog-classic-workshop-laser-production.json")
        prefix_id, = validate_observations(prefix_record, prefix_cases)
        self.assertEqual((self.case["input"]["production_prefix"], self.output["production_prefix_case"]),
                         (prefix_id, prefix_id))
        prefix = prefix_record["observations"][0]["output"]
        self.assertEqual(self.output["source_fixture"], prefix["source_fixture"])
        self.assertEqual(list(self.points), ["ready", *(step["id"] for step in self.case["input"]["steps"])])
        ready = self.points["ready"]
        built = prefix["trace"][-1]["locations"]
        self.assertEqual(ready["rendered_usage"], built["rendered_usage"])
        self.assertEqual((ready["roster_selection"], ready["rendered_usage"]),
                         (["1. LASER"], {"active": 1, "in_production": 1}))

    def test_warning_measures_dialog_art_text_choices_and_focus(self):
        warning = self.points["retire-warning"]
        self.assertEqual(warning, self.points["reopen-retirement"])
        self.assertEqual(warning["warning"], {"design": "LASER SQUAD", "units_to_disband": 1})
        nodes = self.nodes("retire-warning")
        self.assertEqual(nodes["dialog"]["bounds"], [171, 260, 852, 509])
        self.assertEqual(nodes["caption"]["bounds"], [453, 273, 569, 283])
        self.assertEqual(nodes["portrait"]["bounds"], [178, 294, 378, 414])
        self.assertEqual(nodes["warning-panel"]["bounds"], [383, 294, 846, 343])
        self.assertEqual(nodes["warning-design"]["bounds"], [390, 300, 811, 315])
        self.assertEqual(nodes["warning-disband"]["bounds"], [389, 320, 666, 335])
        self.assertEqual(nodes["decline"]["bounds"], [183, 427, 838, 447])
        self.assertEqual(nodes["confirm"]["bounds"], [183, 449, 838, 469])
        self.assertEqual(nodes["ok"]["bounds"], [183, 479, 838, 499])
        self.assertTrue(nodes["decline"]["selected"])
        self.assertFalse(nodes["confirm"]["selected"])
        focus = self.nodes("choose-retire")
        self.assertEqual({identity for identity in nodes if nodes[identity] != focus[identity]},
                         {"decline", "confirm"})
        self.assertFalse(focus["decline"]["selected"])
        self.assertTrue(focus["confirm"]["selected"])

    def test_cancel_preserves_laser_and_confirm_reclaims_the_slot_and_removes_the_unit(self):
        self.assertEqual(self.points["ready"], self.points["cancel-retirement"])
        ready = self.nodes("ready")
        self.assertEqual(ready["retire"]["bounds"], [675, 489, 780, 509])
        self.assertEqual(ready["prototype-complete"]["label"], "PROTOTYPE COMPLETE")
        reclaimed = self.points["confirm-retire"]
        self.assertEqual(reclaimed["roster_selection"], ["EMPTY SLOT #1"])
        self.assertEqual(reclaimed["draft"], {"name": "SCOUT INFANTRY", "cost_minerals": 10})
        slot = self.nodes("confirm-retire")
        self.assertTrue(slot["roster-5"]["selected"])
        self.assertEqual(slot["reclaimed-slot-label"]["label"], "EMPTY SLOT #1")
        self.assertEqual(slot["status"]["bounds"], [371, 653, 654, 670])
        self.assertNotIn("1. LASER", [entry["label"] for entry in slot.values()])
        before = self.points["close-workshop"]
        self.assertEqual(before, self.points["leave-city"])
        self.assertEqual((before["year"], before["unit_cards"]), (2103, ["SCOUT PATROL"]))
        self.assertTrue(self.nodes("close-workshop")["scout-card"]["selected"])
        self.assertEqual(self.nodes("close-workshop")["scout-card"]["bounds"], [209, 707, 274, 755])
        self.assertTrue(self.output["treasury_unchanged"])

    def test_city_replaces_laser_with_stockpile_and_removes_picker_option(self):
        city = self.points["city-after-retire"]
        self.assertEqual(city, self.points["cancel-city-picker"])
        self.assertEqual((city["title"]["label"], city["project"]), ("GAIA'S LANDING", "STOCKPILE ENERGY"))
        nodes = self.nodes("city-after-retire")
        self.assertEqual(nodes["project-first"]["bounds"], [36, 643, 101, 652])
        self.assertEqual(nodes["project-second"]["bounds"], [47, 657, 91, 666])
        self.assertEqual(nodes["project-icon"]["bounds"], [53, 599, 91, 635])
        self.assertEqual([nodes[f"queue-row-{row}"]["label"] for row in range(1, 9)],
                         [f"{row}. EMPTY SLOT" for row in range(1, 9)])
        picker = self.points["picker-after-retire"]
        self.assertEqual(len(picker["cards"]), 20)
        self.assertEqual(picker["frame_bounds"], [176, 69, 848, 498])
        self.assertEqual((picker["project"], picker["selected_index"]), ("STOCKPILE ENERGY", 2))
        self.assertEqual([card["option"]["label"] for card in picker["cards"] if card["option"]],
                         ["SCOUT PATROL", "COLONY POD", "STOCKPILE ENERGY"])
        self.assertEqual(picker["cards"][2]["focus_outline"], [447, 70, 577, 173])
        self.assertEqual([name for name, button in picker["buttons"].items() if button["label"]["label"] == "CANCEL"],
                         ["cancel"])

    def test_all_viewport_elements_and_click_targets_use_measured_bounds(self):
        for checkpoint, location in self.points.items():
            self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for record in location.get("elements", []):
                identity, parent = record["id"], record["parent"]
                self.assertNotIn(identity, seen, checkpoint)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], record["bounds"])
                seen[identity] = record["bounds"]
        predecessors = ["ready", *(step["id"] for step in self.case["input"]["steps"])]
        for previous, step in zip(predecessors, self.case["input"]["steps"]):
            if "target" not in step:
                continue
            identity = step["target"]
            before = self.points[previous]
            bounds = (self.nodes(previous)[identity]["bounds"] if "elements" in before
                      else before["buttons"][identity]["bounds"])
            x, y = step["input"]
            self.assert_inside(bounds, (x, y, x + 1, y + 1))
