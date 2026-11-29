"""Check original Voice, Ascent preparation, and the two funding outcomes."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/transcendence-projects.json"
RECORD = UI / "observations/smacx-gog-2.0-transcendence-projects.json"


def balance(point):
    return point["diplomacy"]["relationships"]["player:1"]["energy"]


class TranscendenceProjectsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.short, cls.paid = ({point["id"]: point for point in output["trace"]} for output in cls.outputs.values())

    def test_original_provenance_and_all_player_coverage(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.transcendence_projects.v1")
        for case, trace in zip(self.suite["cases"], (self.short, self.paid), strict=True):
            self.assertEqual(list(trace), case["input"]["checkpoints"])
            self.assertEqual(trace["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 56])
            for point in trace.values():
                self.assertEqual(len(point["world"]["players"]), 7)
                self.assertEqual(len(point["diplomacy"]["relationships"]), 7)

    def test_original_picker_requires_voice_before_it_offers_ascent(self):
        for trace in (self.short, self.paid):
            before = trace["voice-picker"]["paint"]["native"]["items"]
            after = trace["ascent-picker"]["paint"]["native"]["items"]
            projects = {"THE VOICE OF PLANET", "THE ASCENT TO TRANSCENDENCE"}
            for offers, expected in ((before, "THE VOICE OF PLANET"), (after, "THE ASCENT TO TRANSCENDENCE")):
                labels = {" ".join(item["label"].split()).upper() for item in offers}
                self.assertEqual(labels & projects, {expected})
            self.assertEqual(trace["voice-production"]["world"]["bases"][0]["project_id"], -101)
            self.assertEqual(trace["ascent-production"]["world"]["bases"][0]["project_id"], -102)
            for step, expected in (("voice-article", "COST: 480"), ("ascent-linked-article", "COST: 1600"),
                                   ("voice-article-after-back", "COST: 480")):
                self.assertEqual(trace[step]["paint"]["cost"]["label"], expected)
            self.assertEqual(trace["voice-chronicle"]["paint"]["chronicle"]["year"], 2102)

    def test_original_pays_for_voice_and_builds_on_the_next_normal_turn(self):
        for trace in (self.short, self.paid):
            before = trace["voice-quote"]
            after = trace["voice-paid"]
            self.assertEqual(before["paint"]["price"], 7536)
            self.assertEqual(balance(before) - balance(after), 7536)
            self.assertEqual((before["world"]["bases"][0]["raw_minerals"], after["world"]["bases"][0]["raw_minerals"]),
                             (9, 480))
            self.assertEqual(trace["voice-built"]["world"]["turn"], 2)
            self.assertEqual(trace["voice-built"]["paint"]["event"]["label"], "BUILDS THE VOICE OF PLANET")

    def test_original_shortfall_offers_cancel_and_partial_payment(self):
        quote = self.short["ascent-quote"]
        self.assertEqual((quote["paint"]["price"], balance(quote)), (51168, 12466))
        self.assertEqual([row["id"] for row in quote["paint"]["choices"]], ["cancel", "partial"])
        self.assertEqual(self.short["ascent-unpaid"]["world"], self.short["ascent-production"]["world"])
        self.assertEqual(self.short["ascent-unpaid"]["diplomacy"], self.short["ascent-production"]["diplomacy"])

    def test_purchase_preserves_full_stock_through_the_intervening_notice_then_completes(self):
        quote, paid, notice, built, score = (
            self.paid[name] for name in ("ascent-quote", "ascent-paid", "voice-operational", "ascent-built",
                                         "transcendence-score"))
        self.assertEqual(quote["paint"]["price"], 51168)
        self.assertEqual((balance(quote), balance(paid)), (52466, 1298))
        self.assertEqual([point["world"]["bases"][0]["raw_minerals"] for point in (quote, paid, notice, built)],
                         [1, 1600, 1600, 1])
        self.assertEqual([point["world"]["turn"] for point in (paid, notice, built, score)], [2, 3, 3, 3])
        self.assertEqual(self.paid["ascent-chronicle"]["paint"]["chronicle"]["year"], 2103)
        self.assertEqual(score["paint"]["rows"][-1]["value"]["label"], "1536")

    def test_viewport_and_native_map_geometry_are_indexed(self):
        output = self.outputs["original-transcendence-completion"]
        hits = list(walk_geometry(output, ("rectangle", "point")))
        for kind, checkpoint, space, expected in (
            ("rectangle", "ascent-quote", VIEWPORT_SPACE, [212, 398, 809, 418]),
            ("rectangle", "ascent-chronicle", VIEWPORT_SPACE, [824, 747, 1024, 768]),
            ("point", "ascent-built", MAP_TILE, [19, 67]),
        ):
            with self.subTest(checkpoint=checkpoint):
                self.assertTrue(any((k, c, s, value) == (kind, checkpoint, space, expected)
                                    for k, _, _, c, s, value in hits))
