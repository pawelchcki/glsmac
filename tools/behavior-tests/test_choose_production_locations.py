from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
FOOTER = {
    "help": [306, 505, 406, 525],
    "workshop": [409, 505, 509, 525],
    "ok": [512, 505, 612, 525],
    "cancel": [615, 505, 715, 525],
}
OPTIONS = [
    (2, "Scout Patrol", ["0 turns", "1-1-1"]),
    (0, "Colony Pod", ["15 turns", "0-1-1"]),
    (1, "Formers", ["7 turns", "0-1-1"]),
    (69, "Stockpile Energy", ["1 Energy per turn", "Minerals to Energy"]),
    (72, "The Weather Paradigm", ["151 turns", "Terraform Rate +50%"]),
]


class ChooseProductionLocationsTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(UI / "cases/choose-production-locations.json")
        self.record = read_json(UI / "observations/smacx-gog-2.0-choose-production-locations.json")
        observations = validate_observations(self.record, suite)
        self.case, = suite["cases"]
        self.output = observations[self.case["id"]]
        self.trace = {point["id"]: point for point in self.output["trace"]}
        self.pickers = [point for point in self.trace.values() if point["view"] == "picker"]
        self.open = self.trace["open-picker"]

    def test_repeat_binding_and_original_world_and_design_guards(self):
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["base"], {"name": "Gaia's Landing", "project_id": 1, "queue_size": 0})
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        self.assertEqual([player["id"] for player in world["players"]], list(range(1, 8)))
        self.assertEqual([owner["id"] for owner in world["players"] if owner["is_human"]], [1])
        for field in ("units", "bases"):
            self.assertEqual(sorted(row["owner"] for row in world[field]), list(range(1, 8)))
        home, = [base for base in world["bases"] if base["owner"] == 1]
        self.assertEqual((home["project_id"], home["raw_minerals"]), (1, 9))
        workshop = read_json(UI / "observations/smacx-gog-2.0-design-workshop.json")
        prior = workshop["observations"][0]["output"]["initial_prototypes"]
        self.assertEqual(len(prior), 25)
        self.assertEqual(self.output["prototypes"], prior)

    def test_picker_tracks_all_grid_slots_and_live_options(self):
        labels = [[207, 76, 276, 85], [344, 76, 406, 87], [488, 76, 534, 85],
                  [598, 76, 693, 87], [717, 76, 847, 87]]
        for point in self.pickers:
            native, paint = point["native"], point["paint"]
            self.assertEqual((native["columns"], native["rows"], native["item_count"], native["capacity"]),
                             (5, 4, 5, 20))
            self.assertEqual(native["cell_stride"], [135, 108])
            self.assertEqual(native["first_item"], 0)
            self.assertFalse(native["scrollbar_visible"])
            self.assertEqual(native["local_bounds"], [0, 0, 758, 490])
            self.assertEqual(paint["grid_bounds"], [176, 69, 848, 498])
            self.assertEqual([card["index"] for card in paint["cards"]], list(range(20)))
            for card in paint["cards"]:
                row, column = divmod(card["index"], 5)
                x, y = 176 + column * 135, 69 + row * 108
                self.assertEqual(card["bounds"], [x, y, x + 132, y + 105])
                if row:
                    self.assertIsNone(card["option"])
                    self.assertIsNone(card["focus_outline"])
                    continue
                option = card["option"]
                self.assertEqual((option["native_id"], option["label"], option["details"]), OPTIONS[column])
                self.assertEqual(option["label_bounds"], labels[column])
                self.assertEqual(len(option["detail_bounds"]), 2)
                for bounds in (option["icon_bounds"], *option["detail_bounds"]):
                    a, b, c, d = bounds
                    self.assertTrue(x < a < c <= x + 132 and y < b < d <= y + 105)

    def test_registered_buttons_align_with_independently_measured_fills(self):
        for point in self.pickers:
            native, paint = point["native"], point["paint"]
            self.assertEqual(paint["footer_bounds"], [303, 502, 718, 528])
            self.assertEqual([button["id"] for button in paint["buttons"]], list(FOOTER))
            self.assertEqual(set(native["button_local_bounds"]), set(FOOTER))
            for button in paint["buttons"]:
                name = button["id"]
                self.assertEqual(button["bounds"], FOOTER[name])
                self.assertEqual(button["label"]["text"], name.upper())
                x, y, right, bottom = native["button_local_bounds"][name]
                self.assertEqual(button["bounds"], [x + 149, y + 65, right + 149, bottom + 65])

    def test_focus_changes_by_keyboard_and_pointer_then_cancel_restores(self):
        self.assertEqual(list(self.trace), [entry["id"] for entry in self.case["input"]["steps"]])
        self.assertEqual([point["native"]["visible"] for point in self.trace.values()],
                         [False, False, True, True, True, True, True, False, True, False, False])
        self.assertEqual([point["native"]["selected_index"] for point in self.trace.values()],
                         [0, 0, 2, 3, 3, 3, 0, -1, 2, -1, -1])
        for point in self.trace.values():
            self.assertEqual(point["native"]["modal_state"], int(point["native"]["visible"]))
        for point in self.pickers:
            focused, = [card for card in point["paint"]["cards"] if card["focus_outline"]]
            index = point["native"]["selected_index"]
            self.assertEqual(focused["index"], index)
            self.assertEqual(focused["focus_outline"], [177 + 135 * index, 70, 307 + 135 * index, 173])
        right = self.trace["right"]
        for action in ("tab", "page-down"):
            self.assertEqual(self.trace[action]["paint"], right["paint"])
            self.assertEqual(self.trace[action]["native"], right["native"])
        self.assertEqual(self.trace["reopen"]["paint"], self.open["paint"])
        self.assertEqual(self.trace["reopen"]["native"], self.open["native"])

    def test_cancel_and_escape_return_to_the_original_city_anchors(self):
        frozen = read_json(UI / "observations/smacx-gog-2.0-first-city-locations.json")
        earlier = frozen["observations"][0]["output"]
        city = next(point for point in earlier["trace"] if point["screen"] == "city")
        self.assertEqual(self.output["city_layout"]["elements"], city["elements"])
        self.assertEqual(self.output["world"], earlier["world"])
        initial_city = self.trace["open-city"]["paint"]
        self.assertEqual(set(initial_city), {"city-name", "production-pane", "change-production"})
        for action in ("cancel", "escape-picker"):
            self.assertEqual(self.trace[action]["view"], "city")
            self.assertEqual(self.trace[action]["paint"], initial_city)
        self.assertEqual(self.trace["escape-city"]["view"], "map")
        self.assertIsNone(self.trace["escape-city"]["paint"])
