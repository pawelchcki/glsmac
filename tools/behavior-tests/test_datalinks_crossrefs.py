"""Verify original Datalinks diagram activation and scrolling evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from test_datalinks_locations import CATEGORIES


UI = Path(__file__).with_name("ui")


class DatalinksCrossReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/datalinks-crossrefs.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-datalinks-crossrefs.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.steps = list(cls.output["trace"])
        cls.by_id = {step["id"]: step for step in cls.steps}

    def test_original_repeats_and_frozen_starting_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        metadata = self.record["reference"]
        self.assertEqual(metadata["contract"], self.case["algorithm"])
        self.assertEqual(metadata["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([step["id"] for step in self.steps],
                         [step["id"] for step in self.case["input"]["steps"]])
        previous = read_json(UI / "observations/smacx-gog-2.0-datalinks-locations.json")
        self.assertEqual(metadata["map_sha256"], previous["reference"]["map_sha256"])
        old_output = previous["observations"][0]["output"]
        self.assertEqual(self.output["world"], old_output["world"])
        self.assertEqual(self.by_id["datalinks-open"]["panel"], old_output["trace"][1]["panel"])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.steps[0]["native"], {"visible": False})
        self.assertEqual(self.steps[-1]["native"], {"visible": False})
        self.assertIsNone(self.steps[0]["panel"])
        self.assertIsNone(self.steps[-1]["panel"])

    def test_both_measured_links_open_expected_articles_and_restore(self):
        start = self.by_id["tech-advances"]
        outline = start["panel"]["cross_references"]
        source = {step["id"]: step for step in self.case["input"]["steps"]}
        targets = (
            ("dependent-technology", "right", [724, 189, 874, 229], "ADVANCED MILITARY ALGORITHMS", 17),
            ("prerequisite-technology", "left", [359, 161, 509, 201], "POLYMORPHIC SOFTWARE", 22),
        )
        for point, side, bounds, title, native_id in targets:
            button = outline[side]["buttons"][0]
            self.assertEqual(button["bounds"], bounds)
            x, y = source[point]["clicks"][0]
            x1, y1, x2, y2 = button["bounds"]
            self.assertTrue(x1 <= x < x2 and y1 <= y < y2)
            target = self.by_id[point]
            self.assertEqual(target["panel"]["article"]["title"], title)
            self.assertEqual(target["native"]["article"], native_id)
        self.assertEqual(outline["left"]["buttons"][0]["label_lines"], ["POLYMORPHIC", "SOFTWARE"])
        self.assertTrue(outline["right"]["buttons"][0]["clipped"])
        for identity in ("back-from-dependent", "back-from-prerequisite"):
            self.assertEqual(self.by_id[identity]["panel"], start["panel"])
            self.assertEqual(self.by_id[identity]["native"], start["native"])

    def test_native_history_and_painted_list_follow_distinct_changes(self):
        open_points = self.steps[1:-1]
        self.assertEqual([step["native"]["category"] for step in open_points], [2] + [14] * 7)
        self.assertEqual([step["native"]["history"] for step in open_points],
                         [[34], [34, 140080], [34, 140080, 140017], [34, 140080],
                          [34, 140080, 140022], [34, 140080], [34, 140080], [34, 140080]])
        self.assertTrue(all(step["native"]["list_updating"] == 0 for step in open_points))
        start, down, up = (self.by_id[point] for point in ("tech-advances", "browse-down", "browse-up"))
        self.assertEqual([point["native"]["list"]["top"] for point in (start, down, up)], [0, 1, 0])
        self.assertEqual(up["native"], start["native"])
        self.assertEqual(open_points[0]["native"]["list"], {"top": 0, "visible_rows": 26, "count": 389})
        self.assertTrue(all(step["native"]["list"]["count"] == 91 for step in open_points[1:]))
        self.assertTrue(all(step["native"]["list"]["visible_rows"] == 26 for step in open_points))
        self.assertEqual([point["native"]["article"] for point in (start, down, up)], [80] * 3)
        self.assertEqual(start["panel"]["article"], down["panel"]["article"])
        self.assertEqual(start["panel"]["cross_references"], down["panel"]["cross_references"])
        self.assertEqual(start["panel"]["library"]["selected_rows"], [[145, 63, 319, 78]])
        self.assertEqual(down["panel"]["library"]["selected_rows"], [])
        self.assertEqual(down["panel"]["library"]["scroll_thumb"], [320, 88, 338, 106])
        prerequisite = self.by_id["prerequisite-technology"]
        self.assertEqual(prerequisite["native"]["list"]["top"], 34)
        self.assertEqual(prerequisite["panel"]["library"]["selected_rows"], [[145, 462, 319, 478]])
        self.assertEqual(prerequisite["panel"]["library"]["scroll_thumb"], [320, 230, 338, 248])

    def test_scroll_arrow_restoration_keeps_the_pointer_highlight(self):
        start, down, up = (self.by_id[point] for point in ("tech-advances", "browse-down", "browse-up"))
        self.assertEqual(start["scroll_arrow_paint"], {
            "up": {"bounds": [321, 66, 337, 80], "highlighted": False},
            "down": {"bounds": [321, 470, 337, 483], "highlighted": False},
        })
        self.assertEqual(down["scroll_arrow_paint"], {
            **start["scroll_arrow_paint"], "down": {"bounds": [321, 469, 337, 485], "highlighted": True},
        })
        self.assertEqual(up["scroll_arrow_paint"], {
            **start["scroll_arrow_paint"], "up": {"bounds": [321, 66, 337, 81], "highlighted": True},
        })
        library = {**start["panel"]["library"], "scroll_up": [327, 67, 334, 74]}
        self.assertEqual(up["panel"], {**start["panel"], "library": library})

    def test_prerequisite_link_retains_measured_graph_highlight(self):
        point = self.by_id["prerequisite-technology"]["panel"]
        graph = point["cross_references"]
        self.assertEqual(graph["card"]["bounds"], [528, 144, 704, 290])
        self.assertTrue(graph["card"]["highlighted"])
        self.assertIn([595, 214, 642, 263], graph["card"]["content_bands"])
        self.assertEqual(graph["left"]["connector"], {"bounds": [513, 181, 528, 237], "highlighted": True})
        self.assertEqual(graph["left"]["buttons"][0]["frame"], {"bounds": [356, 158, 512, 204],
                                                               "highlighted": True})
        self.assertFalse(graph["left"]["buttons"][1]["frame"]["highlighted"])
        self.assertFalse(graph["right"]["connector"]["highlighted"])
        self.assertEqual(graph["right"]["connector"]["bounds"], [704, 147, 721, 271])

    def test_visible_layout_counts_and_all_player_guards(self):
        for step in self.steps[1:-1]:
            panel = step["panel"]
            self.assertEqual([button["label"] for button in panel["category_controls"]], CATEGORIES)
            self.assertEqual([button["label"] for button in panel["category_controls"] if button["selected"]],
                             [panel["library"]["title"]])
            self.assertEqual(panel["footer"]["back"]["bounds"], [264, 502, 510, 522])
            self.assertEqual(panel["footer"]["exit"]["bounds"], [514, 502, 760, 522])
            self.assertTrue(panel["library"]["unselected_glyph_lines"])
            self.assertEqual(set(step["scroll_arrow_paint"]), {"up", "down"})
        for identity, counts in (("tech-advances", [2, 1]), ("dependent-technology", [2, 2]),
                                 ("prerequisite-technology", [2, 3])):
            article = self.by_id[identity]["panel"]["cross_references"]
            self.assertEqual([len(article[side]["buttons"]) for side in ("left", "right")], counts)
            for name in ("left", "right"):
                side = article[name]
                self.assertEqual(len(side["connector"]["bounds"]), 4)
                self.assertTrue(all(button["glyph_lines"] for button in side["buttons"]))
            self.assertTrue(article["card"]["content_bands"])
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        self.assertEqual({player["id"] for player in world["players"]}, set(range(1, 8)))
        for group in ("units", "bases"):
            self.assertEqual({actor["owner"] for actor in world[group]}, set(range(1, 8)))
            self.assertEqual(len(world[group]), 7)
        self.assertEqual(set(self.output["relationships"]), {f"player:{slot}" for slot in range(1, 8)})
