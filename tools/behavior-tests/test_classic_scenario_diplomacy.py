"""Verify classic Scenario Editor faction selection and visible Treaty state."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FACTIONS = ["GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
FLAGS = [
    "COMMLINK", "VENDETTA", "TRUCE", "TREATY", "PACT", "I HAVE INFILTRATOR", "I WANT TO TALK",
    "I WANT REVENGE", "I HAVE SURRENDERED", "I SHALL BETRAY", "I AM ATROCITY VICTIM",
    "FIGHT TO THE DEATH", "FIX CURRENT STATUS AS PERMANENT",
]


class ClassicScenarioDiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-diplomacy.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-diplomacy.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["click"]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_exact_classic_landing_and_two_fresh_matching_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 36)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)

    def test_chooser_faction_rows_availability_and_cancel(self):
        off, on = (
            next(row for row in self.points[identity]["menu"]["child"]["rows"]
                 if row.get("label") == "EDIT FACTION DIPLOMACY")
            for identity in ("scenario-disabled", "scenario-enabled")
        )
        self.assertEqual((off["tone"], on["tone"]), ("dark", "light"))
        self.assertEqual(on["bounds"], [140, 421, 427, 441])
        self.assertEqual(on["shortcut"], {"label": "SHIFT+F9", "bounds": [359, 425, 413, 437]})
        self.inside_action("actor-open", on["bounds"])
        panel = self.points["actor-open"]["chooser"]
        self.assertEqual(panel["title"]["label"], "SELECT A FACTION")
        self.assertEqual(panel["frame"], [200, 265, 823, 504])
        self.assertEqual([row["label"] for row in panel["rows"]], FACTIONS)
        self.assertEqual([row["bounds"] for row in panel["rows"]],
                         [[212, y, 809, y + 20] for y in range(306, 439, 22)])
        self.assertEqual([row["label"] for row in panel["rows"] if row["selected"]], ["GAIANS"])
        self.inside_action("actor-hive-focused", panel["rows"][1]["bounds"])
        focused = self.points["actor-hive-focused"]["chooser"]
        self.assertEqual([row["label"] for row in focused["rows"] if row["selected"]], ["HIVE"])
        self.inside_action("actor-canceled", focused["buttons"]["cancel"]["bounds"])
        self.assertEqual(panel, self.points["actor-reopened"]["chooser"])
        self.assertEqual(self.points["commlink-before"]["commlink"],
                         self.points["commlink-after-cancel"]["commlink"])

    def test_measured_partner_and_relationship_controls(self):
        gaia = self.points["gaian-editor"]["diplomacy"]
        hive = self.points["hive-editor"]["diplomacy"]
        self.assertEqual((gaia["title"]["label"], hive["title"]["label"]),
                         ("DIPLOMACY FOR GAIANS", "DIPLOMACY FOR HIVE"))
        for actor, partner, panel in (("GAIANS", "HIVE", gaia), ("HIVE", "GAIANS", hive)):
            self.assertEqual(panel["frame"], [133, 185, 891, 583])
            self.assertEqual(panel["partner_list_frame"], [137, 216, 381, 555])
            self.assertEqual([row["label"] for row in panel["partners"]], [name for name in FACTIONS if name != actor])
            self.assertEqual([row["label"] for row in panel["partners"] if row["selected"]], [partner])
            self.assertEqual([item["label"] for item in panel["flags"]], FLAGS)
            self.assertEqual(panel["buttons"]["atrocity"]["bounds"], [137, 559, 323, 579])
            self.assertEqual(panel["buttons"]["integrity"]["bounds"], [325, 559, 511, 579])
            self.assertEqual(panel["buttons"]["clear"]["bounds"], [513, 559, 699, 579])
            self.assertEqual(panel["buttons"]["ok"]["bounds"], [701, 559, 887, 579])
        self.assertEqual([flag["checkbox"] for flag in gaia["flags"]],
                         [[517, top, 533, top + 16] for top in range(220, 509, 24)])
        self.assertEqual(set(item["label"] for item in gaia["flags"] if item["checked"]), set())
        self.inside_action("commlink-checked", gaia["flags"][0]["checkbox"])
        self.inside_action("treaty-checked", gaia["flags"][3]["checkbox"])
        changed = self.points["commlink-checked"]["diplomacy"]
        self.assertEqual(changed["flags"][0]["checkbox"], [517, 219, 534, 237])
        self.inside_action("university-readback", changed["partners"][1]["glyph"]["bounds"])
        university = self.points["university-readback"]["diplomacy"]
        self.assertEqual([row["label"] for row in university["partners"] if row["selected"]], ["UNIVERSITY"])
        self.assertEqual([item["label"] for item in university["flags"] if item["checked"]], [])
        self.inside_action("hive-restored", university["partners"][0]["glyph"]["bounds"])
        self.assertEqual(changed, self.points["hive-restored"]["diplomacy"])

    def test_original_treaty_readback_and_reverse_clear(self):
        forward = self.points["treaty-checked"]["diplomacy"]
        reverse = self.points["hive-editor"]["diplomacy"]
        self.assertEqual(forward["flags"], reverse["flags"])
        self.assertEqual([row["label"] for row in reverse["flags"] if row["checked"]], ["COMMLINK", "TREATY"])
        self.inside_action("treaty-ok", forward["buttons"]["ok"]["bounds"])
        self.inside_action("hive-clear", reverse["buttons"]["clear"]["bounds"])
        cleared = self.points["hive-clear"]["diplomacy"]
        self.assertEqual([row["label"] for row in cleared["flags"] if row["checked"]], [])
        self.inside_action("clear-ok", cleared["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["gaian-cleared-readback"]["diplomacy"], self.points["gaian-editor"]["diplomacy"])

        before = self.points["commlink-before"]["commlink"]
        treaty = self.points["treaty-commlink"]["commlink"]
        self.assertEqual(treaty["frame"], [891, 363, 1020, 513])
        self.assertEqual(treaty["council"]["bounds"], [896, 474, 1017, 492])
        self.assertEqual(treaty["votes"]["label"], "VOTES: 1")
        self.assertEqual([row["name"]["label"] for row in before["contacts"]],
                         ["1. YANG", "2. ZAKHAROV", "3. MORGAN", "4. SANTIAGO", "5. MIRIAM", "6. LAL"])
        self.assertIsNone(before["contacts"][0]["status"])
        self.assertEqual(treaty["contacts"][0]["status"], {"label": "TREATY", "bounds": [974, 369, 1015, 376]})
        self.assertEqual(treaty["contacts"][1:], before["contacts"][1:])
        self.assertEqual(self.points["cleared-commlink"]["commlink"], before)
        finished = self.points["editor-map-restored"]
        self.assertEqual(finished["map"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(finished["map"]["order"]["label"], "NO ORDERS")
        self.assertEqual(self.output["preserved"], {"treasury": True, "tile_labels": True})


if __name__ == "__main__":
    unittest.main()
