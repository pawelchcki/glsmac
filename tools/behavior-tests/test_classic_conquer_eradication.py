"""Verify the original Conquer outcome and its separately observed battles."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CASE = "classic-conquer-virgin-soil-and-gaian-eradication"
PREFIX = "classic-conquer-high-garden-land-capture"
PRESENTATION = ("SECRET PROJECT MOVIES.", "INTERLUDES.")


class ClassicConquerEradicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-conquer-eradication.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-conquer-eradication.json")
        cls.result = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.result["trace"]
        cls.checkpoints = {row["id"]: row for row in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def world(self, phase):
        return self.checkpoints[phase]["world"]

    def paint(self, phase):
        return self.checkpoints[phase]["locations"]

    def assert_click(self, phase, bounds, action_index=0):
        x, y = self.steps[phase]["actions"][action_index]
        x1, y1, x2, y2 = bounds
        self.assertTrue(x1 <= x < x2 and y1 <= y < y2, (phase, bounds))

    def test_exact_prefix_and_fresh_original_completions(self):
        prefix = UI / "observations/smac-gog-classic-conquer-capture.json"
        original = validate_observations(read_json(prefix), read_json(UI / "cases/classic-conquer-capture.json"))
        self.assertEqual(self.result["prefix"], {"case": PREFIX, "checkpoints": len(original[PREFIX]["trace"]),
                                                 "observation_sha256": hashlib.sha256(prefix.read_bytes()).hexdigest()})
        self.assertEqual(self.result["scenario_text_sha256"], self.case["input"]["scenario_text_sha256"])
        self.assertEqual(self.result["seed_readback"], {"crt": 1, "game": 1})
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.result["size"], self.result["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 33)
        self.assertEqual([(row["id"], row["view"]) for row in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])

    def test_original_presentation_controls_commit_and_persist_without_actor_change(self):
        base = self.world("objectives-after-first-capture")
        before = self.paint("audio-visual-settings")
        for index, name in enumerate(PRESENTATION):
            before_row, = [row for row in before["rows"] if row["label"] == name]
            self.assertTrue(before_row["checked"])
            self.assert_click("presentation-disabled", before_row["checkbox_bounds"], index)
        for phase in ("presentation-disabled", "presentation-verified"):
            rows = {row["label"]: row for row in self.paint(phase)["rows"]}
            self.assertFalse(any(rows[name]["checked"] for name in PRESENTATION))
            self.assertEqual(self.world(phase), base)
        self.assert_click("presentation-committed", self.paint("presentation-disabled")["controls"]["OK"]["painted_bounds"])
        self.assert_click("presentation-review-closed",
                          self.paint("presentation-verified")["controls"]["CANCEL"]["painted_bounds"])
        self.assertEqual(self.world("adjacent-dry-approach"), base)

    def test_original_capture_follows_combat_and_removes_the_other_gaian_actor(self):
        ready, defeated, captured = (self.world(phase) for phase in
                                      ("second-attack-ready", "virgin-soil-defender-defeated", "virgin-soil-captured"))
        stage = self.paint("adjacent-dry-approach")
        self.assertEqual((stage["tile"]["coordinates"], stage["terrain"]["label"]), ([24, 12], "ELEV: 416M"))
        self.assertEqual(self.paint("water-approach-surveyed")["terrain"]["label"], "OCEAN SHELF")
        self.assertEqual(self.paint("editor-back-off")["editor_deactivated"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        self.assertEqual(self.paint("defender-surveyed")["defender"]["owner"]["label"], "GAIAN")
        self.assertEqual(ready["units"][:-1], self.world("adjacent-dry-approach")["units"])
        self.assertEqual([len(w["units"]) for w in (ready, defeated, captured)], [10, 9, 8])
        self.assertEqual([w["players"][0]["base_slots"] for w in (ready, defeated, captured)], [[4], [4], []])
        gaian_positions = [[(row["x"], row["y"], row["home_slot"]) for row in w["units"] if row["owner"] == 1]
                           for w in (ready, defeated, captured)]
        self.assertEqual(gaian_positions, [[(23, 13, 4), (26, 14, 4)], [(26, 14, 4)], []])
        second_rover = [w["units"][-1] for w in (ready, defeated, captured)]
        self.assertEqual([(r["x"], r["y"], r["damage"], r["moves_spent"], r["home_slot"]) for r in second_rover],
                         [(24, 12, 0, 0, -1), (24, 12, 3, 3, -1), (23, 13, 0, 6, -1)])
        for phase in ("virgin-soil-defender-defeated", "virgin-soil-captured"):
            self.assertEqual(self.steps[phase]["actions"], ["KP_End"])
        battle = self.paint("virgin-soil-defender-defeated")
        self.assertEqual(battle["attacker"]["power"]["label"], "POWER: 7")
        self.assertEqual(battle["defender"]["destroyed"]["label"], "DESTROYED")
        self.assertEqual(battle["defender"]["power"]["label"], "POWER: 0")
        self.assertEqual([w["bases"][4]["owner"] for w in (ready, defeated, captured)], [1, 1, 5])
        self.assertEqual([w["bases"][4]["population"] for w in (ready, defeated, captured)], [1, 1, 1])
        self.assertEqual([w["bases"][4]["project_name"] for w in (ready, defeated, captured)],
                         ["Formers", "Scout Patrol", "Scout Patrol"])

    def test_eradicating_notice_and_city_readbacks(self):
        capture = self.paint("virgin-soil-captured")
        notice = self.paint("gaian-eradication-announced")
        self.assertEqual((capture["city"], capture["diverted_credits"]), ("Virgin Soil", 0))
        self.assertEqual((notice["faction"], notice["result"], notice["leader"], notice["leader_result"]),
                         ("Gaians", "eradicated", "Lady Deirdre", "captured"))
        self.assert_click("gaian-eradication-announced", capture["ok"]["bounds"])
        self.assert_click("captured-virgin-soil-support", notice["ok"]["bounds"])
        self.assertEqual(self.world("virgin-soil-captured"), self.world("gaian-eradication-announced"))
        for tab in ("resource", "support"):
            city = self.paint(f"captured-virgin-soil-{tab}")
            self.assertEqual(city["name"]["label"], "VIRGIN SOIL")
            self.assertTrue(city["tabs"][tab]["selected"])
            self.assertEqual(city["energy"], 178)
            self.assertEqual(city["project"]["label"], "SCOUT PATROL")
            self.assertEqual((len(city["citizens"]), city["stock"]["stock"], city["support"]["units"]), (1, 0, []))
            self.assertEqual((city["mineral_flow"]["intake"], city["mineral_flow"]["consumed"]), (2, 0))
            self.assertEqual([row["item"] for row in city["queue"]["rows"]], [None] * 8)
            self.assertTrue(city["stationed"]["flag"])

    def test_actual_objective_increment_and_scenario_victory_on_normal_turn(self):
        initial, final = (self.paint(phase) for phase in ("objectives-after-first-capture", "objectives-after-last-capture"))
        self.assertEqual((initial["counter"]["value"], final["counter"]["value"]), (2, 3))
        self.assertEqual(initial["counter"]["bounds"], final["counter"]["bounds"])
        self.assertEqual(final["campaign"]["year"]["label"], "MISSION YEAR 2169")
        self.assert_click("victory-turn-warning", self.paint("final-objectives-acknowledged")["turn_complete"]["bounds"])
        self.assertTrue(self.paint("victory-turn-warning")["warning"]["choices"]["cancel"]["selected"])
        prompt = self.paint("victory-turn-yes")
        self.assertTrue(prompt["warning"]["choices"]["yes"]["selected"])
        self.assert_click("scenario-victory", prompt["warning"]["ok"]["bounds"])
        result = self.paint("scenario-victory")
        self.assertEqual(result["title"]["label"], "VICTORY")
        self.assertEqual(result["leader"]["label"], "COLONEL SANTIAGO OF THE SPARTANS")
        self.assertEqual((result["outcome"], result["reason"]), ("scenario-victory", "Gaian faction wiped out"))
        self.assertEqual((result["year"]["label"], result["energy"]["amount"]), ("MISSION YEAR 2170", 178))
        prior, won = (self.world(phase) for phase in ("victory-turn-yes", "scenario-victory"))
        self.assertEqual(prior["players"], won["players"])
        self.assertEqual(prior["units"], won["units"])
        self.assertEqual(prior["bases"][:-1], won["bases"][:-1])
        self.assertEqual(prior["bases"][5]["project"], 2)
        self.assertEqual(won["bases"][5]["project"], 0)
        self.assertEqual(won["players"][0], {"slot": 1, "base_slots": [], "unit_slots": []})
        self.assertEqual(won["players"][4]["base_slots"], [0, 1, 2, 3, 4])
        self.assertEqual(won["players"][6]["base_slots"], [5])

    def test_all_player_rosters_and_actor_locations_are_bound(self):
        for checkpoint in self.trace:
            world = checkpoint["world"]
            self.assertEqual(world["map_dimensions"], [48, 48])
            self.assertEqual([row["slot"] for row in world["players"]], list(range(1, 8)))
            for kind, slots in (("bases", "base_slots"), ("units", "unit_slots")):
                collected = [slot for player in world["players"] for slot in player[slots]]
                if kind == "units":
                    collected.extend(world["native_unit_slots"])
                self.assertEqual(sorted(collected), list(range(len(world[kind]))))
                for actor in world[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertTrue(0 <= x < 48 and 0 <= y < 48)
                    self.assertEqual((x + y) % 2, 0)
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)
        result_tiles = self.world("scenario-victory")["focus_tiles"]
        self.assertEqual([(t["xy"], t["has_base"], t["has_unit"]) for t in result_tiles], [
            ([24, 12], False, False), ([23, 13], True, True), ([26, 14], False, False),
        ])


if __name__ == "__main__":
    unittest.main()
