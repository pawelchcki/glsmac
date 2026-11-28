"""Verify classic original Hotseat setup geometry and the first local round."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
DEIRDRE = "LADY DEIRDRE OF THE GAIANS"
YANG = "CHAIRMAN YANG OF THE HIVE"


class ClassicHotseatFirstRoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-hotseat-first-round.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-hotseat-first-round.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["click"]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_classic_fingerprint_two_repeats_and_declared_route(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 26)
        menu, = validate_observations(
            read_json(UI / "observations/smac-gog-classic-menu-locations.json"),
            read_json(UI / "cases/classic-menu-locations.json"),
        ).values()
        self.assertEqual(self.points["main"], menu["trace"][0]["locations"])

    def test_transport_focus_and_original_setup_menus(self):
        menu = self.points["main"]
        entry, = (button for button in menu["buttons"] if button["label"] == "MULTIPLAYER")
        self.inside_action("multiplayer-open", entry["plate_bounds"])
        base = self.points["multiplayer-open"]
        local = self.points["hotseat-selected"]
        options = [item for item in base["elements"] if item["role"] == "option"]
        self.assertEqual([item["label"] for item in options], [
            "INTERNET TCP/IP CONNECTION FOR DIRECTPLAY", "IPX CONNECTION FOR DIRECTPLAY",
            "MODEM CONNECTION FOR DIRECTPLAY", "SERIAL CONNECTION FOR DIRECTPLAY", "HOTSEAT/PLAY-BY-EMAIL",
        ])
        self.assertEqual([item["bounds"] for item in options], [[271, y, 751, y + 16] for y in range(348, 425, 19)])
        self.assertEqual(base["state"]["selected"], [options[0]["label"]])
        self.assertEqual(local["state"]["selected"], [options[-1]["label"]])
        self.inside_action("hotseat-selected", options[-1]["bounds"])
        ok, = (item for item in local["elements"] if item["role"] == "button" and item["label"] == "OK")
        self.inside_action("hotseat-menu", ok["bounds"])
        hotseat = self.points["hotseat-menu"]
        self.assertEqual([cell["label"] for cell in hotseat["buttons"]],
                         ["NEW MULTIPLAYER GAME", "MULTIPLAYER SCENARIO", "LOAD MULTIPLAYER GAME"])
        self.inside_action("map-type", hotseat["buttons"][0]["plate_bounds"])
        for identity, count, expected in (("map-type", 5, "MAKE RANDOM MAP"), ("planet-size", 6, "STANDARD PLANET"),
                                           ("difficulty", 6, "CITIZEN"), ("game-rules", 3, "PLAY WITH STANDARD RULES")):
            panel = self.points[identity]
            self.assertEqual(len(panel["buttons"]), count)
            self.assertEqual([cell["label"] for cell in panel["buttons"] if cell["selected"]], [expected])

    def test_two_default_leaders_and_original_duplicate_rejection(self):
        gaia = self.points["gaian-roster"]
        self.assertEqual(gaia, self.points["second-roster"])
        self.assertEqual(gaia, self.points["duplicate-acknowledged"])
        self.assertEqual(len(gaia["rows"]), 7)
        self.assertEqual([row["label"] for row in gaia["rows"] if row["selected"]], ["GAIA'S STEPDAUGHTERS"])
        self.inside_action("gaian-name", gaia["buttons"][1]["plate_bounds"])
        self.assertEqual(self.points["gaian-name"]["selected_name"], "DEIRDRE")
        self.assertEqual(self.points["hive-name"]["selected_name"], "YANG")
        self.inside_action("one-seat", self.points["gaian-name"]["buttons"][1]["plate_bounds"])
        one, add, two = (self.points[name] for name in ("one-seat", "add-human-selected", "two-seats"))
        self.assertEqual(one["frame"], [187, 268, 836, 500])
        self.assertEqual(two["frame"], [187, 258, 836, 510])
        self.assertEqual([row["label"] for row in one["participants"]], [DEIRDRE])
        self.assertEqual([row["label"] for row in two["participants"]], [DEIRDRE, YANG])
        for panel, expected in ((one, "NO"), (add, "YES"), (two, "NO")):
            self.assertEqual([row["label"] for row in panel["options"] if row["selected"]], [expected])
        self.inside_action("add-human-selected", one["options"][1]["bounds"])
        self.inside_action("second-roster", add["buttons"][0]["bounds"])
        self.inside_action("duplicate-gaian", gaia["buttons"][1]["plate_bounds"])
        duplicate = self.points["duplicate-gaian"]
        self.assertEqual(duplicate["message"], {"label": "SORRY, THAT FACTION HAS ALREADY BEEN TAKEN.",
                                                "bounds": [197, 371, 487, 386]})
        self.inside_action("duplicate-acknowledged", duplicate["buttons"][0]["bounds"])
        hive = self.points["hive-selected"]
        self.assertEqual([row["label"] for row in hive["rows"] if row["selected"]], ["HUMAN HIVE"])
        self.inside_action("hive-selected", hive["rows"][1]["row_bounds"])
        self.inside_action("hive-name", hive["buttons"][1]["plate_bounds"])
        self.inside_action("two-seats", self.points["hive-name"]["buttons"][1]["plate_bounds"])
        self.inside_action("gaian-handoff", two["buttons"][0]["bounds"])

    def test_turn_privacy_geometry_and_first_round_order(self):
        for identity, leader, year in (
            ("gaian-handoff", DEIRDRE, 2101), ("hive-handoff", YANG, 2101), ("gaian-next-year", DEIRDRE, 2102),
        ):
            with self.subTest(handoff=identity):
                panel = self.points[identity]
                self.assertEqual(panel["heading"], {"label": "NEXT PLAYER TURN", "bounds": [439, 313, 580, 325]})
                self.assertEqual(panel["leader"]["label"], leader)
                self.assertEqual(panel["year"]["label"], f"MISSION YEAR {year}")
                self.assertEqual(panel["frame"], [175, 259, 849, 468])
                self.assertEqual(panel["password"]["entry_bounds"], [405, 441, 841, 460])
                self.assertEqual(panel["password"]["prompt"]["label"], "SET PASSWORD OR PRESS ENTER:")
                self.assertFalse(panel["password"]["entered"])
                self.assertEqual(panel["covered_regions"], [[0, 0, 1024, 253], [0, 254, 146, 508], [877, 254, 1024, 508]])
                self.assertTrue(panel["campaign_values_hidden"])
                self.assertEqual([item["label"] for item in panel["buttons"]], ["SAVE AND EXIT", "OK"])
                self.assertEqual([item["bounds"] for item in panel["buttons"]], [[181, 474, 508, 494], [514, 474, 841, 494]])
        self.inside_action("gaian-guide", self.points["gaian-handoff"]["buttons"][1]["bounds"])
        self.inside_action("hive-active", self.points["hive-handoff"]["buttons"][1]["bounds"])
        self.assertEqual(self.steps["hive-handoff"]["key"], "Enter")
        self.assertEqual(self.steps["gaian-next-year"]["key"], "Enter")

    def test_active_scout_hold_and_preserved_private_readbacks(self):
        guide = self.points["gaian-guide"]
        self.assertEqual([item["label"] for item in guide["buttons"]], ["TOUR", "CLOSE"])
        self.inside_action("gaian-active", guide["buttons"][1]["plate_bounds"])
        for seat, morale in (("gaian", "VERY GREEN (+)"), ("hive", "GREEN")):
            ready, held = (self.points[f"{seat}-{state}"] for state in ("active", "held"))
            self.assertEqual(ready["campaign"], held["campaign"])
            self.assertEqual(held["campaign"]["year"]["label"], "MISSION YEAR 2101")
            self.assertEqual(ready["scout"]["type"]["label"], "SCOUT PATROL")
            self.assertEqual(held["scout"]["type"]["label"], "SCOUT PATROL")
            self.assertEqual(ready["scout"]["faction_flag"], [19, 582, 35, 605])
            self.assertEqual(ready["scout"]["morale"]["label"], morale)
            self.assertEqual(ready["scout"]["order"]["label"], "NO ORDERS")
            self.assertEqual(held["scout"]["order"], {"label": "HOLD", "bounds": [15, 712, 39, 721]})
            self.assertEqual(held["scout"]["moves"]["label"], "MOVES:1")
            self.assertNotIn("ready_to_end", ready)
            self.assertEqual(held["ready_to_end"]["bounds"], [372, 528, 643, 537])
            self.assertEqual(self.steps[f"{seat}-held"]["key"], "Hold")
            self.assertEqual(self.output["preserved_during_hold"][seat], {"reserves": True, "tile_panel": True})


if __name__ == "__main__":
    unittest.main()
