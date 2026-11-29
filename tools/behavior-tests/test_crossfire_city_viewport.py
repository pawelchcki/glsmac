from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import NATIVE, walk_rectangles
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-city-viewport.json"
OBSERVATIONS = UI / "observations"


class CrossfireCityViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-viewport.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_two_pinned_original_runs_used_the_physical_compact_viewport_and_same_world(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["contract"], "ui.crossfire_city_viewport.v1")
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "wine-11.20")
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        prior, = read_json(OBSERVATIONS / "smacx-gog-2.0-first-city-locations.json")["observations"]
        self.assertEqual(self.output["world"], prior["output"]["world"])
        self.assertEqual([faction["id"] for faction in self.output["world"]["players"]], list(range(1, 8)))
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])

    def test_original_city_tabs_and_upper_native_controls(self):
        for phase, tab, index, content in (
            ("city-resource", "resource", 0, "worked-tile-paint"),
            ("city-support", "support", 2, "support-mini-map-grid"),
            ("city-psych", "psych", 1, "psych-report"),
            ("city-resource-restored", "resource", 0, "worked-tile-paint"),
            ("queue-cancel", "resource", 0, "worked-tile-paint"),
        ):
            with self.subTest(checkpoint=phase):
                observation = self.trace[phase]
                native, paint = observation["native"], observation["paint"]
                self.assertEqual(native["native_city_bounds"], [37, 0, 795, 387])
                self.assertEqual(native["tab_index"], index)
                buttons = paint["upper"]["controls"]
                self.assertEqual([name for name, item in buttons.items() if item.get("selected")], [tab])
                self.assertEqual(paint["upper"]["central_content"]["kind"], content)
                self.assertEqual(len({item["registry_index"] for item in buttons.values()}), 13)
                self.assertEqual(set(buttons), {
                    "resource", "support", "psych", "rename", "city-ok", "explore", "discover",
                    "governor-previous", "governor", "governor-next", "build", "conquer", "resource-details",
                })
                self.assertEqual("central-pane" in paint["frames"], tab == "resource")
        psych = self.trace["city-psych"]["paint"]["upper"]["central_content"]
        self.assertEqual(psych["status"]["label"], "UNMODIFIED")
        self.assertEqual(psych["portrait_bounds"], [205, 35, 235, 73])

    def test_city_frames_and_lower_controls_keep_first_city_identity(self):
        resource = self.trace["city-resource"]["paint"]
        self.assertEqual(resource["frames"]["facilities-pane"], [600, 33, 736, 257])
        self.assertEqual(resource["frames"]["production-pane"], [8, 403, 137, 591])
        self.assertEqual(resource["frames"]["queue-pane"], [140, 403, 241, 539])
        self.assertEqual(resource["frames"]["inhabitants-frame"], [265, 457, 536, 519])
        self.assertEqual(resource["frames"]["forces-supported-pane"], [552, 404, 799, 595])
        self.assertEqual(resource["lower"]["title"], {"bounds": [317, 424, 481, 442], "label": "GAIA'S LANDING"})
        self.assertEqual(resource["lower"]["project"]["label"], "FORMERS")
        tutorial = self.trace["city-tutorial"]["paint"]
        self.assertEqual(tutorial["controls"]["tutorial-close"]["glyph_bounds"], [307, 561, 345, 573])
        for point in self.trace.values():
            native = point["native"]
            self.assertEqual(native["name"], "Gaia's Landing")
            self.assertEqual(native["stock_minerals"], 9)
            queues = native["queues"]
            self.assertEqual(list(queues), [str(owner) for owner in range(1, 8)])
            self.assertEqual(queues["1"]["current_project"], 1)
            self.assertTrue(all(row["size"] == 0 and row["waiting"] == [] for row in queues.values()))

    def test_queue_grid_moves_card_focus_without_changing_waiting_row(self):
        old, = read_json(OBSERVATIONS / "smacx-gog-2.0-production-queue-locations.json")["observations"]
        old_picker = next(point for point in old["output"]["trace"] if point["id"] == "open-queue")["picker_native"]
        expected = [(item["native_id"], item["label"], item["details"]) for item in old_picker["options"]]
        for phase, index in (("queue-open", 1), ("queue-scout-focused", 0)):
            observed = self.trace[phase]
            state = observed["native"]["picker"]
            self.assertEqual((state["columns"], state["rows"], state["capacity"]), (5, 3, 15))
            self.assertEqual(state["cell_stride"], [135, 108])
            self.assertEqual([(item["id"], item["label"], item["details"]) for item in state["options"]], expected)
            self.assertEqual(state["selected_index"], index)
            cards = observed["paint"]["cards"]
            self.assertEqual(len(cards), 15)
            self.assertEqual([card["index"] for card in cards if card["selected"]], [index])
            self.assertEqual([card["label"] for card in cards if card["label"]], [item[1].upper() for item in expected])
            anchor = observed["paint"]["lower"]["queue_rows"]
            self.assertEqual([item["slot"] for item in anchor], list(range(1, 9)))
            self.assertEqual([item["slot"] for item in anchor if item["selected"]], [1])
            self.assertEqual(anchor[0]["highlight_bounds"], [148, 433, 233, 445])
            buttons = observed["paint"]["controls"]
            self.assertEqual(set(buttons), {f"picker-{key}" for key in state["footer"]})
            self.assertTrue(buttons["picker-cancel"]["partly_covered"])
        canceled = self.trace["queue-cancel"]
        self.assertFalse(canceled["native"]["queue_picker_visible"])
        self.assertEqual(canceled["paint"]["lower"], self.trace["city-resource"]["paint"]["lower"])
        closed = self.trace["city-closed"]
        self.assertFalse(closed["native"]["city_visible"])
        self.assertEqual(closed["paint"], self.trace["map"]["paint"])

    def test_location_index_keeps_native_and_physical_viewport_geometry(self):
        locations = list(walk_rectangles(self.output))
        native = [row for row in locations if row[3] == NATIVE]
        viewport = [row for row in locations if row[3] == VIEWPORT_SPACE]
        self.assertEqual(len(locations), len(native) + len(viewport))
        self.assertEqual(len(viewport), 463)
        self.assertEqual(len(native), 98)
        self.assertTrue(all(0 <= left < right <= 800 and 0 <= top < bottom <= 600
                            for _, _, _, _, (left, top, right, bottom) in viewport))
