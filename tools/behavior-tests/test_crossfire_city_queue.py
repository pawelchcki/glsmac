from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import NATIVE, walk_rectangles
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-city-queue.json"
OBSERVATIONS = UI / "observations"


class CrossfireCityQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-queue.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}
        reference, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-viewport.json")["observations"]
        cls.prior = reference["output"]

    def test_two_pinned_original_runs_and_world_agree_with_the_compact_city(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_city_queue.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(self.output["world"], self.prior["world"])
        self.assertEqual(self.trace["tutorial"]["tutorial"], self.prior["trace"][1]["paint"])
        self.assertEqual(list(self.trace), [point["id"] for point in self.case["input"]["steps"]])

    def test_actual_insert_and_delete_cancel_or_keep_the_waiting_list(self):
        for step in self.case["input"]["steps"]:
            with self.subTest(checkpoint=step["id"]):
                phase = self.trace[step["id"]]
                state = self.home(step["id"])
                self.assertEqual(state["waiting"], step["waiting"])
                self.assertEqual(state["size"], len(step["waiting"]))
                self.assertEqual((state["current_project"], phase["native"]["stock_minerals"]), (1, 9))
                if phase["queue_pane"] is not None:
                    rows = phase["queue_pane"]["rows"]
                    self.assertEqual([row["slot"] for row in rows], list(range(1, 9)))
                    self.assertEqual([row["native_id"] for row in rows if row["native_id"] is not None], step["waiting"])
                    if state["waiting"]:
                        self.assertEqual(rows[0]["label"], "1. SCOUT PATROL")
                        self.assertEqual(rows[0]["glyph_bounds"], [149, 436, 218, 443])
        self.assertFalse(self.home("cancel-insert")["waiting"])
        self.assertFalse(self.home("reopen-empty")["waiting"])
        self.assertEqual(self.home("confirm-insert")["waiting"], [2])
        self.assertFalse(self.home("draft-delete")["waiting"])
        self.assertEqual(self.home("cancel-delete")["waiting"], [2])
        self.assertEqual(self.home("reopen-restored")["waiting"], [2])
        self.assertFalse(self.home("city-closed")["waiting"])

    def test_governor_becomes_inactive_on_first_insert_even_when_queue_rolls_back(self):
        first_edit = list(self.trace).index("draft-insert")
        for index, phase in enumerate(self.trace):
            state = self.home(phase)
            self.assertIs(state["governor_active"], index < first_edit)
            self.assertTrue(state["governor_manages_production"])
            self.assertEqual(state["governor_flags"], 0xC0DFBE41 if index < first_edit else 0x00DFBE41)
        canceled = self.trace["cancel-insert"]
        self.assertTrue(canceled["governor"]["selected"])
        self.assertFalse(self.home("cancel-insert")["governor_active"])
        self.assertFalse(self.trace["confirm-insert"]["governor"]["selected"])
        self.assertEqual(canceled["governor"]["bounds"], [318, 8, 482, 26])
        captions = [self.trace[phase]["map"]["production_label"] for phase in ("map", "city-closed")]
        self.assertEqual(captions, [{"label": "(GOV: FORMERS)", "bounds": [393, 249, 473, 260]},
                                    {"label": "(FORMERS)", "bounds": [407, 249, 460, 260]}])
        original = self.trace["map"]["native"]["queues"]
        for point in self.trace.values():
            self.assertEqual({k: v for k, v in point["native"]["queues"].items() if k != "1"},
                             {k: v for k, v in original.items() if k != "1"})

    def test_card_selection_and_queue_highlight_are_independent(self):
        original = next(point["native"]["picker"] for point in self.prior["trace"] if point["id"] == "queue-open")
        for step in self.case["input"]["steps"]:
            phase = self.trace[step["id"]]
            if "focus" not in step:
                self.assertIsNone(phase["picker_paint"])
                self.assertIsNone(phase["native"]["picker"])
                continue
            picker = phase["native"]["picker"]
            cards = phase["picker_paint"]["cards"]
            self.assertEqual(picker["options"], original["options"])
            self.assertEqual((picker["columns"], picker["rows"], picker["capacity"]), (5, 3, 15))
            self.assertEqual(picker["selected_index"], step["focus"])
            self.assertEqual([card["index"] for card in cards if card["selected"]], [step["focus"]])
            painted, = [row for row in phase["queue_pane"]["rows"] if row["selected"]]
            self.assertEqual(painted["slot"], step["slot"])
            highlight = [148, 433, 233, 445] if step["slot"] == 1 else [148, 445, 233, 457]
            self.assertEqual(painted["highlight_bounds"], highlight)
        for phase, control, left in (("draft-insert", "insert", 400), ("draft-delete", "delete", 503)):
            step = self.trace[phase]
            metadata = step["native"]["picker"]["footer"][control]
            self.assertEqual(metadata["registry_index"], 0)
            self.assertEqual(metadata["native_bounds"][0], left)

    def test_location_index_keeps_every_visible_rectangle_in_physical_viewport(self):
        rectangles = list(walk_rectangles(self.output))
        native = [row for row in rectangles if row[3] == NATIVE]
        visible = [row for row in rectangles if row[3] == VIEWPORT_SPACE]
        self.assertEqual(len(rectangles), len(native) + len(visible))
        self.assertEqual(len(native), 60)
        self.assertEqual(len(visible), 669)
        self.assertTrue(all(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600
                            for _, _, _, _, (x1, y1, x2, y2) in visible))

    def home(self, identity):
        return self.trace[identity]["native"]["queues"]["1"]
