"""Validate original Classic Workshop layout and draft actions at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-workshop-viewport.json"
RECORD = UI / "observations/smac-gog-classic-workshop-viewport.json"
BASE_CASES = UI / "cases/classic-workshop-locations.json"
BASE_RECORD = UI / "observations/smac-gog-classic-workshop-locations.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicWorkshopViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, read_json(CASES)).values()
        cls.baseline, = validate_observations(read_json(BASE_RECORD), read_json(BASE_CASES)).values()
        cls.stages = {stage["id"]: stage["locations"] for stage in cls.output["trace"]}
        cls.prior = {stage["id"]: stage["locations"] for stage in cls.baseline["trace"]}

    def elements(self, step, prior=False):
        stages = self.prior if prior else self.stages
        return {element["id"]: element for element in stages[step]["elements"]}

    def test_two_original_captures_follow_the_declared_workshop_route(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_viewport.v1")
        self.assertEqual(self.output["size"], [800, 600])
        self.assertEqual(self.output["space"], VIEWPORT_SPACE)
        self.assertEqual(list(self.stages), [step["id"] for step in read_json(CASES)["cases"][0]["input"]["steps"]])
        self.assertEqual([point["id"] for point in self.output["prefix"]][-4:],
                         ["planetfall", "first-base-name", "first-tour", "first-tour-closed"])
        actual_naming = self.output["prefix"][-3]["locations"]["elements"]
        selected, = [entry for entry in actual_naming if entry.get("selected")]
        self.assertEqual(selected["bounds"], [286, 126, 374, 143])

    def test_shared_body_anchors_translate_from_1024_capture(self):
        for step, identities in (
            ("continue-to-workshop", ("body", "chassis", "weapon", "reactor", "draft-name")),
            ("open-weapon", ("weapon-0-0", "weapon-2-4", "weapon-3-0")),
            ("select-colony-module", ("body", "draft-name", "weapon")),
        ):
            actual, previous = self.elements(step), self.elements(step, prior=True)
            for identity in identities:
                self.assertEqual(actual[identity]["label"], previous[identity]["label"])
                moved = [value + offset for value, offset in
                         zip(actual[identity]["bounds"], (112, 168, 112, 168), strict=True)]
                self.assertEqual(moved, previous[identity]["bounds"], (step, identity))

    def test_original_fills_keep_small_edge_differences(self):
        for step, identity, small, large in (
            ("continue-to-workshop", "done", [136, 347, 236, 367], [243, 515, 348, 535]),
            ("continue-to-workshop", "cancel", [563, 347, 667, 367], [675, 515, 780, 535]),
            ("open-weapon", "body", [127, 0, 672, 377], [239, 168, 784, 546]),
        ):
            self.assertEqual(self.elements(step)[identity]["bounds"], small)
            self.assertEqual(self.elements(step, prior=True)[identity]["bounds"], large)

    def test_actual_roster_columns_compact_and_tour_partly_covers_them(self):
        opened = self.elements("continue-to-workshop")
        previous = self.elements("continue-to-workshop", prior=True)
        for elements, expected in ((opened, 49), (previous, 72)):
            starts = [elements[f"roster-{i}"]["bounds"][0] for i in range(10)]
            self.assertEqual([after - before for before, after in zip(starts, starts[1:])], [expected] * 9)
        self.assertEqual([identity for identity, row in opened.items() if row.get("selected")], ["roster-5"])
        tour = self.elements("tour-offer")
        self.assertTrue(tour["roster-8"]["clipped"])
        self.assertFalse(tour["roster-9"]["clipped"])
        self.assertIn("tour-continue", tour)
        self.assertEqual(len([key for key in opened if key.startswith("preset-") and
                              key.count("-") == 2]), 14)

    def test_hover_changes_the_picker_and_cancel_discards_only_the_draft(self):
        for step, expected in (("open-weapon", "weapon-0-0"), ("reopen-weapon", "weapon-0-0"),
                               ("hover-colony-module", "weapon-2-4")):
            self.assertEqual([key for key, entry in self.elements(step).items() if entry.get("highlighted")],
                             [expected])
        for step, name, minerals in (
            ("continue-to-workshop", "SCOUT INFANTRY", 10),
            ("escape-weapon", "SCOUT INFANTRY", 10),
            ("select-colony-module", "COLONY POD", 30),
            ("reopen-after-cancel", "SCOUT INFANTRY", 10),
        ):
            self.assertEqual(self.stages[step]["draft"], {"name": name, "cost_minerals": minerals})
        for step in ("cancel-draft", "done"):
            elements = self.elements(step)
            self.assertEqual(set(elements), {"menu", "commlink", "turn", "year"})
            self.assertEqual(elements["year"]["label"], "MISSION YEAR 2101")

    def test_every_recorded_element_keeps_original_viewport_coordinates(self):
        indexed = list(walk_geometry(self.output, ("rectangle",)))
        self.assertEqual(len(indexed), 988)
        for _, _, _, checkpoint, space, (left, top, right, bottom) in indexed:
            self.assertIsNotNone(checkpoint)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
