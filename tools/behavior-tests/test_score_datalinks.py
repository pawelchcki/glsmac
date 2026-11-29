"""Check original Score Datalinks paint, native nesting, and both return controls."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/score-datalinks.json"
RECORD = UI / "observations/smacx-gog-2.0-score-datalinks.json"


class ScoreDatalinksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.suite = read_json(CASES)
        cls.output, = validate_observations(cls.record, cls.suite).values()
        cls.trace = cls.output["trace"]

    def test_exact_original_provenance_and_route(self):
        case, = self.suite["cases"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.score_datalinks.v1")
        self.assertEqual([point["id"] for point in self.trace], case["input"]["checkpoints"])

    def test_original_score_opens_scoring_and_nests_then_closes_for_both_inputs(self):
        self.assertEqual([point["registry"]["modal_state"] for point in self.trace], [1, 2, 1, 2, 1])
        self.assertEqual([point["registry"]["content"]["widgets"][0]["subtree_visible"] for point in self.trace],
                         [False, True, False, True, False])
        self.assertEqual([len(point["registry"]["lower_hud_widgets"]) for point in self.trace],
                         [119, 111, 119, 111, 119])
        self.assertEqual([len(point["registry"]["content"]["widgets"]) for point in self.trace], [12] * 5)
        for point in self.trace[1::2]:
            paint = point["paint"]
            self.assertEqual((paint["library"]["title"], paint["article"]["title"]),
                             ("ADVANCED CONCEPTS", "SCORING"))
            self.assertEqual(len(paint["article"]["text_lines"]), 11)
            self.assertEqual(paint["library"]["selected_rows"], [[145, 174, 319, 190]])
            self.assertEqual(len(paint["category_controls"]), 16)
            self.assertEqual(point["native"]["list"]["list"], {"count": 15, "top": 0, "visible_row_slots": 26})
            self.assertEqual((point["native"]["list"]["category"], point["native"]["list"]["article"]), (1, 4))
            self.assertEqual([control["label"] for control in paint["category_controls"] if control["selected"]],
                             ["ADVANCED CONCEPTS"])

    def test_back_and_exit_restore_identical_original_score_and_preserve_the_world(self):
        score = self.trace[0]
        for point in self.trace:
            self.assertEqual(point["native"]["world"], score["native"]["world"])
            self.assertEqual(point["native"]["markets"], score["native"]["markets"])
            self.assertEqual(point["native"]["diplomacy"]["relationships"],
                             score["native"]["diplomacy"]["relationships"])
            self.assertEqual(len(point["native"]["world"]["players"]), 7)
        for point in self.trace[::2]:
            self.assertEqual(point["paint"], score["paint"])
            self.assertEqual(point["native"], score["native"])
            self.assertEqual(point["paint"]["rows"][-1]["value"]["label"], "873")

    def test_original_geometry_retains_viewport_registry_and_actor_spaces(self):
        geometry = list(walk_geometry(self.output, ("rectangle", "point")))
        for kind, checkpoint, space, position in (
            ("rectangle", "scoring-before-back", VIEWPORT_SPACE, [264, 502, 510, 522]),
            ("rectangle", "scoring-before-exit", VIEWPORT_SPACE, [514, 502, 760, 522]),
            ("rectangle", "scoring-before-exit", "original-datalinks-registry-projection", [514, 502, 760, 522]),
            ("rectangle", "score-after-exit", VIEWPORT_SPACE, [265, 510, 511, 530]),
            ("point", "scoring-before-back", MAP_TILE, [19, 67]),
        ):
            with self.subTest(checkpoint=checkpoint, position=position):
                self.assertTrue(any((k, c, s, p) == (kind, checkpoint, space, position)
                                    for k, _, _, c, s, p in geometry))
