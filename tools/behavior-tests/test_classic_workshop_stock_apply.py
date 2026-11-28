"""Verify repeat-backed classic Apply, Done and city project selection."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


class ClassicWorkshopStockApplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-workshop-stock-apply.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-workshop-stock-apply.json")
        cls.case, = cases["cases"]
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["id"]: row["locations"] for row in cls.output["trace"]}

    def elements(self, checkpoint):
        return {element["id"]: element for element in self.points[checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        x1, y1, x2, y2 = outer
        left, top, right, bottom = inner
        self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, (outer, inner))

    def test_two_matching_classic_runs_follow_independent_landing(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_stock_apply.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])
        inputs = read_json(UI / "cases/classic-landing-locations.json")
        evidence = read_json(UI / "observations/smac-gog-classic-landing-locations.json")
        prefix_id, = validate_observations(evidence, inputs)
        self.assertEqual(self.output["prefix_case"], prefix_id)
        initial_map = validate_observations(evidence, inputs)[prefix_id]["trace"][-1]["locations"]
        self.assertEqual(self.points["close-city"], {"view": "map", **initial_map})

    def test_first_workshop_visit_opens_the_focused_basic_formers(self):
        picker = self.points["production-before"]
        self.assertEqual(picker["project"], {"label": "FORMERS", "bounds": [43, 643, 98, 652]})
        self.assertEqual(picker["selected_index"], 2)
        self.assertEqual(picker["buttons"]["workshop"],
                         {"bounds": [409, 505, 509, 525], "label": {"label": "WORKSHOP", "bounds": [417, 510, 500, 520]}})
        offer = self.elements("workshop-tour")
        self.assertEqual(offer["tour"]["bounds"], [4, 574, 644, 763])
        self.assertEqual(offer["tour-continue"]["bounds"], [327, 725, 624, 745])
        self.assertEqual(offer["tour-leader"]["bounds"], [324, 331, 512, 570])
        self.assertTrue(offer["roster-8"]["clipped"])
        formers = self.points["examine-formers"]
        self.assertEqual(formers["recipe"], {"name": "FORMERS", "cost_minerals": 20, "module": "TERRAFORMING UNIT",
                                            "equipment": 6})
        self.assertEqual((formers["status"], formers["selected_roster"]),
                         ("EXAMINING BASIC UNIT", ["* FORMERS"]))
        self.assertEqual(self.elements("examine-formers")["roster-5-name"]["bounds"], [392, 710, 436, 717])

    def test_equipment_grid_contains_three_named_choices_and_highlights_terraforming(self):
        items = self.elements("open-equipment")
        cells = [item for item in items.values() if item["role"] == "option" and item["parent"] == "body"]
        self.assertEqual([item["id"] for item in cells], [f"weapon-{r}-{c}" for r in range(4) for c in range(5)])
        self.assertEqual([item["label"] for item in cells if item["visible_label"]],
                         ["HAND WEAPONS", "COLONY MODULE", "TERRAFORMING UNIT"])
        self.assertEqual([item["id"] for item in cells if item["highlighted"]], ["weapon-3-0"])
        self.assertEqual(items["weapon-3-0-value"]["bounds"], [338, 532, 345, 541])
        self.assertEqual(items["weapon-2-4-value"]["bounds"], [764, 438, 776, 447])

    def test_original_apply_selects_the_existing_colony_recipe(self):
        draft = self.points["choose-colony-module"]
        applied = self.points["apply"]
        self.assertEqual(draft["recipe"], {"name": "COLONY POD", "cost_minerals": 30, "module": "COLONY MODULE",
                                          "equipment": 10})
        self.assertEqual(draft["recipe"], applied["recipe"])
        self.assertEqual((draft["status"], draft["selected_roster"]),
                         ("NEW DESIGN BASED ON OLD", ["* FORMERS"]))
        self.assertEqual((applied["status"], applied["selected_roster"]),
                         ("EXAMINING BASIC UNIT", ["* COLONY"]))
        draft_elements, applied_elements = self.elements("choose-colony-module"), self.elements("apply")
        self.assertEqual(draft_elements["apply"]["bounds"], [243, 489, 348, 509])
        self.assertEqual(draft_elements["status"]["bounds"], [384, 654, 641, 666])
        self.assertEqual(applied_elements["status"]["bounds"], [408, 654, 617, 666])
        self.assertEqual(applied_elements["roster-5-name"]["bounds"], [392, 710, 432, 719])
        self.assertEqual([applied_elements[f"roster-{index}"]["label"] for index in (8, 9)],
                         ["EMPTY SLOT #1", "EMPTY SLOT #2"])

    def test_done_preserves_inventory_and_confirm_sets_the_actual_city_project(self):
        baseline = self.points["production-before"]
        self.assertEqual(baseline, self.points["production-after"])
        focus = self.points["focus-colony"]
        reopened = self.points["reopen-production"]
        expected = ["SCOUT PATROL", "COLONY POD", "FORMERS", "STOCKPILE ENERGY", "THE WEATHER PARADIGM"]
        for picker in (baseline, focus, reopened):
            self.assertEqual(len(picker["cards"]), 20)
            self.assertEqual([card["option"]["label"] for card in picker["cards"] if card["option"]], expected)
            self.assertEqual(picker["frame_bounds"], [176, 69, 848, 498])
            self.assertEqual({name: button["label"]["label"] for name, button in picker["buttons"].items()},
                             {"help": "HELP", "workshop": "WORKSHOP", "ok": "OK", "cancel": "CANCEL"})
        self.assertEqual((baseline["selected_index"], focus["selected_index"], reopened["selected_index"]), (2, 1, 1))
        self.assertEqual(focus["cards"][1]["focus_outline"], [312, 70, 442, 173])
        self.assertEqual(focus["project"]["label"], "FORMERS")
        self.assertEqual(reopened["project"]["label"], "COLONY POD")
        confirmed = self.points["confirm-colony"]
        self.assertEqual(confirmed, self.points["cancel-picker"])
        before_labels, after_labels = self.elements("open-city"), self.elements("confirm-colony")
        self.assertEqual(before_labels["project"]["label"], "FORMERS")
        self.assertEqual(after_labels["project"]["label"], "COLONY POD")
        self.assertEqual(after_labels["project"]["bounds"], [32, 643, 108, 652])
        self.assertEqual([before_labels[f"queue-row-{row}"] for row in range(1, 9)],
                         [after_labels[f"queue-row-{row}"] for row in range(1, 9)])
        self.assertEqual([after_labels[f"queue-row-{row}"]["label"] for row in range(1, 9)],
                         [f"{row}. EMPTY SLOT" for row in range(1, 9)])
        self.assertEqual((before_labels["project-turns"]["label"], after_labels["project-turns"]["label"]),
                         ("TURNS: 4", "TURNS: 9"))

    def test_painted_elements_and_action_targets_stay_in_their_measured_bounds(self):
        for checkpoint, state in self.points.items():
            self.assertEqual((state["space"], state["size"]), ("viewport-pixels-top-left", [1024, 768]))
            elements = state.get("elements", [])
            seen = {}
            for element in elements:
                identity, parent = element["id"], element["parent"]
                self.assertNotIn(identity, seen, checkpoint)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], element["bounds"])
                seen[identity] = element["bounds"]
        steps = self.case["input"]["steps"]
        for previous, current in zip(steps, steps[1:]):
            state = self.points[previous["id"]]
            target = current["target"]
            if "elements" in state:
                measured = self.elements(previous["id"])[target]["bounds"]
            elif target == "tour-close":
                measured = state["guide"]["buttons"][target]["plate_bounds"]
            elif target == "colony-pod":
                measured = state["cards"][1]["bounds"]
            else:
                measured = state["buttons"][target]["bounds"]
            x, y = current["input"]
            self.assert_inside(measured, [x, y, x + 1, y + 1])
