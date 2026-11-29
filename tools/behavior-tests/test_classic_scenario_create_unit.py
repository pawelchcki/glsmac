"""Check the original classic Create Unit dialogs, cancellation, and tile stack."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
DESIGNS = [
    "COLONY POD", "FORMERS", "SCOUT PATROL", "TRANSPORT FOIL", "*SEA FORMERS", "SUPPLY CRAWLER", "PROBE TEAM",
    "ALIEN ARTIFACT", "MIND WORMS", "ISLE OF THE DEEP", "LOCUSTS OF CHIRON", "UNITY ROVER",
    "UNITY SCOUT CHOPPER", "UNITY FOIL", "SYNTHMETAL SENTINELS", "SCOUT ROVER",
]
FACTIONS = ["ALIENS", "GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
MORALE = ["VERY GREEN", "GREEN", "DISCIPLINED", "HARDENED", "VETERAN", "COMMANDO", "ELITE"]
COLONY = "GAIA'S LANDING"
SCOUT = "SCOUT PATROL"
FORMERS = "FORMERS"


class ClassicScenarioCreateUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-create-unit.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-create-unit.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        cls.points = {point["id"]: point["paint"] for point in cls.trace}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["clicks"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, (x, y), bounds))

    def test_original_classic_landing_and_two_exact_fresh_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 24)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual({p["year"]["label"] for p in self.points.values()}, {"MISSION YEAR 2101"})
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_design_chooser_pages_and_all_controls(self):
        off, on = (
            next(row for row in self.points[identity]["menu"]["child"]["rows"] if row.get("label") == "CREATE UNIT...")
            for identity in ("scenario-disabled", "scenario-enabled")
        )
        self.assertEqual((off["tone"], on["tone"]), ("dark", "light"))
        self.assertEqual(on["bounds"], [140, 61, 427, 81])
        self.assertEqual(on["shortcut"], {"label": "SHIFT+F1", "bounds": [359, 65, 411, 77]})
        self.inside("design-baseline", on["bounds"])
        top = self.points["design-baseline"]["design"]
        down = self.points["design-page-down"]["design"]
        self.assertEqual((top["frame"], top["title_frame"], top["list_frame"]),
                         ([159, 230, 865, 540], [165, 236, 859, 260], [168, 267, 854, 498]))
        self.assertEqual(top["title"], {"label": "SELECT TYPE OF UNIT TO CREATE", "bounds": [391, 243, 625, 253]})
        self.assertEqual([row["label"] for row in top["rows"]], DESIGNS[:12])
        self.assertEqual([row["label"] for row in down["rows"]], DESIGNS[11:])
        self.assertEqual([row["bounds"] for row in top["rows"]],
                         [[171, y, 831, y + 16] for y in range(270, 480, 19)])
        self.assertEqual([row["bounds"] for row in down["rows"]], [row["bounds"] for row in top["rows"][:5]])
        self.assertEqual([row["label"] for row in top["rows"] if row["selected"]], ["COLONY POD"])
        self.assertFalse(any(row["selected"] for row in down["rows"]))
        self.assertEqual({name: item["bounds"] for name, item in top["buttons"].items()}, {
            "all": [172, 510, 303, 530], "player": [309, 510, 440, 530], "morale": [446, 510, 577, 530],
            "ok": [583, 510, 714, 530], "cancel": [720, 510, 851, 530],
        })
        self.assertEqual(top["scrollbar"], {
            "up": [833, 274, 849, 288], "track": [831, 290, 851, 476], "thumb": [832, 292, 850, 310],
            "down": [833, 477, 849, 490],
        })
        self.assertEqual(down["scrollbar"]["thumb"], [832, 412, 850, 430])
        self.inside("design-page-down", top["scrollbar"]["track"])
        self.inside("all-returns-to-first-page", down["buttons"]["all"]["bounds"])
        self.assertEqual(self.points["all-returns-to-first-page"]["design"], top)

    def test_original_player_and_morale_choosers(self):
        base = self.points["design-baseline"]["design"]
        self.inside("player-chooser", base["buttons"]["player"]["bounds"])
        chooser = self.points["player-chooser"]["faction"]
        self.assertEqual(chooser["frame"], [200, 254, 823, 515])
        self.assertEqual(chooser["list_frame"], [209, 291, 812, 473])
        self.assertEqual([row["label"] for row in chooser["rows"]], FACTIONS)
        self.assertEqual([row["bounds"] for row in chooser["rows"]],
                         [[212, y, 809, y + 18] for y in range(295, 450, 22)])
        self.assertEqual([row["label"] for row in chooser["rows"] if row["selected"]], ["GAIANS"])
        self.inside("player-hive-focus", chooser["rows"][2]["bounds"])
        hive = self.points["player-hive-focus"]["faction"]
        self.assertEqual([row["label"] for row in hive["rows"] if row["selected"]], ["HIVE"])
        self.assertEqual(set(chooser["buttons"]), {"ok", "cancel"})
        self.inside("player-canceled", hive["buttons"]["cancel"]["bounds"])
        self.assertEqual(self.points["player-reopened"]["faction"], chooser)
        self.inside("gaian-owner-confirmed", chooser["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["gaian-owner-confirmed"]["design"], base)

        self.inside("morale-open", base["buttons"]["morale"]["bounds"])
        morale = self.points["morale-open"]["morale"]
        self.assertEqual((morale["frame"], morale["list_frame"]), ([340, 275, 683, 494], [349, 292, 672, 452]))
        self.assertEqual([row["label"] for row in morale["rows"]], MORALE)
        self.assertEqual([row["label"] for row in morale["rows"] if row["selected"]], ["DISCIPLINED"])
        self.assertEqual([row["bounds"] for row in morale["rows"]],
                         [[352, y, 669, y + 18] for y in range(296, 429, 22)])
        self.inside("morale-confirmed", morale["buttons"]["ok"]["bounds"])

    def test_cancel_ok_and_the_original_stack_selection(self):
        prior = self.points["formers-before-cancel"]["design"]
        self.inside("formers-before-cancel", self.points["design-baseline"]["design"]["rows"][1]["bounds"])
        self.assertEqual([row["label"] for row in prior["rows"] if row["selected"]], [FORMERS])
        self.inside("cancel-preserves-stack", prior["buttons"]["cancel"]["bounds"])
        canceled = self.points["canceled-editor-map"]
        self.assertFalse(canceled["menu_open"])
        self.assertEqual(canceled["stack"], self.points["cancel-preserves-stack"]["stack"])
        self.assertEqual([card["name"] for card in canceled["stack"]["occupants"]], [COLONY, SCOUT])
        self.assertEqual(self.points["design-reopened"]["design"], self.points["design-baseline"]["design"])
        accepted = self.points["formers-before-confirm"]["design"]
        self.assertEqual(accepted, prior)
        self.inside("formers-created", accepted["buttons"]["ok"]["bounds"])
        original = self.points["formers-created"]
        self.assertTrue(original["menu_open"])
        self.assertFalse(self.points["created-editor-map"]["menu_open"])
        self.assertEqual(original["stack"], self.points["created-editor-map"]["stack"])
        self.assertEqual(original["stack"]["frame"], [139, 703, 764, 759])
        base, formers, scout = original["stack"]["occupants"]
        self.assertEqual(base, canceled["stack"]["occupants"][0])
        self.assertEqual([row["name"] for row in (base, formers, scout)], [COLONY, FORMERS, SCOUT])
        self.assertEqual((formers["selected"], scout["selected"]), (True, False))
        self.assertEqual(formers["highlight"], [209, 707, 274, 755])
        self.assertEqual(formers["stats"], {"label": "0-1-1", "bounds": [227, 744, 255, 753]})
        self.assertEqual(scout["stats"], {"label": "1-1-1", "bounds": [294, 744, 321, 753]})
        self.inside("scout-stack-selected", scout["frame"])
        selected = self.points["scout-stack-selected"]
        self.assertEqual(selected["unit"], canceled["unit"])
        self.assertEqual([row["name"] for row in selected["stack"]["occupants"] if row["selected"]], [SCOUT])
        self.inside("formers-stack-selected", formers["frame"])
        self.assertEqual(self.points["formers-stack-selected"]["stack"], original["stack"])

        unit = original["unit"]
        self.assertEqual(self.points["formers-stack-selected"]["unit"], unit)
        self.assertEqual(unit["name"], {"label": FORMERS, "bounds": [48, 642, 94, 651]})
        self.assertEqual(unit["home"], {"label": COLONY, "bounds": [15, 670, 96, 681]})
        self.assertEqual((unit["stats"]["label"], unit["moves"]["label"], unit["order"]["label"]),
                         ("(0-1-1)", "MOVES:1", "NO ORDERS"))


if __name__ == "__main__":
    unittest.main()
