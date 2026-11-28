"""Check classic Laser Squad creation, persistence and availability without original assets."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
DRAFT = {"name": "LASER SQUAD", "cost_minerals": 20, "prototype_quote_minerals": 20,
         "weapon": "LASER", "combat_display": "2-1-1"}


class ClassicWorkshopLaserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-workshop-laser.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-workshop-laser.json")
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["id"]: row["locations"] for row in cls.output["trace"]}

    def nodes(self, checkpoint):
        return {row["id"]: row for row in self.points[checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        x1, y1, x2, y2 = outer
        left, top, right, bottom = inner
        self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, (outer, inner))

    def test_original_and_exact_private_source_fixture_are_declared(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_laser.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        fixture = self.output["source_fixture"]
        self.assertEqual(fixture["change"], self.case["input"]["starting_technology"])
        self.assertEqual(fixture["change"], {"file": "gaians.txt", "from": "Ecology", "to": "Physic"})
        self.assertRegex(fixture["original_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(fixture["fixture_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(fixture["original_sha256"], fixture["fixture_sha256"])
        self.assertEqual(self.output["prefix_case"], self.case["input"]["prefix"])
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])

    def test_workshop_draft_has_classic_cost_and_prototype_quote(self):
        for checkpoint in ("workshop-tour", "continue-workshop", "choose-laser", "apply", "reselect-laser"):
            self.assertEqual(self.points[checkpoint]["draft"], DRAFT)
            nodes = self.nodes(checkpoint)
            self.assertEqual(nodes["draft-name"]["bounds"], [453, 209, 568, 224])
            self.assertEqual(nodes["draft-quote"]["bounds"], [483, 229, 539, 238])
            self.assertEqual(nodes["prototype-quote"]["bounds"], [446, 244, 577, 253])
            self.assertEqual(nodes["preview-bonus"]["bounds"], [445, 452, 572, 463])
        self.assertEqual(self.nodes("workshop-tour")["tour-continue"]["bounds"], [327, 725, 624, 745])
        self.assertEqual(self.points["continue-workshop"], self.points["choose-laser"])

    def test_laser_picker_measures_all_twenty_cells_and_the_selected_laser(self):
        nodes = self.nodes("open-weapon")
        options = [row for row in nodes.values() if row["role"] == "option" and row["parent"] == "body"]
        self.assertEqual([row["id"] for row in options], [f"weapon-{r}-{c}" for r in range(4) for c in range(5)])
        self.assertEqual([row["label"] for row in options if row["visible_label"]],
                         ["HAND WEAPONS", "LASER", "COLONY MODULE"])
        self.assertEqual([row["id"] for row in options if row["highlighted"]], ["weapon-0-1"])
        self.assertEqual(nodes["weapon-0-1-highlight"]["bounds"], [351, 172, 456, 263])
        self.assertEqual(nodes["weapon-0-1-name"]["bounds"], [387, 176, 419, 183])
        self.assertEqual(nodes["weapon-0-1-image"]["bounds"], [388, 195, 420, 235])
        self.assertEqual(nodes["weapon-0-1-value"]["label"], "2")
        self.assertIsNone(nodes["weapon-3-0"]["label"])
        self.assertEqual(nodes["weapon-3-0-image"]["bounds"], [271, 474, 318, 526])

    def test_apply_replaces_empty_slot_and_reopened_workshop_retains_design(self):
        initial, applied, reopened, picked = [self.points[name] for name in
                                               ("continue-workshop", "apply", "reopen", "reselect-laser")]
        self.assertEqual((initial["status"], initial["roster_selection"]),
                         ("DESIGNING NEW UNIT (SLOT #1)", ["EMPTY SLOT #1"]))
        self.assertEqual((applied["status"], applied["roster_selection"]),
                         ("EXAMINING PREVIOUS DESIGN", ["1. LASER"]))
        self.assertEqual((reopened["status"], reopened["roster_selection"]),
                         ("DESIGNING NEW UNIT (SLOT #2)", ["EMPTY SLOT #2"]))
        self.assertEqual(reopened["draft"], {"name": "SCOUT INFANTRY", "cost_minerals": 10})
        self.assertEqual((picked["status"], picked["roster_selection"]),
                         ("EXAMINING PREVIOUS DESIGN", ["1. LASER"]))
        self.assertEqual(self.nodes("apply")["roster-5-name"]["bounds"], [393, 710, 429, 717])
        self.assertEqual(self.nodes("reopen")["roster-4-name"]["bounds"], [321, 710, 357, 717])
        self.assertEqual(self.nodes("reselect-laser")["roster-4-value"]["label"], "2-1-1")
        self.assertEqual(picked["rendered_usage"], {"active": 0, "in_production": 0})
        context = self.nodes("reselect-laser")
        self.assertEqual(context["usage-active"]["bounds"], [160, 613, 200, 622])
        self.assertEqual(context["usage-production"]["bounds"], [140, 627, 220, 638])

    def test_new_recipe_is_visible_in_production_without_changing_the_city_project(self):
        before, after = self.points["production-before"], self.points["production-after"]
        originals = ["SCOUT PATROL", "COLONY POD", "STOCKPILE ENERGY"]
        for options, picker in ((originals, before), (["LASER SQUAD", *originals], after)):
            self.assertEqual(len(picker["cards"]), 20)
            self.assertEqual([card["option"]["label"] for card in picker["cards"] if card["option"]], options)
            self.assertEqual(picker["frame_bounds"], [176, 69, 848, 498])
            self.assertEqual(picker["project"]["label"], "COLONY POD")
            self.assertEqual(list(sorted(picker["buttons"])), ["cancel", "help", "ok", "workshop"])
        self.assertEqual((before["selected_index"], after["selected_index"]), (1, 2))
        selectable = after["cards"][0]
        self.assertEqual(selectable["bounds"], [176, 69, 308, 174])
        self.assertEqual(selectable["option"], {
            "id": "laser-squad", "label": "LASER SQUAD", "label_bounds": [207, 76, 277, 87],
            "icon_bounds": [221, 98, 249, 141], "detail_bounds": [[231, 163, 253, 170]],
            "estimate_glyph_rows": [153, 160],
        })
        self.assertEqual(before["cards"][1]["option"]["estimate_glyph_rows"], [153, 160])
        self.assertEqual(after["cards"][2]["option"]["estimate_glyph_rows"], [153, 160])
        self.assertEqual(self.points["city-before"]["turn_estimate_glyph_rows"], [729, 738])
        for checkpoint in ("cancel-before", "city-after", "cancel-after"):
            self.assertEqual(self.points["city-before"], self.points[checkpoint])
        for checkpoint in ("done", "leave-workshop", "close-city"):
            self.assertEqual(self.points["map-before"], self.points[checkpoint])

    def test_viewport_element_hierarchy_and_exercised_click_targets(self):
        for checkpoint, location in self.points.items():
            self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for row in location.get("elements", []):
                identity, parent = row["id"], row["parent"]
                self.assertNotIn(identity, seen, checkpoint)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], row["bounds"])
                seen[identity] = row["bounds"]
        steps = self.case["input"]["steps"]
        for previous, current in zip(steps, steps[1:]):
            if "target" not in current:
                continue
            state = self.points[previous["id"]]
            identity = current["target"]
            if "elements" in state:
                bounds = self.nodes(previous["id"])[identity]["bounds"]
            elif identity == "tour-close":
                bounds = state["guide"]["buttons"][identity]["plate_bounds"]
            else:
                bounds = state["buttons"][identity]["bounds"]
            x, y = current["input"]
            self.assert_inside(bounds, [x, y, x + 1, y + 1])
