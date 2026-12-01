"""Verify original Classic map zoom and saved actor state at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-map-viewport.json"
RECORD = UI / "observations/smac-gog-classic-map-viewport.json"
SOURCE_CASES = UI / "cases/classic-conquer-save-resume.json"
SOURCE_RECORD = UI / "observations/smac-gog-classic-conquer-save-resume.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicMapViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point["id"]: point for point in cls.original["trace"]}
        cls.source, = validate_observations(read_json(SOURCE_RECORD), read_json(SOURCE_CASES)).values()

    def elements(self, phase):
        return {entry["id"]: entry for entry in self.trace[phase]["locations"]["elements"]}

    def test_original_provenance_and_native_save_source(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_map_viewport.v1")
        self.assertEqual(self.original["size"], [800, 600])
        self.assertEqual(self.original["space"], VIEWPORT_SPACE)
        self.assertEqual(self.original["source"], {
            "case": "classic-conquer-rover-fresh-save-resume", "executable_sha256": CLASSIC,
            "launch_checkpoints": 7, "save_checkpoints": 5, "bytes_preserved": True,
        })
        self.assertEqual(list(self.trace), ["title", "load-title-focused", "load-file-selected",
                                            "map-loaded", "zoom-in", "zoom-out", "rover-moved"])
        selected = [row["label"] for row in self.trace["load-title-focused"]["locations"]["buttons"]
                    if row["selected"]]
        self.assertEqual(selected, ["LOAD GAME"])
        selector = self.elements("load-file-selected")
        self.assertEqual(selector["load-title"]["label"], "LOAD")
        self.assertEqual(selector["selected-file"]["label"], "TRACE.SAV")
        self.assertTrue(selector["selected-file"]["selected"])

    def test_zoom_changes_painted_location_and_restores_initial_camera(self):
        normal, zoomed, returned = (self.elements(phase) for phase in ("map-loaded", "zoom-in", "zoom-out"))
        self.assertEqual(normal["bunker-caption"]["bounds"], [498, 183, 559, 192])
        self.assertEqual(zoomed["bunker-caption"]["bounds"], [530, 185, 591, 194])
        self.assertEqual(normal["bunker-project"]["bounds"], [478, 197, 577, 208])
        self.assertEqual(zoomed["bunker-project"]["bounds"], [510, 199, 609, 210])
        self.assertEqual({key: row for key, row in returned.items() if key != "minimap-water"},
                         {key: row for key, row in normal.items() if key != "minimap-water"})
        self.assertEqual([view["minimap-water"]["bounds"] for view in (normal, zoomed, returned)],
                         [[655, 472, 715, 503], [655, 473, 715, 503], [656, 472, 715, 502]])
        self.assertEqual([normal[key]["bounds"] for key in ("unit-pane", "tile-pane", "occupants")],
                         [[8, 403, 136, 591], [140, 403, 241, 532], [139, 535, 540, 591]])
        for key in ("campaign", "turn", "menu", "commlink", "minimap-land"):
            self.assertEqual(normal[key], zoomed[key])

    def test_zoom_preserves_every_native_actor_and_west_uses_the_saved_move(self):
        loaded = self.trace["map-loaded"]["world"]
        self.assertEqual(loaded, self.source["trace"][4]["world"])
        self.assertEqual(loaded, self.trace["zoom-in"]["world"])
        self.assertEqual(loaded, self.trace["zoom-out"]["world"])
        self.assertEqual((len(loaded["players"]), len(loaded["bases"]), len(loaded["units"])), (7, 6, 9))
        moved = self.trace["rover-moved"]["world"]
        self.assertEqual(moved["bases"], loaded["bases"])
        self.assertEqual(moved["units"][:2] + moved["units"][3:], loaded["units"][:2] + loaded["units"][3:])
        for world, position, spent in ((loaded, (28, 22), 3), (moved, (26, 22), 9)):
            rover = world["units"][2]
            self.assertEqual((rover["x"], rover["y"], rover["moves_spent"]), (*position, spent))
        map_elements = self.elements("rover-moved")
        self.assertEqual(map_elements["unit"]["label"], "SCOUT PATROL")
        self.assertEqual(map_elements["year"]["label"], "MISSION YEAR 2169")
        self.assertEqual(map_elements["credits-digits"]["label"], "91")

    def test_location_index_keeps_the_paint_and_native_tile_evidence(self):
        rows = list(walk_geometry(self.original, ("rectangle", "point")))
        rectangles = [row for row in rows if row[0] == "rectangle"]
        self.assertEqual(len(rectangles), 170)
        for _, _, _, _, space, (left, top, right, bottom) in rectangles:
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
        worlds = [row for row in rows if row[0] == "point" and row[4] == MAP_TILE]
        for phase, coordinate in (("map-loaded", [28, 22]), ("rover-moved", [26, 22])):
            self.assertTrue(any(row[3] == phase and row[5] == coordinate and row[1][-2] == "units"
                                for row in worlds))
