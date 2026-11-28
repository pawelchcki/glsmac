"""Verify the original Scout encounter lifecycle and measured map and dialog locations."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/live-scout-combat.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-live-scout-combat.json"
OWNERS = set(range(1, 8))
CHECKPOINTS = [
    "staged", "enemy-spotted", "first-odds", "cancelled-incoming-call", "close-call-selected",
    "call-closed", "second-odds", "proceed-selected", "promotion", "first-battle-milestone",
    "milestone-gallery", "resolved",
]


class ScoutCombatReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        checkpoints = validate_observations(cls.record, suite)[cls.case["id"]]["trace"]
        cls.order = [point["id"] for point in checkpoints]
        cls.points = {point["id"]: point for point in checkpoints}

    def test_all_playable_factions_and_third_party_units_are_observed(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.order, CHECKPOINTS)
        staged = self.points["staged"]["world"]
        self.assertEqual(staged["map"], {"width": 40, "height": 80})
        self.assertEqual(staged["turn"], 1)
        self.assertEqual({player["id"] for player in staged["players"]}, OWNERS)
        self.assertEqual({base["owner"] for base in staged["bases"]}, OWNERS)
        bystanders = [unit for unit in staged["units"] if unit["owner"] >= 3]
        self.assertEqual({unit["owner"] for unit in bystanders}, OWNERS - {1, 2})
        for checkpoint, point in self.points.items():
            with self.subTest(checkpoint=checkpoint):
                world = point["world"]
                for key in ("turn", "map", "players", "bases"):
                    self.assertEqual(world[key], staged[key])
                self.assertEqual([unit for unit in world["units"] if unit["owner"] >= 3], bystanders)

    def test_spotting_cancellation_and_confirmed_casualty(self):
        fixture = self.case["input"]["fixture"]

        def actors(checkpoint):
            return {unit["owner"]: unit for unit in self.points[checkpoint]["world"]["units"]
                    if unit["owner"] in (1, 2)}

        staged = actors("staged")
        for owner, position in ((1, fixture["attacker_tile"]), (2, fixture["defender_tile"])):
            unit = staged[owner]
            self.assertEqual([unit["x"], unit["y"]], position)
            self.assertEqual((unit["prototype"], unit["damage"], unit["native_morale"]), ("Scout Patrol", 0, 1))
        for checkpoint in ("enemy-spotted", "cancelled-incoming-call", "close-call-selected", "call-closed"):
            self.assertEqual(actors(checkpoint), staged)
        for checkpoint in ("first-odds", "second-odds", "proceed-selected"):
            self.assertEqual(actors(checkpoint), {1: {**staged[1], "movement_spent": 3}, 2: staged[2]})
        promoted = {**staged[1], "movement_spent": 3, "damage": 1, "native_morale": 2}
        self.assertEqual(actors("promotion"), {1: promoted, 2: {**staged[2], "damage": 10}})
        for checkpoint in ("first-battle-milestone", "milestone-gallery", "resolved"):
            self.assertEqual(actors(checkpoint), {1: promoted})
        self.assertIn("GREEN STATUS", self.points["promotion"]["notice"]["message"])
        self.assertIn("FIRST PLANETARY BATTLE", self.points["first-battle-milestone"]["notice"]["caption"])

    def test_visible_controls_and_notices_use_viewport_pixels(self):
        first, second, proceed = (self.points[point]["dialog"]
                                  for point in ("first-odds", "second-odds", "proceed-selected"))
        self.assertEqual(first, second)
        self.assertEqual([dialog["selected"] for dialog in (first, second, proceed)], [0, 0, 1])
        for dialog in (first, proceed):
            self.assertEqual(dialog["odds"], [12, 7])
            self.assertIn("CALL OFF THE ATTACK", dialog["entries"][0])
            self.assertIn("PROCEED AS ORDERED", dialog["entries"][1])

        def measured(checkpoint, key):
            positions = self.points[checkpoint][key]["locations"]
            self.assertEqual(positions["space"], "viewport-pixels-top-left")
            self.assertEqual(positions["size"], [1024, 768])
            elements = {element["id"]: element for element in positions["elements"]}
            self.assertEqual(len(elements), len(positions["elements"]))
            for element in elements.values():
                left, top, right, bottom = element["bounds"]
                self.assertTrue(0 <= left < right <= 1024)
                self.assertTrue(0 <= top < bottom <= 768)
            return elements

        initial = measured("first-odds", "dialog")
        attack = measured("proceed-selected", "dialog")
        self.assertEqual({key: row["bounds"] for key, row in initial.items()}, {
            "caption": [453, 266, 568, 276], "introduction": [390, 293, 816, 308],
            "odds": [390, 313, 718, 328], "illustration": [178, 287, 378, 407],
            "row-0": [183, 420, 838, 440], "row-1": [183, 442, 838, 462], "ok": [183, 472, 838, 492],
        })
        self.assertEqual({key: row["bounds"] for key, row in initial.items()},
                         {key: row["bounds"] for key, row in attack.items()})
        self.assertEqual([initial[key]["selected"] for key in ("row-0", "row-1")], [True, False])
        self.assertEqual([attack[key]["selected"] for key in ("row-0", "row-1")], [False, True])
        seen = measured("cancelled-incoming-call", "dialog")
        close = measured("close-call-selected", "dialog")
        self.assertIn("CLOSE THE CHANNEL", close["row-1"]["label"])
        self.assertEqual(seen["portrait"]["bounds"], [178, 244, 309, 401])
        self.assertEqual(seen["row-1"]["bounds"], close["row-1"]["bounds"])
        self.assertFalse(seen["row-1"]["selected"])
        self.assertTrue(close["row-1"]["selected"])
        self.assertEqual(measured("enemy-spotted", "notice")["spotted"]["bounds"], [426, 528, 595, 539])
        self.assertEqual(measured("promotion", "notice")["promotion"]["bounds"], [389, 307, 567, 325])
        self.assertEqual(measured("first-battle-milestone", "notice")["back"]["bounds"], [824, 748, 1024, 767])
        self.assertEqual(measured("milestone-gallery", "notice")["close"]["bounds"], [824, 748, 1024, 767])


if __name__ == "__main__":
    unittest.main()
