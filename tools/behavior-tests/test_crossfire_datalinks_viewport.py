from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import walk_rectangles
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-datalinks-viewport.json"
OBSERVATIONS = UI / "observations"


class CrossfireDatalinksViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-datalinks-viewport.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {phase["id"]: phase for phase in cls.output["trace"]}
        cls.reference = {}
        for fixture in ("datalinks-locations", "datalinks-crossrefs"):
            source, = read_json(OBSERVATIONS / f"smacx-gog-2.0-{fixture}.json")["observations"]
            cls.reference.update({point["id"]: point for point in source["output"]["trace"]})
            cls.world = source["output"]["world"]

    def test_repeated_original_on_physical_small_display_and_same_all_player_world(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_datalinks_viewport.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["size"], [800, 600])
        self.assertEqual(self.output["world"], self.world)
        self.assertEqual(self.world["turn"], 1)
        self.assertEqual([player["id"] for player in self.world["players"]], list(range(1, 8)))
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])

    def test_full_category_controls_keep_original_1024px_order_and_focus(self):
        for step in self.case["input"]["steps"]:
            phase = self.trace[step["id"]]
            old = self.reference[step["reference"]]
            panel = phase["panel"]
            with self.subTest(checkpoint=phase["id"]):
                if panel is None:
                    self.assertIsNone(old["panel"])
                    self.assertEqual(phase["native"], {"visible": False})
                    self.assertEqual([item["label"] for item in phase["map_controls"].values()],
                                     ["MENU", "TURN COMPLETE"])
                    continue
                self.assertEqual(panel["library"]["title"]["label"], old["panel"]["library"]["title"])
                self.assertEqual(panel["article"]["title"]["label"], old["panel"]["article"]["title"])
                keys = ("column", "row", "label", "selected")
                self.assertEqual([[tab[key] for key in keys] for tab in panel["category_controls"]],
                                 [[tab[key] for key in keys] for tab in old["panel"]["category_controls"]])
                self.assertEqual(len(panel["category_controls"]), 16)
                self.assertEqual([tab["label"] for tab in panel["category_controls"] if tab["selected"]],
                                 [old["panel"]["library"]["title"]])
                self.assertEqual([item["label"] for item in panel["footer"].values()], ["BACK", "EXIT"])

    def test_original_scroll_moves_twenty_visible_rows_and_the_thumb(self):
        initial = self.trace["datalinks-open"]
        self.assertEqual(initial["native"]["list"], {"visible_rows": 20, "count": 382, "top": 0})
        self.assertEqual(self.reference["datalinks-open"]["native"]["list"],
                         {"visible_rows": 26, "count": 389, "top": 0})
        first, down, up = (self.trace[name] for name in ("tech-advances", "browse-down", "browse-up"))
        for phase, start in zip((first, down, up), (0, 1, 0), strict=True):
            native = phase["native"]
            self.assertEqual(native["list"], {"visible_rows": 20, "count": 86, "top": start})
            self.assertEqual((native["category"], native["article"], native["history"]), (14, 80, [34, 140080]))
            self.assertEqual([row["index"] for row in phase["panel"]["library"]["rows"]],
                             list(range(start, start + 20)))
        self.assertEqual(self.reference["tech-advances"]["native"]["list"],
                         {"visible_rows": 26, "count": 91, "top": 0})
        self.assertEqual(first["panel"]["article"], down["panel"]["article"])
        self.assertEqual(first["panel"], up["panel"])
        self.assertEqual(first["panel"]["library"]["scroll_thumb"], [208, 54, 226, 72])
        self.assertEqual(down["panel"]["library"]["scroll_thumb"], [208, 56, 226, 74])
        self.assertEqual([r["label"] for r in down["panel"]["library"]["rows"][:1]], ["ADAPTIVE ECONOMICS"])
        self.assertFalse(any(row["selected"] for row in down["panel"]["library"]["rows"]))

    def test_row_selection_and_original_back_history(self):
        doctrine = self.trace["tech-advances"]
        second = self.trace["adaptive-economics"]
        back = self.trace["back-to-doctrine"]
        observed_native, = read_json(OBSERVATIONS / "smacx-gog-2.0-datalinks-widget-tree.json")["observations"]
        geometry = {point["id"]: point for point in observed_native["output"]["trace"]}
        for result in (second, back):
            self.assertEqual({key: result["native"][key] for key in ("category", "article", "history")},
                             {key: geometry[result["id"]]["dialog"][key] for key in ("category", "article", "history")})
        selected, = [row for row in second["panel"]["library"]["rows"] if row["selected"]]
        self.assertEqual(selected["label"], "ADAPTIVE ECONOMICS")
        self.assertEqual(selected["index"], 1)
        self.assertEqual(selected["bounds"], [33, 46, 207, 60])
        self.assertEqual(doctrine["panel"], back["panel"])
        self.assertEqual(doctrine["native"], back["native"])

    def test_panes_and_graph_controls_are_measured_within_the_small_viewport(self):
        opening = self.trace["datalinks-open"]["panel"]
        self.assertEqual(opening["library"]["bounds"], [27, 4, 233, 326])
        self.assertEqual(opening["article"]["bounds"], [236, 4, 773, 326])
        self.assertEqual(self.reference["datalinks-open"]["panel"]["library"]["bounds"], [139, 34, 345, 494])
        self.assertEqual(self.reference["datalinks-open"]["panel"]["article"]["bounds"], [348, 34, 885, 494])
        large = self.reference["tech-advances"]["panel"]["article"]["graph"]
        small = self.trace["tech-advances"]["panel"]["article"]["diagram"]
        self.assertLess(small["card_bounds"][3] - small["card_bounds"][1], large["card"][3] - large["card"][1])
        self.assertEqual([len(small["links"][side]["buttons"]) for side in ("left", "right")], [2, 1])
        first, = small["links"]["right"]["buttons"]
        self.assertEqual(first["bounds"], [612, 169, 762, 209])
        self.assertEqual(first["label_lines"], ["ADVANCED"])
        self.assertTrue(first["clipped"])
        rectangles = list(walk_rectangles(self.output))
        self.assertEqual(len(rectangles), 635)
        self.assertTrue(all(space == VIEWPORT_SPACE and 0 <= left < right <= 800 and 0 <= top < bottom <= 600
                            for _, _, _, space, (left, top, right, bottom) in rectangles))
