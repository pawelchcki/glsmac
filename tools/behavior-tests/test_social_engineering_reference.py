from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


DIRECTORY = Path(__file__).with_name("ui")


class SocialEngineeringReferenceTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(DIRECTORY / "cases/social-engineering-politics.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-social-engineering-politics.json")
        self.outputs = validate_observations(self.record, self.suite)

    def trace(self, profile):
        case, = [case for case in self.suite["cases"] if case["input"]["profile"] == profile]
        return self.outputs[case["id"]]["checkpoints"]

    def test_both_profiles_cover_declared_actions_and_all_seven_factions(self):
        self.assertEqual(self.record["reference"]["contract"], "ui.social_engineering_politics.v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        profiles = self.record["reference"]["sources"]
        self.assertEqual(set(profiles), {"stock-ecology", "doctrine-loyalty"})
        stock, unlocked = profiles["stock-ecology"], profiles["doctrine-loyalty"]
        self.assertEqual(stock["gaian_original_sha256"], unlocked["gaian_original_sha256"])
        self.assertEqual(stock["map_sha256"], unlocked["map_sha256"])
        self.assertNotEqual(stock["gaian_fixture_sha256"], unlocked["gaian_fixture_sha256"])
        for case in self.suite["cases"]:
            points = self.outputs[case["id"]]["checkpoints"]
            self.assertEqual([point["action"] for point in points], ["initial", *case["input"]["actions"]])
            initial = points[0]
            for point in points:
                with self.subTest(case=case["id"], action=point["action"]):
                    self.assertEqual(point["world"], initial["world"])
                    self.assertEqual(point["world"]["turn"], 1)
                    self.assertEqual([p["id"] for p in point["world"]["players"]], list(range(1, 8)))
                    self.assertEqual({u["owner"] for u in point["world"]["units"]}, set(range(1, 8)))
                    self.assertEqual({b["owner"] for b in point["world"]["bases"]}, set(range(1, 8)))
                    self.assertEqual(set(point["factions"]), set("1234567"))
                    for owner in "234567":
                        self.assertEqual(point["factions"][owner], initial["factions"][owner])

    def test_stock_gaian_controls_keep_police_state_locked_despite_funding(self):
        initial, opened, clicked, canceled = self.trace("stock-ecology")
        self.assertEqual(initial["world"]["players"][0]["owned_tech_ids"], [6])
        self.assertEqual(initial["factions"]["1"]["energy"], 111)
        self.assertEqual(opened["politics_labels"], ["FRONTIER", None, None, None])
        self.assertEqual(opened["draft"], clicked["draft"])
        self.assertEqual(canceled["factions"], initial["factions"])

    def test_doctrine_loyalty_opens_draft_reset_cancel_and_confirm(self):
        points = self.trace("doctrine-loyalty")
        initial, opened, selected, reset, reselected, canceled, reopened, final_draft, confirmed, checked, closed = points
        self.assertEqual(initial["world"]["players"][0]["owned_tech_ids"], [43])
        self.assertEqual(initial["factions"]["1"]["energy"], 111)
        self.assertEqual(opened["politics_labels"], ["FRONTIER", "POLICE STATE", None, None])
        self.assertEqual(opened["draft"]["models"], [0, 0, 0, 0])
        self.assertEqual(selected["draft"]["models"], [1, 0, 0, 0])
        self.assertEqual(selected["draft"], reselected["draft"])
        self.assertEqual(selected["draft"], final_draft["draft"])
        self.assertEqual(opened["draft"], reset["draft"])
        self.assertEqual(opened["draft"], reopened["draft"])
        self.assertEqual(canceled["factions"], initial["factions"])
        self.assertEqual(confirmed["factions"]["1"]["energy"], 111)
        self.assertEqual(confirmed["factions"]["1"]["upheaval_cost_paid"], 0)
        self.assertEqual(confirmed["factions"]["1"]["models"], [0, 0, 0, 0])
        self.assertEqual(confirmed["factions"]["1"]["ratings"], initial["factions"]["1"]["ratings"])
        self.assertEqual(confirmed["factions"]["1"]["pending_ratings"], final_draft["draft"]["ratings"])
        self.assertEqual(confirmed["factions"]["1"]["pending_models"], [1, 0, 0, 0])
        self.assertEqual(checked["draft"]["models"], [1, 0, 0, 0])
        self.assertEqual(confirmed["factions"], closed["factions"])
