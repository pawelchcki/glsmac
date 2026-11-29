"""Check original Economic Victory score, moving presentation, and return routes."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/energy-market-ending.json"
RECORD = UI / "observations/smacx-gog-2.0-energy-market-ending.json"
PREFIX_CASES = UI / "cases/energy-market-victory.json"
PREFIX_RECORD = UI / "observations/smacx-gog-2.0-energy-market-victory.json"


class EconomicEndingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.suite = read_json(CASES)
        outputs = validate_observations(cls.record, cls.suite)
        cls.leave, cls.continue_playing = (outputs[case["id"]] for case in cls.suite["cases"])

    def test_original_repeats_share_all_six_common_end_steps(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.energy_market_ending.v1")
        for output, case in zip((self.leave, self.continue_playing), self.suite["cases"], strict=True):
            self.assertEqual([point["id"] for point in output["trace"]], case["input"]["checkpoints"])
        common = self.leave["trace"][:-1]
        self.assertEqual(common, self.continue_playing["trace"][:6])
        prefix, = validate_observations(read_json(PREFIX_RECORD), read_json(PREFIX_CASES)).values()
        world = prefix["trace"][-1]["world"]
        for point in common:
            native = point["native"]
            self.assertEqual(native["world"], world)
            self.assertEqual(len(native["diplomacy"]["relationships"]), 7)
            self.assertEqual((native["base_count"], native["unit_count"]), (7, 13))

    def test_credits_entry_and_replay_record_original_paint(self):
        credits, _, _, _, replay, _ = self.leave["trace"][:6]
        motion = credits["paint"]
        self.assertEqual(motion["heading_ink_span"], [75, 381])
        self.assertEqual(motion["heading_band_bounds"], [[65, 515, 401, 601]])
        map_paint = replay["paint"]
        self.assertTrue(map_paint["observed_earlier_year"])
        self.assertEqual(map_paint["title"]["year"], 2120)
        self.assertEqual(len({tuple(layer["rgb"]) for layer in map_paint["map_layers"]}), 7)
        self.assertTrue(all(layer["pixels"] > 0 for layer in map_paint["map_layers"]))

    def test_report_archives_and_highest_score_retain_the_original_result(self):
        _, score, archives, highest, _, _ = self.leave["trace"][:6]
        self.assertEqual([(row["label"]["label"], row["value"]["label"]) for row in score["paint"]["rows"]],
                         [("POPULATION", "+1"), ("TECHNOLOGY", "+4"), ("ECONOMIC VICTORY", "+1158"),
                          ("RARE LIFE FORMS -25%", "-290"), ("ALPHA CENTAURI SCORE", "873")])
        self.assertEqual(archives["paint"]["rating"]["label"], "ALPHA CENTAURI RATING: 32%")
        board = highest["paint"]
        self.assertEqual(board["ranks"][0]["mission_year"]["label"], "2121")
        self.assertEqual([row["value"]["label"] for row in board["analysis"][-2:]], ["873", "32%"])

    def test_final_choices_release_world_or_allow_an_ordinary_next_turn(self):
        default = self.leave["trace"][-2]["paint"]["choices"]
        selected, returned, next_year = self.continue_playing["trace"][-3:]
        self.assertEqual([row["selected"] for row in default], [True, False])
        self.assertEqual([row["selected"] for row in selected["paint"]["choices"]], [False, True])
        self.assertEqual(returned["native"]["turn"], 21)
        self.assertEqual(next_year["native"]["turn"], 22)
        self.assertEqual(next_year["paint"]["mission_year"]["label"], "MISSION YEAR 2122")
        self.assertEqual(next_year["paint"]["displayed_energy"]["value"], 20)
        main = self.leave["trace"][-1]
        self.assertEqual((main["native"]["turn"], main["native"]["base_count"], main["native"]["unit_count"]), (0, 0, 0))
        self.assertEqual(main["native"]["modal_flag"], 1)
        self.assertEqual([row["label"] for row in main["paint"] if row["selected"]], ["START GAME"])

    def test_original_ending_geometry_resolves_to_viewport_and_map_spaces(self):
        hits = list(walk_geometry(self.continue_playing, ("rectangle", "point")))
        for kind, checkpoint, space, value in (
            ("rectangle", "score", VIEWPORT_SPACE, [265, 510, 511, 530]),
            ("rectangle", "archives", VIEWPORT_SPACE, [768, 649, 888, 669]),
            ("rectangle", "highest-score", VIEWPORT_SPACE, [667, 632, 885, 664]),
            ("rectangle", "replay", VIEWPORT_SPACE, [115, 661, 909, 681]),
            ("rectangle", "game-over", VIEWPORT_SPACE, [183, 442, 838, 462]),
            ("point", "continue-next-year", MAP_TILE, [19, 67]),
        ):
            with self.subTest(checkpoint=checkpoint):
                self.assertTrue(any((k, c, s, v) == (kind, checkpoint, space, value)
                                    for k, _, _, c, s, v in hits))
