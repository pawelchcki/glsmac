"""Check the original Classic Headquarters relocation and both-city readbacks."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
HQ = "HEADQUARTERS"


class ClassicHeadquartersRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-headquarters-relocation.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-headquarters-relocation.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry["paint"] for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        cls.founding = validate_observations(
            read_json(UI / "observations/smac-gog-classic-governor-base-scope.json"),
            read_json(UI / "cases/classic-governor-base-scope.json"),
        )[cls.case["input"]["founding_prefix"]]

    def assert_click_inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_two_fresh_games_reuse_exact_two_city_founding(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 44)
        self.assertEqual(self.output["prefix"], self.founding["prefix"])
        self.assertEqual(self.trace[:12], self.founding["trace"][:12])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[12:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["preserved"], {"pre_turn_treasury": True, "origin_tile": True,
                                                    "city_map_caption_bounds": True})

    def test_relocation_is_selected_with_the_ordinary_production_card(self):
        start, selected = (self.points[id] for id in ("change-project", "relocate-highlighted"))
        self.assertEqual((start["focus"], selected["focus"]), (0, 3))
        card = selected["cards"][3]
        self.assertEqual(card["option"]["label"], "(RELOCATE) HEADQUARTERS")
        self.assertEqual(card["option"]["effect"]["label"], "EFFICIENCY")
        self.assertEqual(card["bounds"], [581, 69, 713, 174])
        self.assert_click_inside("relocate-highlighted", start["cards"][3]["bounds"])
        self.assert_click_inside("grove-building-hq", selected["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["grove-building-hq"]["project"]["label"], HQ)
        self.assertEqual(self.points["grove-building-hq"]["facilities"]["rows"], [])
        self.assertEqual(self.points["gaia-original-hq"]["facilities"]["rows"][0]["label"], HQ)

    def test_editor_only_changes_grove_threshold_and_ends_before_turn(self):
        for identity, amount in (("mineral-opening", 10), ("mineral-draft", 51), ("mineral-reread", 51)):
            self.assertEqual(self.points[identity]["field"]["value"], amount)
        self.assert_click_inside("mineral-confirmed", self.points["mineral-draft"]["field"]["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["editor-off"]["editor_off"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        for identity, stock in (("starting-stocks", 10), ("ready-while-editing", 51), ("both-ready-report", 51)):
            source, receiver = self.points[identity]["rows"]
            self.assertEqual((source["stock"]["amount"], source["stock"]["cost"]), (12, 20))
            self.assertEqual((receiver["stock"]["amount"], receiver["stock"]["cost"]), (stock, 50))
            self.assertGreater(source["turns"]["amount"], 0)
            self.assertEqual(receiver["turns"]["amount"], 20 if stock == 10 else 0)
        self.assertTrue(self.points["warning"]["dialog"]["choices"]["cancel"]["selected"])
        yes = self.points["confirm-turn-focus"]["dialog"]
        self.assertTrue(yes["choices"]["yes"]["selected"])
        self.assert_click_inside("hq-completion", yes["ok"]["bounds"])

    def test_ordinary_completion_notice_then_archives_and_map(self):
        popup = self.points["hq-completion"]
        self.assertEqual(popup["notice"], {"label": "TEST GROVE BUILDS HEADQUARTERS.",
                                           "bounds": [389, 293, 612, 308]})
        self.assertEqual(popup["year"]["label"], "MISSION YEAR 2102")
        self.assertEqual([(choice["label"]["label"], choice["selected"]) for choice in popup["choices"]],
                         [("ZOOM TO BASE CONTROL", True), ("PROCEED", False)])
        detail = self.points["first-facility-detail"]["button"]
        overview = self.points["first-facility-overview"]["button"]
        self.assertEqual([detail["glyph"]["label"], overview["glyph"]["label"]], ["BACK", "CLOSE"])
        self.assert_click_inside("first-facility-overview", detail["bounds"])
        self.assert_click_inside("grove-during-upkeep", overview["bounds"])
        before, after = (self.points[id] for id in ("turn-ready-map", "after-upkeep-map"))
        self.assertEqual([p["name"] for p in before["cities"]], [p["name"] for p in after["cities"]])
        self.assertEqual([p["project"]["label"] for p in before["cities"]], ["FORMERS", HQ])
        self.assertEqual(after["cities"][1]["project"], {"label": "STOCKPILE ENERGY", "bounds": [-20, 14, 77, 25]})
        self.assertEqual(after["notice"]["label"], popup["notice"]["label"])

    def test_switch_moves_only_visible_hq_and_report_rereads_both_cities(self):
        old, new = (self.points[id] for id in ("gaia-without-hq", "grove-reopened-hq"))
        self.assertEqual(old["facilities"]["rows"], [])
        self.assertEqual(new["facilities"]["rows"], [{"label": HQ, "bounds": [720, 126, 794, 137]}])
        self.assertEqual(new["facilities"], self.points["grove-during-upkeep"]["facilities"])
        for point, stationed in ((old, 1), (new, 0)):
            self.assertEqual(point["year"]["label"], "M.Y. 2102")
            self.assertEqual(point["population"]["amount"], 1)
            self.assertEqual([row["item"] for row in point["queue"]["rows"]], [None] * 8)
            self.assertEqual((len(point["stationed"]), point["supported_count"]), (stationed, 0))
            self.assertFalse(point["governor"]["governor"]["enabled"])
        self.assertEqual(old["minerals_grid"]["stock"], 14)
        source, receiver = self.points["both-after-report"]["rows"]
        self.assertEqual([(row["project"]["label"], row["stock"]["amount"], row["stock"]["cost"])
                          for row in (source, receiver)], [("FORMERS", 14, 20), ("STOCKPILE ENERGY", 0, 0)])
        before_source, before_receiver = self.points["both-ready-report"]["rows"]
        self.assertEqual(before_source["city_icon"][2] - before_source["city_icon"][0], 34)
        self.assertEqual(source["city_icon"][2] - source["city_icon"][0], 26)
        self.assertEqual(before_receiver["city_icon"][2] - before_receiver["city_icon"][0], 26)
        self.assertEqual(receiver["city_icon"][2] - receiver["city_icon"][0], 34)
        self.assertEqual([row["stock"] for row in self.points["report-reread"]["rows"]],
                         [source["stock"], receiver["stock"]])


if __name__ == "__main__":
    unittest.main()
