"""Check original Datalinks registered controls against independent viewport paint."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/datalinks-widget-tree.json"
RECORD = UI / "observations/smacx-gog-2.0-datalinks-widget-tree.json"
PRIOR = UI / "observations/smacx-gog-2.0-datalinks-locations.json"
NATIVE_PROJECTION = "original-datalinks-registry-projection"


class DatalinksWidgetTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.evidence = read_json(RECORD)
        cls.output, = validate_observations(cls.evidence, cls.suite).values()
        cls.points = cls.output["trace"]

    def test_fresh_original_records_matching_world_and_paint(self):
        previous = read_json(PRIOR)["observations"][0]["output"]
        reference = self.evidence["reference"]
        self.assertEqual(self.evidence["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.datalinks_widget_tree.v1")
        self.assertEqual(self.output["world"], previous["world"])
        self.assertEqual([point["id"] for point in self.points], self.suite["cases"][0]["input"]["checkpoints"])
        for recorded, old in zip(self.points, previous["trace"], strict=True):
            self.assertEqual((recorded["id"], recorded["paint"]), (old["id"], old["panel"]))

    def test_lifecycle_records_all_registered_children_in_both_original_roots(self):
        states = [point["registry"] for point in self.points]
        self.assertEqual([state["modal_state"] for state in states], [0, 1, 1, 1, 1, 1, 0])
        self.assertEqual([len(state["content"]["widgets"]) for state in states], [12, 15, 18, 18, 18, 15, 15])
        self.assertTrue(all(len(state["lower_hud_widgets"]) == 97 for state in states))
        for state in states:
            children = state["content"]["widgets"]
            self.assertEqual(state["content"]["coordinate_space"], NATIVE_PROJECTION)
            self.assertEqual(children[0]["registry_bounds"], [112, 30, 944, 555])
            self.assertEqual(children[0]["subtree_visible"], bool(state["modal_state"]))
            by_parent = {item["id"]: item for item in children}
            for child in children[1:]:
                parent = by_parent[child["parent"]]
                if not parent["subtree_visible"]:
                    self.assertFalse(child["subtree_visible"])
            for parent in children:
                indices = [item["registry_index"] for item in children if item["parent"] == parent["id"]]
                self.assertEqual(indices, list(range(parent["child_count"])))

    def test_hud_category_matches_independent_paint_and_selection(self):
        for point in self.points:
            hud = point["registry"]["lower_hud_widgets"]
            buttons = {item["id"]: item for item in hud if item["kind"] == "datalinks-category-button"}
            self.assertEqual(len(buttons), 16)
            visible = {name: item for name, item in buttons.items() if item["subtree_visible"]}
            if point["paint"] is None:
                self.assertEqual(visible, {})
                continue
            paints = point["paint"]["category_controls"]
            self.assertEqual(len(visible), len(paints))
            for button in paints:
                native = visible[f"category-{button['column']}-{button['row']}"]
                self.assertEqual((native["viewport_bounds"], native["label"], native["selected"]),
                                 (button["bounds"], button["label"], button["selected"]))
        tech = self.points[2]["registry"]
        self.assertEqual(tech["native_category_control_reference"], "category-1-2")
        self.assertEqual([row["label"] for row in tech["lower_hud_widgets"]
                          if row["kind"] == "datalinks-category-button" and row["selected"]], ["TECH ADVANCES"])

    def test_registered_content_controls_and_painted_scroll_locations_are_searchable(self):
        tech = self.points[2]
        native = {row["id"]: row for row in tech["registry"]["content"]["widgets"]}
        painted = tech["paint"]
        for label in ("back", "exit"):
            self.assertEqual(native[label]["registry_bounds"], painted["footer"][label]["bounds"])
        self.assertEqual(sum(child["kind"] == "technology-link" for child in native.values()), 3)
        self.assertEqual(native["library-scroll-up"]["registry_bounds"], [286, 30, 306, 50])
        self.assertEqual(painted["library"]["scroll_up"], [321, 66, 337, 80])
        locations = [entry for entry in walk_geometry(self.output, ("rectangle",)) if entry[3] == "technologies"]
        self.assertIn((NATIVE_PROJECTION, [286, 30, 306, 50]), [(row[4], row[5]) for row in locations])
        self.assertTrue(any(row[1][-1] == "scroll_up" and row[4:] == (VIEWPORT_SPACE, [321, 66, 337, 80])
                            for row in locations))
        self.assertTrue(any("left_glyphs" in row[1] and row[4] == VIEWPORT_SPACE for row in locations))
        self.assertTrue(any(row[2] == "TECH ADVANCES" and row[4] == VIEWPORT_SPACE for row in locations))
