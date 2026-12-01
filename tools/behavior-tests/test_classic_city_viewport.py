"""Validate original Classic city, queue and production controls at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-city-viewport.json"
RECORD = UI / "observations/smac-gog-classic-city-viewport.json"
SOURCE_CASES = UI / "cases/classic-conquer-save-resume.json"
SOURCE_RECORD = UI / "observations/smac-gog-classic-conquer-save-resume.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicCityViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point["id"]: point for point in cls.original["trace"]}
        cls.source, = validate_observations(read_json(SOURCE_RECORD), read_json(SOURCE_CASES)).values()

    def view(self, stage):
        return self.trace[stage]["locations"]

    def test_original_executable_and_saved_world(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_city_viewport.v1")
        self.assertEqual((self.original["space"], self.original["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.original["source"], {
            "case": "classic-conquer-rover-fresh-save-resume", "sha256": CLASSIC,
            "launch_checkpoints": 7, "save_checkpoints": 5,
        })
        world = self.source["trace"][4]["world"]
        self.assertEqual((len(world["players"]), len(world["bases"]), len(world["units"])), (7, 6, 9))
        self.assertEqual([point["world"] for point in self.trace.values()], [world] * 9)

    def test_city_tabs_and_visible_queue_rows(self):
        for phase, selected in (("city-open", "RESOURCE"), ("city-support", "SUPPORT"),
                                ("city-psych", "PSYCH"), ("city-resource", "RESOURCE")):
            city = self.view(phase)
            self.assertEqual(city["selected_tab"], selected)
            buttons = [element["label"] for element in city["elements"]
                       if element["role"] == "button" and element.get("selected")]
            self.assertEqual(buttons, [selected])
            self.assertEqual(len(city["queue_rows"]), 8)
            self.assertEqual([rect[1] for rect in city["queue_rows"]], list(range(436, 521, 12)))

    def test_all_visible_cards_and_independently_measured_focus(self):
        opening, changed = (self.view(stage) for stage in ("production-open", "production-key-right"))
        self.assertEqual([card["label"] for card in opening["cards"]], [
            "SCOUT PATROL", "COLONY POD", "(RELOCATE)", "RECYCLING TANKS", "NETWORK NODE",
            "COMMAND CENTER", "STOCKPILE ENERGY", *[None] * 8,
        ])
        for view, index, bounds in ((opening, 0, [65, 5, 195, 108]), (changed, 1, [200, 5, 330, 108])):
            card, = [card for card in view["cards"] if card["selected"]]
            self.assertEqual((view["selected_index"], card["index"], card["focus_outline"]), (index, index, bounds))
            self.assertEqual(len(view["cards"]), 15)
        self.assertEqual(opening["elements"], changed["elements"])

    def test_cancel_and_close_return_to_original_surfaces(self):
        city = self.view("production-canceled")
        self.assertEqual(city, self.view("city-resource"))
        self.assertEqual(next(element["label"] for element in city["elements"]
                              if element["id"] == "project-name"), "SCOUT PATROL")
        map_elements = self.view("city-closed")["elements"]
        self.assertEqual({element["id"] for element in map_elements}, {"menu", "commlink", "turn", "year"})

    def test_locations_are_indexed_with_the_real_checkpoint_and_space(self):
        indexed = list(walk_geometry(self.original, ("rectangle", "point")))
        rectangles = [entry for entry in indexed if entry[0] == "rectangle"]
        self.assertEqual(len(rectangles), 295)
        for _, _, _, checkpoint, space, (left, top, right, bottom) in rectangles:
            self.assertIn(checkpoint, self.trace)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
        self.assertTrue(any(entry[4] == MAP_TILE and entry[3] == "city-psych" and entry[5] == [28, 22]
                            for entry in indexed if entry[0] == "point"))
