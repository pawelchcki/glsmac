"""Check the original classic two-Scout Workshop Upgrade without game assets."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
CASE = "classic-workshop-bulk-upgrade"


class ClassicWorkshopBulkUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inputs = read_json(UI / "cases" / f"{CASE}.json")
        cls.record = read_json(UI / "observations" / f"smac-gog-{CASE}.json")
        cls.case, = inputs["cases"]
        cls.output, = validate_observations(cls.record, inputs).values()
        cls.points = {row["id"]: row for row in cls.output["trace"]}

    def state(self, checkpoint):
        return self.points[checkpoint]["locations"]

    def nodes(self, checkpoint):
        return {row["id"]: row for row in self.state(checkpoint)["elements"]}

    def assert_inside(self, outer, inner):
        left, top, right, bottom = outer
        x1, y1, x2, y2 = inner
        self.assertTrue(left <= x1 < x2 <= right and top <= y1 < y2 <= bottom, (outer, inner))

    def test_repeat_pins_classic_and_only_the_declared_funding_source(self):
        evidence = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(evidence["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(evidence["kind"], "original-executable")
        self.assertEqual(evidence["contract"], "ui.classic_workshop_bulk_upgrade.v1")
        self.assertEqual(evidence["observation"], "painted-only")
        prefix_cases = read_json(UI / "cases/classic-workshop-laser-production.json")
        prefix_record = read_json(UI / "observations/smac-gog-classic-workshop-laser-production.json")
        prefix_id, = validate_observations(prefix_record, prefix_cases)
        self.assertEqual(self.output["production_prefix_case"], prefix_id)
        source = prefix_record["observations"][0]["output"]["source_fixture"]
        funding = self.output["funding_source"]
        self.assertEqual(funding["applied_physics_sha256"], source["fixture_sha256"])
        self.assertNotEqual(funding["funded_sha256"], funding["applied_physics_sha256"])
        self.assertEqual(funding["added_energy_credits"], self.case["input"]["energy_bonus"])
        self.assertEqual(funding["added_energy_credits"], 200)
        self.assertTrue(self.output["initial_funding_confirmed"])
        self.assertEqual(list(self.points), ["ready", *(step["id"] for step in self.case["input"]["steps"])])

    def test_actual_city_hurry_and_ordinary_turn_build_the_second_scout(self):
        self.assertEqual(self.state("reopen-city")["project"], "LASER SQUAD")
        self.assertEqual(self.state("focus-scout")["selected_index"], 1)
        self.assertEqual(self.state("confirm-scout")["project"], "SCOUT PATROL")
        self.assertEqual(self.state("confirm-scout")["estimate"], 5)
        self.assertEqual(self.state("hurry-scout")["quote"],
                         {"cost": 44, "source_units": None, "matches_displayed_reserve": True,
                          "reserve_glyph_rows": [329, 341]})
        hurry = self.nodes("hurry-scout")
        self.assertEqual(hurry["confirm"]["bounds"], [212, 398, 809, 418])
        self.assertEqual(hurry["ok"]["bounds"], [212, 450, 809, 470])
        self.assertTrue(hurry["decline"]["selected"])
        self.assertTrue(self.nodes("choose-hurry")["confirm"]["selected"])
        self.assertEqual(self.points["pay-hurry"]["charged_credits"], 44)
        self.assertEqual(self.state("pay-hurry")["estimate"], 0)
        self.assertEqual(self.state("leave-city")["stack_labels"], ["Laser Squad", "Scout Patrol"])
        birth = self.state("advance-my2104")
        self.assertEqual(birth["year"], 2104)
        self.assertEqual(birth["stack_labels"], ["Laser Squad", "Scout Patrol", "Scout Patrol"])
        self.assertEqual(self.nodes("advance-my2104")["scout-build-notice"]["bounds"], [294, 589, 484, 599])
        self.assertEqual(self.state("select-two-scouts")["usage"], {"active": 2, "in_production": 1})

    def test_single_and_plural_quotes_follow_real_cancel_and_focus(self):
        self.assertEqual(self.state("select-basic-scout"), self.state("cancel-single"))
        self.assertEqual(self.state("select-basic-scout")["usage"], {"active": 1, "in_production": 0})
        self.assertEqual(self.nodes("select-basic-scout")["upgrade"]["bounds"], [567, 515, 672, 535])
        self.assertEqual(self.state("upgrade-scout")["quote"],
                         {"cost": 30, "source_units": 1, "matches_displayed_reserve": True,
                          "reserve_glyph_rows": [340, 355]})
        self.assertEqual(self.state("select-two-scouts"), self.state("cancel-two"))
        self.assertEqual(self.state("quote-two"), self.state("requote-two"))
        self.assertEqual(self.state("quote-two")["quote"],
                         {"cost": 60, "source_units": 2, "matches_displayed_reserve": True,
                          "reserve_glyph_rows": [340, 355]})
        quote = self.nodes("quote-two")
        self.assertEqual(quote["dialog"]["bounds"], [171, 260, 852, 509])
        self.assertEqual(quote["portrait"]["bounds"], [178, 294, 378, 414])
        self.assertEqual(quote["quote-message"]["bounds"], [383, 294, 846, 363])
        self.assertEqual(quote["decline"]["bounds"], [183, 427, 838, 447])
        self.assertEqual(quote["confirm"]["bounds"], [183, 449, 838, 469])
        self.assertEqual(quote["ok"]["bounds"], [183, 479, 838, 499])
        self.assertTrue(quote["decline"]["selected"])
        self.assertTrue(self.nodes("choose-upgrade")["confirm"]["selected"])
        self.assertEqual(self.points["cancel-two"]["charged_credits"], 0)

    def test_paid_upgrade_replaces_both_scouts_and_keeps_the_selected_move(self):
        self.assertEqual(self.points["pay-upgrade"]["charged_credits"], 60)
        self.assertEqual(self.state("pay-upgrade")["usage"], {"active": 3, "in_production": 0})
        self.assertEqual(self.state("pay-upgrade")["roster_selection"], ["1. LASER"])
        self.assertEqual(self.state("done-bulk")["stack_labels"], ["Laser Squad"] * 3)
        self.assertEqual(self.state("done-bulk")["year"], 2104)
        first = self.nodes("advance-my2104")
        last = self.nodes("done-bulk")
        self.assertEqual(last["stack-2"]["bounds"], [341, 707, 406, 755])
        self.assertTrue(first["stack-2"]["selected"])
        self.assertTrue(last["stack-2"]["selected"])
        self.assertEqual(last["unit-name"]["label"], "LASER SQUAD")
        self.assertEqual(first["home"], last["home"])
        self.assertEqual(last["home"]["label"], "INDEPENDENT")
        self.assertEqual(first["moves"], last["moves"])
        self.assertEqual(last["moves"]["label"], "MOVES:1")
        self.assertEqual([last[f"stack-{i}-stats"]["label"] for i in range(3)], ["2-1-1"] * 3)
        self.assertEqual({key: step["charged_credits"] for key, step in self.points.items()
                          if step.get("charged_credits")}, {"pay-hurry": 44, "pay-upgrade": 60})

    def test_city_switches_project_while_workshop_usage_display_remains_zero_in_production(self):
        city = self.state("city-after-bulk")
        self.assertEqual(city, self.state("cancel-picker"))
        self.assertEqual((city["project"], city["estimate"]), ("LASER SQUAD", 9))
        tail = self.nodes("city-after-bulk")
        self.assertEqual(tail["project"]["bounds"], [29, 643, 110, 654])
        self.assertEqual([tail[f"queue-row-{i}"]["label"] for i in range(1, 9)],
                         [f"{i}. EMPTY SLOT" for i in range(1, 9)])
        picker = self.state("picker-after-bulk")
        self.assertEqual(len(picker["cards"]), 20)
        self.assertEqual(picker["selected_index"], 0)
        self.assertEqual([row["option"]["label"] for row in picker["cards"] if row["option"]],
                         ["LASER SQUAD", "SCOUT PATROL", "COLONY POD", "STOCKPILE ENERGY"])
        self.assertEqual(self.state("inspect-final-design")["usage"], {"active": 3, "in_production": 0})
        self.assertEqual(self.nodes("inspect-final-design")["usage-production"]["bounds"], [140, 627, 220, 638])

    def test_measured_elements_have_real_viewport_and_pointer_bounds(self):
        for step in self.points:
            loc = self.state(step)
            self.assertEqual((loc["space"], loc["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for elem in loc.get("elements", []):
                identity, parent = elem["id"], elem["parent"]
                self.assertNotIn(identity, seen, step)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], elem["bounds"])
                seen[identity] = elem["bounds"]
            for image in loc.get("visible_miniatures", []):
                self.assertIn(image["parent"], seen)
        before = ["ready", *(step["id"] for step in self.case["input"]["steps"])]
        for previous, step in zip(before, self.case["input"]["steps"]):
            if "target" not in step:
                continue
            current, target = self.state(previous), step["target"]
            if current["view"] == "turn-warning":
                bounds = current["ok"]["bounds"] if target == "ok" else current["choices"][target]["bounds"]
            elif target == "scout-recipe":
                bounds = current["cards"][1]["bounds"]
            elif "elements" in current:
                bounds = self.nodes(previous)[target]["bounds"]
            else:
                bounds = current["buttons"][target]["bounds"]
            x, y = step["input"]
            self.assert_inside(bounds, (x, y, x + 1, y + 1))
