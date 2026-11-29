"""Check the original classic faction editor controls and reversible configuration edits."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FACTIONS = ["GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
PERSONALITY = [
    "EXPLORE: EXPLORATION, EXPANSION, ECOLOGY, PSI", "DISCOVER: HIGH TECHNOLOGY, PROTOTYPES, SECRET PROJECTS",
    "BUILD: FORMERS AND FACILITIES", "CONQUER: STRONG MILITARY", "ESPECIALLY AGGRESSIVE", "EXCEPTIONALLY PEACEFUL",
    "TEAM UP AGAINST HUMAN PLAYER", "COOPERATE WITH HUMAN PLAYER", "COMMIT ATROCITIES WANTONLY",
    "OBLITERATE CAPTURED BASES", "SHAMELESSLY BETRAY HUMAN PLAYERS",
]
STRATEGY = [
    "EMPHASIZE LAND POWER", "EMPHASIZE SEA POWER", "EMPHASIZE AIR POWER", "STRATEGY: ATTACK OBJECTIVES",
    "STRATEGY: DEFEND OBJECTIVES", "STRATEGY: SEARCH OBJECTIVES", "STRATEGY: ATTACK ENEMY HQ",
    "STRATEGY: LOTS OF COLONY PODS", "STRATEGY: LOTS OF TERRAFORMERS", "STRATEGY: LOTS OF SEA BASES",
    "STRATEGY: LOTS OF PROBE TEAMS", "STRATEGY: LOTS OF MISSILES", "STRATEGY: LOTS OF ARTILLERY",
]


class ClassicFactionPersonalityStrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-faction-personality-strategy.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-faction-personality-strategy.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, xy, bounds):
        x, y = xy
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (xy, bounds))

    def test_original_classic_landing_and_two_exact_fresh_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 33)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)

    def test_both_scenario_commands_enable_and_open_all_faction_rows(self):
        definitions = (
            ("personality", [140, 441, 427, 461], "CTRL+F9", [367, 445, 414, 457]),
            ("strategy", [140, 461, 427, 481], "CTRL+SHIFT+F9", [326, 465, 412, 477]),
        )
        for kind, command_bounds, shortcut, shortcut_bounds in definitions:
            with self.subTest(editor=kind):
                off, on = (
                    next(row for row in self.points[f"scenario-{state}"]["menu"]["child"]["rows"]
                         if row.get("label") == f"EDIT FACTION {kind.upper()}")
                    for state in ("disabled", "enabled")
                )
                self.assertEqual((off["tone"], on["tone"]), ("dark", "light"))
                self.assertEqual(off["bounds"], command_bounds)
                self.assertEqual(on["bounds"], command_bounds)
                self.assertEqual(on["shortcut"], {"label": shortcut, "bounds": shortcut_bounds})
                command = self.steps[f"{kind}-chooser"]
                self.inside(command["click"] if "click" in command else command["clicks"][-1], on["bounds"])

                chooser = self.points[f"{kind}-chooser"]["chooser"]
                self.assertEqual(chooser["frame"], [200, 265, 823, 504])
                self.assertEqual(chooser["list_frame"], [209, 302, 812, 462])
                self.assertEqual(chooser["title"], {"label": "SELECT A FACTION", "bounds": [443, 278, 573, 288]})
                self.assertEqual([row["label"] for row in chooser["rows"]], FACTIONS)
                self.assertEqual([row["bounds"] for row in chooser["rows"]],
                                 [[212, y, 809, y + 20] for y in range(306, 439, 22)])
                self.assertEqual([row["label"] for row in chooser["rows"] if row["selected"]], ["GAIANS"])
                self.assertEqual(chooser["buttons"]["ok"]["bounds"], [213, 474, 508, 494])
                self.assertEqual(chooser["buttons"]["cancel"]["bounds"], [514, 474, 809, 494])
                self.inside(self.steps[f"{kind}-hive-focus"]["click"], chooser["rows"][1]["bounds"])
                focus = self.points[f"{kind}-hive-focus"]["chooser"]
                self.assertEqual([row["label"] for row in focus["rows"] if row["selected"]], ["HIVE"])
                self.inside(self.steps[f"{kind}-open"]["click"], focus["buttons"]["ok"]["bounds"])

    def test_both_editor_frames_full_options_and_controls(self):
        definitions = (
            ("personality", PERSONALITY, 193, [320, 204, 698, 214], [2, 3, 4]),
            ("strategy", STRATEGY, 149, [331, 160, 686, 170], []),
        )
        for kind, labels, top, title_bounds, selected in definitions:
            with self.subTest(editor=kind):
                panel = self.points[f"{kind}-open"][kind]
                self.assertEqual(panel["frame"], [202, top, 821, 531])
                self.assertEqual(panel["title_frame"], [206, top + 4, 817, top + 28])
                self.assertEqual(panel["list_frame"], [209, top + 35, 812, 476])
                self.assertEqual(panel["title"], {
                    "label": f"EDIT {kind.upper()} FOR CHAIRMAN YANG OF THE HIVE", "bounds": title_bounds,
                })
                self.assertEqual([row["label"] for row in panel["options"]], labels)
                self.assertEqual([row["glyph"]["label"] for row in panel["options"]], labels)
                self.assertEqual([i for i, row in enumerate(panel["options"]) if row["checked"]], selected)
                for index, row in enumerate(panel["options"]):
                    y = top + 39 + index * 22
                    self.assertEqual(row["bounds"], [236, y, 809, y + 19])
                    self.assertEqual(row["checkbox"], [215, y, 233, y + (18 if index in selected else 17)])
                    left, upper, right, bottom = row["glyph"]["bounds"]
                    self.assertTrue(236 <= left < right <= 809 and y <= upper < bottom <= y + 19)
                self.assertEqual(panel["buttons"], {
                    "ok": {"bounds": [213, 488, 508, 508], "glyph": {"label": "OK", "bounds": [351, 492, 370, 504]}},
                    "cancel": {"bounds": [514, 488, 809, 508],
                               "glyph": {"label": "CANCEL", "bounds": [633, 492, 690, 504]}},
                })

    def test_actual_cancel_apply_and_restore_rereads(self):
        for kind, index in (("personality", 0), ("strategy", 8)):
            with self.subTest(editor=kind):
                initial = self.points[f"{kind}-open"][kind]
                draft = self.points[f"{kind}-draft"][kind]
                self.assertFalse(initial["options"][index]["checked"])
                self.assertTrue(draft["options"][index]["checked"])
                self.assertEqual(initial["options"][:index], draft["options"][:index])
                self.assertEqual(initial["options"][index + 1:], draft["options"][index + 1:])
                self.inside(self.steps[f"{kind}-draft"]["click"], initial["options"][index]["checkbox"])
                self.inside(self.steps[f"{kind}-cancel"]["click"], draft["buttons"]["cancel"]["bounds"])
                self.inside(self.steps[f"{kind}-apply"]["click"], draft["buttons"]["ok"]["bounds"])
                self.inside(self.steps[f"{kind}-restore-draft"]["click"], draft["options"][index]["checkbox"])
                self.inside(self.steps[f"{kind}-restore-ok"]["click"], initial["buttons"]["ok"]["bounds"])
                self.inside(self.steps[f"{kind}-close"]["click"], initial["buttons"]["cancel"]["bounds"])
                for phase in ("cancel-reread", "restore-draft", "baseline-reread"):
                    self.assertEqual(self.points[f"{kind}-{phase}"][kind], initial, phase)
                for phase in ("redraft", "saved-reread"):
                    self.assertEqual(self.points[f"{kind}-{phase}"][kind], draft, phase)
                for phase in ("cancel", "apply", "restore-ok", "close"):
                    self.assertNotIn(kind, self.points[f"{kind}-{phase}"])

    def test_final_editor_map_and_visible_guard(self):
        finished = self.points["editor-map-restored"]
        self.assertEqual(set(finished), {"editor", "map"})
        self.assertEqual(finished["map"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(finished["map"]["scout"]["label"], "SCOUT PATROL")
        self.assertEqual(finished["map"]["order"]["label"], "NO ORDERS")
        self.assertEqual(self.output["preserved"], {"treasury": True, "tile_labels": True})


if __name__ == "__main__":
    unittest.main()
