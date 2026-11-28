"""Check the independent classic Workshop repeat without installed game assets."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


def evidence(name):
    cases = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smac-gog-{name}.json")
    output, = validate_observations(record, cases).values()
    case, = cases["cases"]
    return case, record, output


class ClassicWorkshopLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.output = evidence("classic-workshop-locations")
        cls.points = {row["id"]: row for row in cls.output["trace"]}

    def locations(self, point):
        return self.points[point]["locations"]

    def elements(self, point):
        return {row["id"]: row for row in self.locations(point)["elements"]}

    def assert_inside(self, outer, inner):
        left, top, right, bottom = outer
        x1, y1, x2, y2 = inner
        self.assertTrue(left <= x1 < x2 <= right and top <= y1 < y2 <= bottom, (outer, inner))

    def test_repeat_and_original_landing_dependency(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_locations.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        prefix_case, _, prefix = evidence("classic-landing-locations")
        self.assertEqual(self.case["input"]["prefix"], prefix_case["id"])
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual(
            [{key: value for key, value in point.items() if key != "locations"} for point in self.output["trace"]],
            self.case["input"]["steps"],
        )
        for point in ("cancel-draft", "done"):
            self.assertEqual(self.locations(point), prefix["trace"][-1]["locations"])

    def test_all_elements_are_unique_and_have_measured_viewport_bounds(self):
        measurements = {"painted-frame", "visible-painted-frame", "painted-control", "painted-icon",
                        "painted-indicator", "glyph-pixels"}
        self.assertEqual([len(self.locations(point).get("elements", [])) for point in self.points],
                         [104, 117, 114, 117, 114, 114, 117, 0, 117, 0])
        for point in self.points:
            locations = self.locations(point)
            self.assertEqual((locations["space"], locations["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for element in locations.get("elements", []):
                self.assertNotIn(element["id"], seen)
                parent = element["parent"]
                self.assert_inside(seen[parent]["bounds"] if parent else [0, 0, 1024, 768], element["bounds"])
                self.assertIn(element["measurement"], measurements)
                seen[element["id"]] = element

    def test_first_use_tour_has_measured_buttons_message_and_clipped_roster(self):
        tour = self.elements("tour-offer")
        self.assertEqual(tour["tour"]["bounds"], [4, 574, 644, 763])
        self.assertEqual(tour["tour-message"]["bounds"], [18, 590, 632, 719])
        self.assertEqual([tour[f"tour-line-{i}"]["parent"] for i in range(1, 6)], ["tour-message"] * 5)
        self.assertEqual(tour["tour-start"]["bounds"], [24, 725, 321, 745])
        self.assertEqual(tour["tour-continue"]["bounds"], [327, 725, 624, 745])
        self.assertEqual(tour["tour-leader"]["bounds"], [324, 331, 512, 570])
        self.assertTrue(tour["roster-8"]["clipped"])
        self.assertIsNone(tour["roster-8-name"]["label"])
        self.assertEqual(tour["roster-9-name"]["label"], "EMPTY SLOT #5")
        self.assertNotIn("tour", self.elements("continue-to-workshop"))

    def test_classic_workshop_components_actions_roster_selection_and_presets(self):
        items = self.elements("continue-to-workshop")
        self.assertEqual(items["title"]["bounds"], [422, 592, 602, 604])
        self.assertEqual(items["status"]["label"], "DESIGNING NEW UNIT (SLOT #1)")
        self.assertEqual(items["preview-orbit"]["bounds"], [356, 177, 667, 488])
        self.assertEqual({name: items[name]["bounds"] for name in
                          ("chassis", "weapon", "armor", "reactor", "ability-1", "ability-2")}, {
            "chassis": [243, 172, 348, 263], "weapon": [243, 266, 348, 357], "armor": [243, 360, 348, 451],
            "reactor": [675, 172, 780, 263], "ability-1": [675, 266, 780, 357], "ability-2": [675, 360, 780, 451],
        })
        self.assertEqual([record["label"] for record in items.values()
                          if record["parent"] == "body" and record["role"] == "button"],
                         ["APPLY", "RETIRE", "DONE", "RENAME", "OBSOLETE", "UPGRADE", "CANCEL"])
        self.assertEqual([record["id"] for record in items.values() if record.get("selected")], ["roster-5"])
        self.assertEqual([record["label"] for record in items.values() if record["parent"] == "roster"
                          and record["role"] == "option"],
                         ["EMPTY SLOT #63", "EMPTY SLOT #64", "* COLONY", "* FORMERS", "* SCOUT",
                          "EMPTY SLOT #1", "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5"])
        self.assertEqual([record["label"] for record in items.values() if record["parent"] == "presets"
                          and record["role"] == "button"],
                         ["GARRISON", "AIR ASSAULT", "INFANTRY", "AIR DEFENSE", "ARTILLERY", "CHOPPER",
                          "TANK", "MISSILE", "SCOUT", "BUSTER", "NAVAL", "PARADROP", "TRANSPORT", "AMPHIBIOUS"])

    def test_weapon_picker_grid_and_highlight(self):
        initial = self.elements("open-weapon")
        self.assertEqual(self.locations("open-weapon"), self.locations("reopen-weapon"))
        options = [element for element in initial.values() if element["role"] == "option"
                   and element["parent"] == "body"]
        self.assertEqual([row["id"] for row in options], [f"weapon-{row}-{col}" for row in range(4) for col in range(5)])
        self.assertEqual([row["label"] for row in options if row["visible_label"]],
                         ["HAND WEAPONS", "COLONY MODULE", "TERRAFORMING UNIT"])
        self.assertEqual([initial[f"{row['id']}-image"]["parent"] for row in options],
                         [row["id"] for row in options])
        self.assertEqual(initial["weapon-0-0"]["bounds"], [243, 172, 348, 263])
        self.assertEqual(initial["weapon-3-4"]["bounds"], [675, 454, 780, 545])
        self.assertEqual(initial["weapon-2-4-name"]["bounds"], [683, 364, 773, 371])
        self.assertEqual(initial["weapon-2-4-image"]["bounds"], [710, 387, 745, 425])
        self.assertEqual([row["id"] for row in options if row["highlighted"]], ["weapon-0-0"])
        hover = self.elements("hover-colony-module")
        self.assertEqual([row["id"] for row in hover.values() if row.get("highlighted")], ["weapon-2-4"])
        self.assertEqual(
            {key for key in initial if initial[key] != hover[key]},
            {"weapon-0-0", "weapon-2-4"},
        )

    def test_picker_escape_and_draft_cancel_restore_scout(self):
        scout = self.locations("continue-to-workshop")
        self.assertEqual(scout["draft"], {"name": "SCOUT INFANTRY", "cost_minerals": 10})
        self.assertEqual(scout, self.locations("escape-weapon"))
        self.assertEqual(scout, self.locations("reopen-after-cancel"))
        self.assertEqual(self.locations("select-colony-module")["draft"], {"name": "COLONY POD", "cost_minerals": 30})
        colony = self.elements("select-colony-module")
        self.assertEqual(colony["draft-name"]["bounds"], [458, 209, 563, 221])
        self.assertEqual(colony["draft-quote"]["label"], "COST: 30")
        self.assertEqual(colony["weapon-name"]["label"], "COLONY MODULE")
        self.assertEqual(colony["weapon-value"]["label"], "EQUIPMENT 10")
        self.assertEqual(colony["preview-stats"]["label"], "0-1-1")

    def test_click_positions_are_inside_previous_painted_targets(self):
        for action, previous, target in (
            ("continue-to-workshop", "tour-offer", "tour-continue"),
            ("open-weapon", "continue-to-workshop", "weapon"),
            ("reopen-weapon", "escape-weapon", "weapon"),
            ("select-colony-module", "hover-colony-module", "weapon-2-4"),
            ("cancel-draft", "select-colony-module", "cancel"),
            ("done", "reopen-after-cancel", "done"),
        ):
            x, y = self.points[action]["input"]
            self.assert_inside(self.elements(previous)[target]["bounds"], [x, y, x + 1, y + 1])
        _, x, y = self.points["hover-colony-module"]["input"]
        self.assert_inside(self.elements("reopen-weapon")["weapon-2-4"]["bounds"], [x, y, x + 1, y + 1])
