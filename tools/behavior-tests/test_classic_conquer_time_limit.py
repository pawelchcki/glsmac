"""Verify the original Classic Conquer deadline and post-defeat consequences."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-conquer-final-year-defeat-and-replay"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicConquerTimeLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-conquer-time-limit.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-conquer-time-limit.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, phase, bounds):
        x, y = self.steps[phase]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (phase, bounds))

    def test_original_affirmative_route_binds_stock_launch(self):
        source = UI / "observations/smac-gog-classic-conquer-capture.json"
        prefix = validate_observations(read_json(source), read_json(UI / "cases/classic-conquer-capture.json"))
        launch = self.output["launch"]
        self.assertEqual(launch["case"], self.case["input"]["launch_prefix"])
        self.assertEqual(launch["checkpoints"], 8)
        self.assertEqual(launch["observation_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(prefix[launch["case"]]["trace"][7]["id"], "editor-warning")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual(self.output["scenario_text_sha256"], self.case["input"]["scenario_text_sha256"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 18)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(point["id"], point["view"]) for point in self.steps.values()])

    def test_final_year_commit_preserves_other_measured_parameters_and_roster(self):
        stock, draft, reopened = (self.paint(phase) for phase in
                                   ("stock-scenario-parameters", "draft-final-year", "final-year-reread"))
        for report, value in ((stock, 2500), (draft, 2170), (reopened, 2170)):
            rows = report["rows"]
            self.assertEqual([row["entry"]["value"] for row in rows[:6]], [3, 3, 100, 100, 2100, value])
            self.assertEqual(rows[5]["label"]["label"], "FINAL YEAR OF SCENARIO:")
            self.assertEqual(len(rows), 7)
            self.assertEqual(report["campaign"]["year"]["label"], "MISSION YEAR 2169")
        self.assertIsNone(draft["rows"][5]["entry"]["selection"])
        self.assertTrue(reopened["rows"][5]["entry"]["selection"])
        self.assertEqual(stock["rows"][:5] + stock["rows"][6:], reopened["rows"][:5] + reopened["rows"][6:])
        self.assert_click("draft-final-year", stock["rows"][5]["entry"]["selection"])
        self.assert_click("final-year-committed", draft["ok"]["bounds"])
        self.assert_click("editor-disabled", reopened["cancel"]["bounds"])
        self.assertEqual(self.paint("editor-disabled")["editor_deactivated"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        initial = self.world("editor-active")
        for point in self.trace[:10]:
            self.assertEqual(point["world"], initial)

    def test_ordinary_end_turn_reaches_deadline_and_distinct_defeat_score(self):
        counter = self.paint("objectives-before-deadline")["counter"]
        self.assertEqual(counter["amount"], 1)
        self.assert_click("deadline-turn-warning", self.paint("deadline-ready-map")["turn_complete"]["bounds"])
        self.assertTrue(self.paint("deadline-turn-warning")["warning"]["choices"]["cancel"]["selected"])
        confirm = self.paint("deadline-turn-yes")["warning"]
        self.assertTrue(confirm["choices"]["yes"]["selected"])
        self.assert_click("end-of-scenario", confirm["ok"]["bounds"])
        end = self.paint("end-of-scenario")
        self.assertEqual((end["title"]["label"], end["year"]["label"]), ("END OF SCENARIO", "M.Y. 2170"))
        self.assertEqual((end["campaign"]["year"]["label"], end["campaign"]["energy"]["amount"]),
                         ("MISSION YEAR 2170", 91))
        self.assert_click("spartan-defeat-score", end["ok"]["bounds"])
        score = self.paint("spartan-defeat-score")
        self.assertEqual(score["title"]["label"], "SPARTAN ALPHA CENTAURI SCORE")
        self.assertEqual([(row["label"]["label"], row["value"]["label"]) for row in score["rows"]],
                         [("1 OBJECTIVES ACHIEVED", "+100"), ("ALPHA CENTAURI SCORE", "100")])
        self.assertEqual((score["defeat"]["label"], score["editor_mark"]["label"]), ("DEFEAT!", "CHEATED!"))
        self.assertEqual([row["index"] for row in score["icons"] if row["selected"]], [6])

    def test_score_opens_replay_and_original_continue_restores_same_map(self):
        self.assert_click("deadline-replay", self.paint("spartan-defeat-score")["close"]["bounds"])
        replay = self.paint("deadline-replay")
        self.assertEqual(replay["year"], 2169)
        self.assertEqual(replay["title"]["label"], "REPLAY: 2169")
        self.assertEqual(len(replay["map_layers"]), 3)
        for layer in replay["map_layers"]:
            self.assertGreater(layer["pixels"], 0)
            self.assertTrue(layer["bounds"])
        replay_point = self.points["deadline-replay"]
        self.assertNotIn("world", replay_point)
        self.assertEqual(replay_point["replay_runtime"], {"map_dimensions": [48, 48], "base_count": 13, "unit_count": 9})
        self.assert_click("game-over", replay["close"]["bounds"])
        initial, chosen = self.paint("game-over"), self.paint("continue-selected")
        self.assertEqual(initial["title"]["label"], "GAME OVER, MAN!")
        self.assertIn("NO FURTHER SCORE", initial["message"]["label"])
        self.assertEqual([row["selected"] for row in initial["choices"]], [True, False])
        self.assertEqual([row["selected"] for row in chosen["choices"]], [False, True])
        self.assert_click("continue-selected", initial["choices"][1]["bounds"])
        self.assert_click("returned-to-scenario", chosen["ok"]["bounds"])
        self.assertEqual(self.paint("returned-to-scenario")["campaign"]["year"]["label"], "MISSION YEAR 2170")
        self.assertEqual(self.paint("objectives-after-continuation")["counter"], self.paint("objectives-before-deadline")["counter"])
        self.assertEqual(self.paint("continued-map")["tile"]["coordinates"], [30, 22])

    def test_all_actor_locations_and_both_gaian_targets_survive(self):
        initial = self.world("objectives-before-deadline")
        ending = self.world("end-of-scenario")
        self.assertEqual((len(ending["bases"]), len(ending["units"])), (6, 9))
        self.assertEqual(initial["players"], ending["players"])
        self.assertEqual(initial["units"], ending["units"])
        self.assertEqual(initial["bases"][:-1], ending["bases"][:-1])
        self.assertEqual(ending["players"][0]["base_slots"], [1, 4])
        objectives = [base for base in ending["bases"] if base["owner"] == 1]
        self.assertEqual([(row["name"], row["x"], row["y"], row["population"]) for row in objectives],
                         [("Gaia's High Garden", 28, 12, 2), ("Virgin Soil", 23, 13, 1)])
        self.assertEqual((initial["bases"][5]["project"], ending["bases"][5]["project"]), (2, 0))
        for point in self.trace[10:]:
            if point["view"] != "replay":
                self.assertEqual(point["world"], ending, point["id"])
        for point in self.trace:
            if "world" not in point:
                continue
            roster = point["world"]
            self.assertEqual(roster["map_dimensions"], [48, 48])
            self.assertEqual([player["slot"] for player in roster["players"]], list(range(1, 8)))
            for kind, slots in (("bases", "base_slots"), ("units", "unit_slots")):
                covered = [slot for player in roster["players"] for slot in player[slots]]
                if kind == "units":
                    covered.extend(roster["native_unit_slots"])
                self.assertEqual(sorted(covered), list(range(len(roster[kind]))))
                for actor in roster[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
