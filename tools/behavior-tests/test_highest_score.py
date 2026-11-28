"""Verify original Highest Score, faction filters, and Replay evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


class HighestScoreReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/highest-score.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-highest-score.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.board = cls.points["highest-score"]["paint"]

    def test_repeated_route_matches_the_frozen_affirmative_prefix(self):
        previous_suite = read_json(UI / "cases/resign-locations.json")
        previous_record = read_json(UI / "observations/smacx-gog-2.0-resign-locations.json")
        prefix = validate_observations(previous_record, previous_suite)[self.case["input"]["prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["map_sha256"], previous_record["reference"]["map_sha256"])
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual([(point["id"], point["input"]) for point in self.trace],
                         [(step["id"], step.get("click")) for step in self.case["input"]["steps"]])
        self.assertEqual(len(self.trace), 17)

    def test_score_cells_and_map_use_observed_original_bounds(self):
        board = self.board
        self.assertEqual(board["title"], {"label": "HIGHEST SCORE", "bounds": [439, 96, 598, 113]})
        self.assertEqual(board["title_bar"], [145, 95, 885, 116])
        self.assertEqual([row["label"] for row in board["headers"]], ["TOP 5 SCORES", "WORLD MAP", "SCORE ANALYSIS"])
        rows = board["ranked_cells"]
        self.assertEqual([row["rank"] for row in rows], [1, 2, 3, 4, 5])
        self.assertEqual([row["frame"] for row in rows],
                         [[147, 348, 412, 409], [147, 411, 412, 472], [147, 474, 412, 535],
                          [147, 537, 412, 598], [147, 600, 412, 661]])
        self.assertEqual([[line["label"] for line in row["lines"]] for row in rows],
                         [["LADY DEIRDRE", "GAIANS", "0%", "M.Y.2101"], [], [], [], []])
        self.assertEqual(board["world_map"], {
            "frame": [418, 348, 664, 471],
            "content": {"viewport_outline": [469, 429, 607, 466], "terrain_paint": [506, 447, 553, 458],
                        "green_marker": [530, 450, 536, 453]},
        })
        self.assertEqual(board["illustration_paint"], [424, 481, 657, 605])
        self.assertEqual(board["analysis_frame"], [667, 348, 885, 627])
        rows = [(row["label"]["label"], row["value"]["label"]) for row in board["analysis_rows"] if "value" in row]
        self.assertEqual(rows, [
            ("SECRET PROJECTS", "0"), ("TECHNOLOGIES", "1"), ("ENERGY RESERVES", "11"), ("POPULATION", "1"),
            ("DIFFICULTY", "CITIZEN"), ("ALPHA CENTAURI SCORE", "2"), ("ALPHA CENTAURI RATING", "0%"),
        ])

    def test_all_category_icons_show_live_tooltips(self):
        icons = self.board["category_icons"]
        self.assertEqual([icon["paint_bounds"] for icon in icons],
                         [[230, 136, 268, 183], [338, 140, 376, 179], [444, 138, 487, 182],
                          [564, 137, 582, 183], [657, 128, 704, 189], [770, 141, 809, 179]])
        expected = [
            ("HIGHEST SCORE", [196, 105, 301, 119]), ("HIGHEST TECH LEVEL SCORE", [265, 105, 447, 119]),
            ("HIGHEST ENERGY RESERVES SCORE", [350, 105, 578, 119]), ("HIGHEST POPULATION SCORE", [480, 105, 665, 119]),
            ("FASTEST CONQUEST SCORE", [592, 105, 768, 119]), ("FASTEST TRANSCENDENCE SCORE", [679, 105, 897, 119]),
        ]
        found = [point["paint"] for point in self.trace if point["view"] == "category"]
        self.assertEqual([(point["tooltip"]["label"], point["tooltip"]["frame"]) for point in found], expected)
        self.assertEqual([point["icon_delta"] for point in found],
                         [None, None, None, None, [653, 128, 708, 192], [758, 142, 813, 184]])
        for point, icon in zip(found, icons, strict=True):
            self.assertEqual(point["observed_icon"]["paint_bounds"], icon["paint_bounds"])

    def test_faction_selection_clears_the_empty_board_then_restores_gaia(self):
        expected = [
            "CHAIRMAN YANG OF THE HIVE", "PROVOST ZAKHAROV OF THE UNIVERSITY", "CEO MORGAN OF THE MORGANITES",
            "COLONEL SANTIAGO OF THE SPARTANS", "SISTER MIRIAM OF THE BELIEVERS",
            "BROTHER LAL OF THE PEACEKEEPERS", "LADY DEIRDRE OF THE GAIANS",
        ]
        points = [point["paint"] for point in self.trace if point["view"] == "faction"]
        self.assertEqual([point["tooltip"]["label"] for point in points], expected)
        self.assertEqual([icon["paint_bounds"] for icon in self.board["faction_icons"]],
                         [[158, 225, 228, 295], [265, 225, 335, 295], [372, 227, 442, 293],
                          [480, 241, 548, 282], [597, 235, 644, 287], [693, 226, 763, 294], [801, 232, 870, 289]])
        baseline = [entry["bright_pixels"] for entry in self.board["faction_icons"]]
        for index, point in enumerate(points[:-1], 1):
            self.assertIsNone(point["title"])
            self.assertIsNone(point["world_map"]["content"])
            self.assertIsNone(point["illustration_paint"])
            self.assertEqual(point["analysis_rows"], [])
            self.assertEqual([cell["lines"] for cell in point["ranked_cells"]], [[]] * 5)
            self.assertEqual([cell["frame"] for cell in point["ranked_cells"]],
                             [cell["frame"] for cell in self.board["ranked_cells"]])
            self.assertEqual(point["headers"], self.board["headers"])
            changed = [entry["bright_pixels"] for entry in point["faction_icons"]]
            self.assertEqual([i for i, pair in enumerate(zip(baseline, changed, strict=True)) if pair[0] != pair[1]],
                             [0, index])
            self.assertGreater(changed[index], baseline[index])
        self.assertEqual({key: value for key, value in points[-1].items() if key != "tooltip"}, self.board)

    def test_replay_samples_and_close_clear_the_native_active_world(self):
        start, sampled, end = (self.points[name] for name in ("replay-open", "replay-resample", "replay-close"))
        self.assertEqual(start["paint"], sampled["paint"])
        self.assertIsNone(sampled["input"])
        replay = start["paint"]
        self.assertEqual(replay["title"], {"label": "REPLAY: 2100", "bounds": [469, 93, 554, 106]})
        self.assertEqual(replay["map_paint"], [260, 139, 752, 600])
        self.assertEqual(len(replay["map_layers"]), 7)
        self.assertEqual([layer["pixels"] for layer in replay["map_layers"]],
                         [6912, 16992, 107712, 18432, 14976, 22320, 9216])
        self.assertEqual(replay["close"]["bounds"], [115, 661, 909, 681])
        self.assertEqual(self.board["close"]["bounds"], [667, 632, 885, 664])
        self.assertEqual([(row["label"], row["selected"]) for row in end["paint"]],
                         [("START GAME", True), ("QUICK START", False), ("SCENARIO", False),
                          ("LOAD GAME", False), ("MULTIPLAYER", False), ("VIEW CREDITS", False), ("EXIT GAME", False)])
        for point in self.trace[:-1]:
            self.assertEqual(point["native"], {"turn": 1, "modal_flag": 1, "human_mask": 2, "alive_mask": 255,
                                               "base_count": 7, "unit_count": 7})
        self.assertEqual(end["native"], {"turn": 0, "modal_flag": 1, "human_mask": 2, "alive_mask": 1,
                                         "base_count": 0, "unit_count": 0})
        world = self.output["prefix"]["world"]
        self.assertEqual({row["id"] for row in world["players"]}, set(range(1, 8)))
