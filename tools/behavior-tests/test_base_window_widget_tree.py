"""Check original first-city and production picker native locations and lifecycle."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


def read(name):
    cases = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{name}.json")
    output, = validate_observations(record, cases).values()
    return record, output


class BaseWindowWidgetTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = read("base-window-widget-tree")
        cls.points = cls.output["trace"]
        cls.nodes = [{entry["id"]: entry for entry in point["nodes"]} for point in cls.points]

    def test_original_and_independent_first_city_world(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.base_window_widget_tree.v1")
        self.assertEqual((self.output["space"], self.output["size"]), ("viewport-pixels-top-left", [1024, 768]))
        _, stock = read("first-city-hurry")
        self.assertEqual(self.output["world"], stock["initial_world"])
        self.assertEqual([point["id"] for point in self.points], [
            "start-map", "city-open", "picker-open", "picker-canceled", "city-closed",
        ])
        for point in self.points:
            self.assertIsInstance(point["map_owner_slot"], int)
            self.assertEqual(point["production"]["project_id"], 1)
            self.assertEqual(point["production"]["queue_size"], 0)

    def test_native_registry_retains_hidden_picker_after_cancel(self):
        self.assertEqual([len(nodes) for nodes in self.nodes], [14, 14, 20, 19, 19])
        self.assertEqual([nodes["city"]["child_count"] for nodes in self.nodes], [13, 13, 15, 14, 14])
        self.assertEqual([nodes["city"]["local_visible"] for nodes in self.nodes], [False, True, True, True, False])
        self.assertEqual([point["modal_state"] for point in self.points], [0, 0, 1, 0, 0])
        self.assertEqual([point["picker_visible"] for point in self.points], [False, False, True, False, False])
        for nodes in self.nodes:
            self.assertEqual(nodes["city"]["viewport_bounds"], [149, 65, 907, 555])
            self.assertFalse(nodes["hidden-city-button"]["local_visible"])
        for nodes in self.nodes[:2]:
            self.assertNotIn("production-picker", nodes)
        self.assertEqual(["picker-companion" in nodes for nodes in self.nodes], [False, False, True, False, False])
        for nodes in self.nodes[2:]:
            picker = nodes["production-picker"]
            self.assertEqual((picker["parent"], picker["registry_index"]), ("city", 0))
            self.assertEqual(picker["local_bounds"], [0, 0, 758, 490])
            self.assertEqual(picker["viewport_bounds"], nodes["city"]["viewport_bounds"])
            self.assertEqual(picker["child_count"], 4)
            for child in (nodes[name] for name in nodes if name.startswith("picker/")):
                self.assertTrue(child["local_visible"])
                self.assertEqual(child["subtree_visible"], picker["local_visible"])

    def test_twelve_city_rectangles_and_four_picker_buttons_have_independent_paint(self):
        self.assertEqual([len(point["paint"]) for point in self.points], [0, 12, 4, 12, 0])
        self.assertEqual(self.points[1]["paint"], self.points[3]["paint"])
        _, old = read("first-city-locations")
        source = old["trace"][1]["elements"]
        self.assertEqual(self.points[1]["paint"], {name: source[name]["bounds"] for name in self.points[1]["paint"]})
        for name, rectangle in self.points[1]["paint"].items():
            native = self.nodes[1][name]["viewport_bounds"]
            inset = name in ("governor", "governor-build", "governor-conquer", "governor-discover", "governor-explore")
            self.assertEqual(rectangle, [native[0] + inset, native[1] + inset,
                                         native[2] - inset, native[3] - inset])
        self.assertEqual(self.points[2]["paint"], {
            "picker/help": [306, 505, 406, 525], "picker/workshop": [409, 505, 509, 525],
            "picker/ok": [512, 505, 612, 525], "picker/cancel": [615, 505, 715, 525],
        })
        for name, rectangle in self.points[2]["paint"].items():
            self.assertEqual(self.nodes[2][name]["viewport_bounds"], rectangle)
