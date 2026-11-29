"""Check the original Classic queued facility and next-project readbacks."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
TANKS = "RECYCLING TANKS"
FORMERS = "FORMERS"


class ClassicQueuedFacilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-queued-facility.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-queued-facility.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry["paint"] for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_fresh_repeat_and_exact_scout_setup(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 62)
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-city-governor-turn.json"),
                                        read_json(UI / "cases/classic-city-governor-turn.json"))
        setup = earlier[self.case["input"]["setup_prefix"]]
        self.assertEqual(self.output["prefix"], setup["prefix"])
        self.assertEqual(self.trace[:22], setup["trace"][:22])
        self.assertEqual([(entry["id"], entry["view"]) for entry in self.trace[22:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["preserved"],
                         {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True})

    def test_original_discovery_exposes_facility_and_first_queue_position(self):
        before = self.points["biogenetics-available"]["row"]
        focused = self.points["biogenetics-focused"]
        discovered = self.points["biogenetics-discovered"]["row"]
        self.assertEqual((before["name"]["label"], before["status"]["label"], before["selected"]),
                         ("BIOGENETICS", "AVAILABLE", False))
        self.assertEqual(focused["row"]["bounds"], [126, 422, 876, 438])
        self.assertTrue(focused["row"]["selected"])
        self.assertEqual(discovered["status"]["label"], "DISCOVERED")
        self.inside("biogenetics-focused", before["bounds"])
        self.inside("biogenetics-breakthrough", focused["buttons"]["toggle"]["bounds"])
        report = self.points["biogenetics-breakthrough"]
        self.assertEqual([entry["label"] for entry in report["facilities"]["rows"]],
                         [TANKS, "THE HUMAN GENOME PROJECT"])
        self.inside("biogenetics-discovered", report["ok"]["bounds"])
        picker = self.points["tanks-focused"]
        self.assertEqual(picker["card_focus"], 3)
        self.assertEqual(picker["cards"][3]["option"]["label"], TANKS)
        self.inside("tanks-focused", self.points["queue-opens-with-tanks"]["cards"][3]["bounds"])
        self.inside("tanks-inserted", picker["buttons"]["insert"]["bounds"])
        first = self.points["tanks-inserted"]["queue"]["rows"][0]
        self.assertEqual(first, {
            "slot": 1, "item": TANKS,
            "label": {"label": "1. RECYCLING", "truncated": True, "bounds": [149, 602, 232, 611]},
        })
        self.assertEqual(self.points["waiting-cities"]["queue"]["waiting"], [TANKS, FORMERS])

    def test_scout_promotes_tanks_and_real_editor_stages_only_the_threshold(self):
        self.assertEqual(self.points["scout-report"]["row"]["production"]["stock"], 11)
        first_turn = self.points["scout-finished"]
        self.assertEqual(first_turn["completion"]["label"],
                         "GAIA'S LANDING BUILDS SCOUT PATROL. 2 ITEMS LEFT IN PRODUCTION QUEUE.")
        self.assertEqual(first_turn["year"]["label"], "MISSION YEAR 2102")
        mid = self.points["promoted-tanks-city"]
        self.assertEqual(mid["project"]["label"], TANKS)
        self.assertEqual(mid["queue"]["waiting"], [FORMERS])
        self.assertEqual([item["label"] for item in mid["facilities"]["rows"]], ["HEADQUARTERS"])
        self.assertEqual(self.points["promoted-tanks-report"]["row"]["stock"],
                         {"amount": 2, "cost": 40, "bounds": [730, 74, 760, 85]})
        for identity, value in (("before-threshold", 2), ("threshold-draft", 41), ("threshold-reread", 41)):
            self.assertEqual(self.points[identity]["field"]["value"], value)
        self.inside("threshold-applied", self.points["threshold-draft"]["field"]["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["threshold-editor-off"]["editor_off"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        active_editor = self.points["threshold-editor-active"]["editor"]
        self.assertEqual(active_editor["editing"]["label"], "EDITING: ELEVATIONS")
        self.assertEqual(active_editor["file_bounds"], [578, 595, 671, 604])
        self.assertEqual(self.points["facility-ready-report"]["row"]["stock"],
                         {"amount": 41, "cost": 40, "bounds": [730, 74, 767, 85]})
        self.assertEqual(self.points["facility-ready-city"]["queue"]["waiting"], [FORMERS])

    def test_second_normal_turn_facility_notice_and_archive_controls(self):
        for stem, confirmed in (("scout-turn", "scout-finished"), ("facility-turn", "tanks-complete-popup")):
            warning = self.points[f"{stem}-warning"]["dialog"]
            affirmative = self.points[f"{stem}-yes"]["dialog"]
            self.assertTrue(warning["choices"]["cancel"]["selected"])
            self.assertTrue(affirmative["choices"]["yes"]["selected"])
            self.inside(f"{stem}-yes", warning["choices"]["yes"]["bounds"])
            self.inside(confirmed, affirmative["ok"]["bounds"])
        popup = self.points["tanks-complete-popup"]
        self.assertEqual(popup["year"]["label"], "MISSION YEAR 2103")
        self.assertEqual(" ".join(line["label"] for line in popup["notice"]),
                         "GAIA'S LANDING BUILDS RECYCLING TANKS. 1 ITEM LEFT IN PRODUCTION QUEUE.")
        self.assertEqual([choice["label"]["label"] for choice in popup["choices"]], ["ZOOM TO BASE CONTROL", "PROCEED"])
        self.assertEqual([choice["selected"] for choice in popup["choices"]], [True, False])
        self.assertEqual(popup["buttons"]["ok"]["bounds"], [514, 472, 838, 492])
        self.assertEqual(self.steps["facility-archive-detail"]["actions"], ["Enter"])
        detail = self.points["facility-archive-detail"]["button"]
        overview = self.points["facility-archives"]["button"]
        self.assertEqual([detail["glyph"]["label"], overview["glyph"]["label"]], ["BACK", "CLOSE"])
        self.inside("facility-archives", detail["bounds"])
        self.inside("installed-city", overview["bounds"])

    def test_whole_city_finishes_facility_and_promotes_formers(self):
        before = self.points["promoted-tanks-city"]
        for identity in ("installed-city", "installed-support"):
            point = self.points[identity]
            self.assertEqual(point["year"]["label"], "M.Y. 2103")
            self.assertEqual(point["project"]["label"], FORMERS)
            self.assertEqual(point["queue"]["waiting"], [])
            self.assertEqual([row["item"] for row in point["queue"]["rows"]], [None] * 8)
            self.assertEqual([entry["label"] for entry in point["facilities"]["rows"]], ["HEADQUARTERS", TANKS])
            self.assertEqual(point["facilities"]["rows"][1]["bounds"], [720, 140, 808, 151])
            self.assertEqual(point["intake_changes"], {"nutrients": 1, "minerals": 1, "energy": 1})
            grid = point["stock_grid"]
            self.assertEqual(grid["stock"], 2)
            self.assertEqual((len(grid["cells"]), [cell["index"] for cell in grid["cells"] if cell["filled"]]),
                             (20, [1, 2]))
            self.assertEqual(point["roster"], before["roster"])
            self.assertFalse(point["governor"]["governor"]["enabled"])
        after = self.points["installed-city"]
        self.assertEqual(after["population"], before["population"])
        self.assertEqual(after["inhabitants"], before["inhabitants"])
        self.assertTrue(self.points["installed-support"]["tabs"]["support"]["selected"])
        row = self.points["formers-report"]["row"]
        self.assertEqual((row["project"]["label"], row["status"]["label"]), (FORMERS, "GOVERNOR OFF"))
        self.assertEqual(row["stock"], {"amount": 2, "cost": 20, "bounds": [737, 74, 767, 85]})
        self.assertEqual(self.points["facility-route-closed"]["units"], self.points["scout-finished"]["units"])


if __name__ == "__main__":
    unittest.main()
