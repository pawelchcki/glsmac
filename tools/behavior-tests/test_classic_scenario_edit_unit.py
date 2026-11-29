"""Check original classic Edit Unit controls and reversible Scout morale evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FLAGS = [
    "UNIT COUNTS AS OBJECTIVE.", "RANDOMIZE STARTING LOCATION.", "START AT RANDOM MONOLITH.",
    "START AT RANDOM FUNGUS.", 'UNIT IS A "LURKER": DON\'T MOVE UNTIL PLAYER ADJACENT.',
    "UNIT INVISIBLE UNTIL PLAYER ENTERS SQUARE.", "UNIT HAS RECEIVED A MONOLITH UPGRADE.",
]
FACTIONS = ["ALIENS", "GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
MORALE = ["VERY GREEN", "GREEN", "DISCIPLINED", "HARDENED", "VETERAN", "COMMANDO", "ELITE"]
COLONY = "GAIA'S LANDING"
SCOUT = "SCOUT PATROL"


class ClassicScenarioEditUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-edit-unit.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds, i=-1):
        x, y = self.steps[identity]["actions"][i]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, (x, y), bounds))

    def test_original_classic_landing_and_two_exact_fresh_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace], [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 38)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual({p["year"]["label"] for p in self.points.values()}, {"MISSION YEAR 2101"})
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_edit_unit_menu_all_flags_and_objective_cancel(self):
        off, on = (
            next(row for row in self.points[name]["menu"]["child"]["rows"] if row.get("label") == "EDIT UNIT...")
            for name in ("scenario-disabled", "scenario-enabled")
        )
        self.assertEqual((off["tone"], on["tone"]), ("dark", "light"))
        self.assertEqual(on["bounds"], [140, 81, 427, 101])
        self.assertEqual(on["shortcut"], {"label": "CTRL+SHIFT+F1", "bounds": [326, 85, 410, 97]})
        self.inside("edit-baseline", on["bounds"])
        main = self.points["edit-baseline"]["edit"]
        self.assertEqual(main["title"]["label"], "EDITING UNIT (GAIA'S LANDING)")
        self.assertEqual(main["title_frame"], [146, 259, 877, 283])
        self.assertEqual(main["list_frame"], [149, 290, 872, 450])
        self.assertEqual([row["label"] for row in main["options"]], FLAGS)
        self.assertEqual([row["bounds"] for row in main["options"]],
                         [[176, top, 869, top + 19] for top in range(294, 427, 22)])
        self.assertEqual([row["checkbox"] for row in main["options"]],
                         [[155, top, 173, top + 18] for top in range(294, 427, 22)])
        self.assertEqual({key: value["bounds"] for key, value in main["buttons"].items()},
                         {key: [x, 462, x + 114, 482] for key, x in zip(
                             ("morale", "data", "player", "home", "ok", "cancel"), range(155, 756, 120))})
        draft = self.points["objective-draft"]["edit"]
        self.assertEqual([row["label"] for row in draft["options"] if row["checked"]], FLAGS[:1])
        self.assertEqual(draft["options"][1:], main["options"][1:])
        self.inside("objective-draft", main["options"][0]["checkbox"])
        self.inside("objective-canceled", draft["buttons"]["cancel"]["bounds"])
        reread = self.points["objective-reread"]["edit"]
        self.assertEqual(reread["options"], main["options"])
        self.assertEqual(reread["title"]["label"], "EDITING UNIT (0)")

    def test_vehicle_data_moves_draft_cancel_and_zero_reread(self):
        main = self.points["edit-baseline"]["edit"]
        base = self.points["data-open"]["data"]
        draft = self.points["moves-draft"]["data"]
        reread = self.points["data-reread"]["data"]
        self.inside("data-open", main["buttons"]["data"]["bounds"])
        self.assertEqual(base["field_frame"], [208, 290, 814, 368])
        self.assertEqual([field["label"]["label"] for field in base["fields"]],
                         ["DAMAGE INCURRED (TIMES TEN):", "MOVES EXPENDED (TIMES THREE):", "YEAR TO END LURKING"])
        self.assertEqual([field["selection"] for field in base["fields"]],
                         [[431, y, 439, y + 20] for y in (294, 317, 340)])
        self.assertEqual([field["value"] for field in base["fields"]], [0, 0, 0])
        self.assertEqual([field["value"] for field in draft["fields"]], [0, 2, 0])
        self.assertEqual(draft["fields"][1]["rendered_value"], "02")
        self.assertEqual(draft["fields"][1]["value_bounds"], [430, 321, 446, 333])
        self.inside("moves-draft", base["fields"][1]["selection"], 0)
        self.inside("data-canceled", draft["buttons"]["cancel"]["bounds"])
        self.assertEqual(base, reread)
        self.inside("data-confirmed", reread["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["data-confirmed"]["unit"], self.points["data-canceled"]["unit"])

    def test_owner_and_home_lists_cancel_and_preserve_independence(self):
        owner = self.points["owner-open"]["owner"]
        home = self.points["home-open"]["home"]
        for panel, labels, focus in ((owner, FACTIONS, "GAIANS"), (home, ["NONE", COLONY], "NONE")):
            self.assertEqual([row["label"] for row in panel["rows"]], labels)
            self.assertEqual([row["label"] for row in panel["rows"] if row["selected"]], [focus])
            self.assertEqual([row["bounds"] for row in panel["rows"]],
                             [[211, 293 + 19 * i, 811, 309 + 19 * i] for i in range(len(labels))])
        self.inside("hive-owner-focus", owner["rows"][2]["bounds"])
        self.assertEqual([r["label"] for r in self.points["hive-owner-focus"]["owner"]["rows"] if r["selected"]], ["HIVE"])
        self.inside("owner-canceled", owner["buttons"]["cancel"]["bounds"])
        self.inside("base-home-focus", home["rows"][1]["bounds"])
        self.assertEqual([r["label"] for r in self.points["base-home-focus"]["home"]["rows"] if r["selected"]], [COLONY])
        self.inside("home-canceled", home["buttons"]["cancel"]["bounds"])
        for identity in ("owner-canceled", "home-canceled"):
            self.assertEqual(self.points[identity]["unit"]["home"]["label"], "INDEPENDENT")
            self.assertEqual(self.points[identity]["stack"], self.points["data-canceled"]["stack"])

    def test_morale_cancel_confirm_reopen_restore_and_same_scout_stack(self):
        original = self.points["morale-open"]["morale"]
        draft = self.points["morale-draft"]["morale"]
        self.assertEqual(original["title"]["label"], "SCENARIO EDITOR: UNIT MORALE")
        self.assertEqual(original["list_frame"], [179, 290, 842, 450])
        self.assertEqual([row["label"] for row in original["rows"]], MORALE)
        self.assertEqual([row["bounds"] for row in original["rows"]],
                         [[182, top, 839, top + 17] for top in range(294, 427, 22)])
        self.assertEqual([row["label"] for row in original["rows"] if row["selected"]], ["VERY GREEN"])
        self.assertEqual([row["label"] for row in draft["rows"] if row["selected"]], ["HARDENED"])
        self.inside("morale-draft", original["rows"][3]["bounds"])
        self.inside("morale-canceled", draft["buttons"]["cancel"]["bounds"])
        self.inside("morale-applied", draft["buttons"]["ok"]["bounds"])
        self.inside("morale-restore-draft", original["rows"][0]["bounds"])
        self.inside("morale-restored", original["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["morale-cancel-reread"]["morale"], original)
        self.assertEqual(self.points["morale-applied-reread"]["morale"], draft)
        self.assertEqual(self.points["morale-baseline-reread"]["morale"], original)

        before = self.points["morale-canceled"]
        after = self.points["morale-applied"]
        self.assertEqual(before["unit"]["name"]["label"], SCOUT)
        self.assertEqual(before["unit"]["morale"], {"label": "VERY GREEN (+)", "bounds": [14, 670, 91, 681]})
        self.assertEqual(after["unit"]["morale"], {"label": "HARDENED", "bounds": [15, 670, 68, 679]})
        self.assertEqual((before["unit"]["flag"], after["unit"]["flag"]),
                         ([19, 582, 35, 605], [16, 579, 35, 605]))
        self.assertEqual({k: v for k, v in before["unit"].items() if k not in ("morale", "flag")},
                         {k: v for k, v in after["unit"].items() if k not in ("morale", "flag")})
        self.assertEqual([row["name"] for row in before["stack"]["occupants"]], [COLONY, SCOUT])
        self.assertTrue(before["stack"]["occupants"][1]["selected"])
        before_base, before_scout = before["stack"]["occupants"]
        after_base, after_scout = after["stack"]["occupants"]
        self.assertEqual(before["stack"]["frame"], after["stack"]["frame"])
        self.assertEqual(before_base, after_base)
        self.assertEqual((before_scout["flag"], after_scout["flag"]),
                         ([216, 713, 232, 736], [213, 710, 232, 736]))
        self.assertEqual({k: v for k, v in before_scout.items() if k != "flag"},
                         {k: v for k, v in after_scout.items() if k != "flag"})
        self.assertEqual(self.points["morale-restored"]["unit"], before["unit"])
        self.assertEqual(self.points["editor-map-restored"]["unit"], before["unit"])
        self.assertEqual(self.points["editor-map-restored"]["stack"], before["stack"])
        self.assertFalse(self.points["editor-map-restored"]["menu_open"])


if __name__ == "__main__":
    unittest.main()
