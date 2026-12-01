"""Verify the original Classic Play-by-Email local transfer of the Dogpile turn file."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-dogpile-pbem-hive-to-spartan"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicPBEMTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-pbem-transfer.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-pbem-transfer.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        spec = cls.case["input"]
        cls.steps = {step["id"]: step for step in (*spec["sender_steps"], *spec["recipient_steps"])}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds):
        action = self.steps[identity]["actions"][0]
        x, y = action["double"] if isinstance(action, dict) else action
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_original_repetitions_bind_stock_dogpile_setup_and_first_turn(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 18)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        setup, spec = self.output["setup"], self.case["input"]
        path = UI / "observations/smac-gog-classic-hotseat-dogpile.json"
        cases = read_json(UI / "cases/classic-hotseat-dogpile.json")
        prior = validate_observations(read_json(path), cases)[spec["setup_case"]]
        self.assertEqual(setup["checkpoints"], 21)
        self.assertEqual(setup["scenario_sha256"], prior["scenario_sha256"])
        self.assertEqual(setup["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        rounds = read_json(UI / "cases/classic-hotseat-dogpile-round.json")
        evidence = read_json(UI / "observations/smac-gog-classic-hotseat-dogpile-round.json")
        baseline = {row["id"]: row["locations"]
                    for row in validate_observations(evidence, rounds)[spec["round_case"]]["trace"]}
        for identity, step in self.steps.items():
            if "matches_round" in step:
                self.assertEqual(self.paint(identity), baseline[step["matches_round"]])

    def test_confirmed_hive_turn_reaches_covered_spartan_before_saving(self):
        warning, yes = (self.paint(identity) for identity in ("sender-turn-warning", "sender-turn-warning-yes"))
        self.assertEqual([choice["selected"] for choice in warning["choices"]], [True, False])
        self.assertEqual([choice["selected"] for choice in yes["choices"]], [False, True])
        self.assert_click("sender-turn-warning-yes", warning["choices"][1]["bounds"])
        self.assert_click("sender-spartan-covered", yes["ok"]["bounds"])
        covered = self.paint("sender-spartan-covered")
        self.assertEqual(covered, self.paint("sender-save-cancelled"))
        self.assertEqual(covered["year"]["label"], "MISSION YEAR 0")
        for key in ("sender-spartan-covered", "sender-save-cancelled", "recipient-spartan-covered"):
            handoff = self.paint(key)
            self.assertEqual(handoff["heading"]["label"], "NEXT PLAYER TURN")
            self.assertEqual(handoff["leader"]["label"], "COLONEL SANTIAGO OF THE SPARTANS")
            self.assertEqual(handoff["year"]["label"], "MISSION YEAR 0")
            self.assertFalse(handoff["password"]["entered"])
            self.assertTrue(handoff["campaign_values_hidden"])
            self.assertEqual([control["bounds"] for control in handoff["buttons"]],
                             [[181, 474, 508, 494], [514, 474, 841, 494]])

    def test_save_and_exit_writes_only_after_confirming_measured_private_path(self):
        self.assertEqual(self.output["transfer"], {
            "file": "PBEM.SAV", "separate_game_copies": True, "byte_identical": True,
            "sender_checkpoints": 10, "recipient_checkpoints": 8,
        })
        root = self.paint("sender-save-root")
        self.assertEqual(root, self.paint("sender-save-root-reopened"))
        self.assertEqual(root["frame"], [354, 154, 670, 546])
        self.assertEqual(len(root["entries"]), 13)
        self.assertEqual((root["filename"]["text"], root["filename"]["selected"]), ("SCENARIO.SAV", True))
        self.assertEqual(set(root["scrollbar"]), {"up", "down", "thumb"})
        saves = next(row for row in root["entries"] if row["label"] == "SAVES")
        self.assert_click("sender-save-folder", saves["bounds"])
        self.assert_click("sender-save-cancelled", root["cancel"]["bounds"])
        for key in ("sender-save-folder", "sender-save-named"):
            self.assertTrue(self.paint(key)["campaign_values_hidden"])
        named = self.paint("sender-save-named")
        self.assertEqual((named["filename"]["text"], named["filename"]["selected"]), ("PBEM.SAV", False))
        self.assert_click("sender-save-and-exit", named["ok"]["bounds"])
        self.assertEqual(self.points["sender-save-and-exit"]["save_receipt"], {
            "file": "PBEM.SAV", "original_exit_status": 1,
        })

    def test_recipient_selects_local_play_by_email_and_loads_directly_to_privacy(self):
        default = self.paint("recipient-multiplayer")
        selected = self.paint("recipient-pbem-selected")
        self.assertEqual(default["state"]["selected"], ["INTERNET TCP/IP CONNECTION FOR DIRECTPLAY"])
        self.assertEqual(selected["state"]["selected"], ["HOTSEAT/PLAY-BY-EMAIL"])
        transport = next(row for row in default["elements"] if row.get("label") == "HOTSEAT/PLAY-BY-EMAIL")
        self.assert_click("recipient-pbem-selected", transport["bounds"])
        route = self.paint("recipient-hotseat-menu")
        entry = next(row for row in route["buttons"] if row["label"] == "LOAD MULTIPLAYER GAME")
        self.assert_click("recipient-load-selected", entry["plate_bounds"])
        selector = self.paint("recipient-load-selected")
        self.assertEqual([row["label"] for row in selector["entries"] if row["selected"]], ["PBEM.SAV"])
        self.assertEqual(selector["filename"]["text"]["label"], "PBEM.SAV")
        self.assert_click("recipient-spartan-covered", selector["buttons"][0]["bounds"])
        self.assert_click("recipient-spartan-guide", self.paint("recipient-spartan-covered")["buttons"][1]["bounds"])
        self.assert_click("recipient-spartan-map", self.paint("recipient-spartan-guide")["close"]["bounds"])

    def test_saved_native_world_matches_before_recipient_turn_activation(self):
        source = self.world("sender-hive-map")
        covered = self.world("recipient-spartan-covered")
        self.assertEqual(source, self.world("sender-spartan-covered"))
        self.assertEqual(source, covered)
        self.assertEqual(covered["map_dimensions"], [64, 64])
        self.assertEqual([len(covered[key]) for key in ("players", "bases", "units")], [7, 21, 64])
        self.assertEqual([player["id"] for player in covered["players"]], list(range(1, 8)))
        for kind, ids in (("bases", "base_ids"), ("units", "unit_ids")):
            known = [identity for player in covered["players"] for identity in player[ids]]
            if kind == "units":
                known.extend(covered["neutral_unit_ids"])
            self.assertEqual(sorted(known), sorted(row["id"] for row in covered[kind]))
            for actor in covered[kind]:
                x, y = actor["x"], actor["y"]
                self.assertEqual((x + y) % 2, 0)
                self.assertEqual(actor["tile_offset_bytes"], (32 * y + x // 2) * 44)

    def test_opening_recipient_turn_refreshes_counters_with_actors_in_place(self):
        active = self.paint("recipient-spartan-map")
        self.assertEqual(active["campaign"]["year"]["label"], "MISSION YEAR 2251")
        self.assertEqual(active["campaign"]["energy"]["label"], "ENERGY: 486")
        self.assertEqual(active["unit"]["tile_xy"], [8, 48])
        self.assertEqual(active["unit"]["home"]["label"], "ASSASSIN'S REDOUBT")
        world = self.world("recipient-spartan-map")
        speeder = world["units"][50]
        self.assertEqual((speeder["x"], speeder["y"], speeder["owner"], speeder["name"]),
                         (8, 48, 5, "Trained Chaos Speeder"))
        self.assertEqual(world["bases"][speeder["home_slot"]]["name"], "Assassin's Redoubt")
        changes = self.output["activation_changes"]
        self.assertEqual([(row["native_slot"], row["raw_moves_spent_before"], row["raw_moves_spent_after"],
                           row["raw_order_before"], row["raw_order_after"]) for row in changes],
                         [(11, 3, 0, 24, 24), (33, 3, 0, 24, 24), (37, 3, 0, 0, 24)])


if __name__ == "__main__":
    unittest.main()
