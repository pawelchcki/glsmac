"""Check the original classic technology inventory, grant, and Workshop effects."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
PHYSICS = "APPLIED PHYSICS"
ECOLOGY = "CENTAURI ECOLOGY"
FACTIONS = ["GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
TECHNOLOGIES = [
    "ADV. ECOLOGICAL ENGINEERING", "ADVANCED MILITARY ALGORITHMS", "ADVANCED SPACEFLIGHT",
    "ADVANCED SUBATOMIC THEORY", "APPLIED GRAVITONICS", PHYSICS, "APPLIED RELATIVITY",
    "BIO-ENGINEERING", "BIOGENETICS", "BIOMACHINERY", ECOLOGY, "CENTAURI EMPATHY",
    "CENTAURI GENETICS", "CENTAURI MEDITATION", "CENTAURI PSI", "CONTROLLED SINGULARITY", "CYBERETHICS",
    "DIGITAL SENTIENCE", "DOCTRINE: AIR POWER", "DOCTRINE: FLEXIBILITY", "DOCTRINE: INITIATIVE",
    "DOCTRINE: LOYALTY", "DOCTRINE: MOBILITY",
]


class ClassicScenarioTechnologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-technology.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-technology.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds, action=-1):
        x, y = self.steps[identity]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, (x, y), bounds))

    def inventory(self, identity):
        return self.points[identity]["inventory"]

    def status(self, identity, name):
        return next(row["status"]["label"] for row in self.inventory(identity)["rows"]
                    if row["name"]["label"] == name)

    def workshop(self, identity):
        return {item["id"]: item for item in self.points[identity]["elements"]}

    def test_original_classic_landing_and_two_exact_fresh_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 45)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        for identity in ("baseline-map", "granted-map", "revoked-map", "editor-map-restored"):
            state = self.points[identity]["map"]
            self.assertEqual(state["year"]["label"], "MISSION YEAR 2101")
            self.assertEqual(state["scout"]["label"], "SCOUT PATROL")
            self.assertEqual(state["order"]["label"], "NO ORDERS")
        self.assertEqual(self.output["preserved"], {"treasury": True, "tile_labels": True})

    def test_menu_unlock_and_player_ok_cancel(self):
        before, after = (
            next(item for item in self.points[name]["menu"]["child"]["rows"] if item.get("label") == "EDIT TECHNOLOGY...")
            for name in ("scenario-disabled", "scenario-enabled")
        )
        self.assertEqual((before["tone"], after["tone"]), ("dark", "light"))
        self.assertEqual(after["bounds"], [140, 121, 427, 141])
        self.assertEqual(after["shortcut"], {"label": "CTRL+F2", "bounds": [367, 125, 414, 137]})
        self.inside("gaian-inventory", after["bounds"])
        for point, selected in (
            ("player-chooser", "GAIANS"), ("hive-cancel-focus", "HIVE"), ("player-reopen", "GAIANS"),
            ("hive-confirm-focus", "HIVE"), ("hive-player-chooser", "HIVE"), ("gaian-confirm-focus", "GAIANS"),
        ):
            with self.subTest(point=point):
                panel = self.points[point]["chooser"]
                self.assertEqual(panel["frame"], [200, 265, 823, 504])
                self.assertEqual(panel["list_frame"], [209, 302, 812, 462])
                self.assertEqual([row["label"] for row in panel["rows"]], FACTIONS)
                self.assertEqual([row["bounds"] for row in panel["rows"]],
                                 [[212, y, 809, y + 20] for y in range(306, 439, 22)])
                self.assertEqual([row["label"] for row in panel["rows"] if row["selected"]], [selected])
        start = self.inventory("gaian-inventory")
        self.inside("player-chooser", start["buttons"]["player"]["bounds"])
        self.inside("player-canceled", self.points["hive-cancel-focus"]["chooser"]["buttons"]["cancel"]["bounds"])
        self.inside("hive-inventory", self.points["hive-confirm-focus"]["chooser"]["buttons"]["ok"]["bounds"])
        self.inside("gaian-inventory-return", self.points["gaian-confirm-focus"]["chooser"]["buttons"]["ok"]["bounds"])
        self.assertEqual(start, self.inventory("player-canceled"))
        self.assertEqual(start, self.inventory("gaian-inventory-return"))
        self.assertEqual(start["title"]["label"], "EDIT TECHNOLOGIES (GAIANS)")
        self.assertEqual(self.inventory("hive-inventory")["title"]["label"], "EDIT TECHNOLOGIES (HIVE)")
        self.assertEqual(self.status("gaian-inventory", ECOLOGY), "DISCOVERED")
        self.assertEqual(self.status("hive-inventory", ECOLOGY), "AVAILABLE")

    def test_all_visible_inventory_rows_clicks_and_scrollbar(self):
        panel = self.inventory("gaian-inventory")
        self.assertEqual((panel["frame"], panel["title_frame"], panel["list_frame"]),
                         ([114, 230, 910, 540], [120, 236, 904, 260], [123, 267, 899, 498]))
        self.assertEqual({name: value["bounds"] for name, value in panel["buttons"].items()},
                         {"player": [128, 510, 380, 530], "toggle": [386, 510, 638, 530],
                          "done": [644, 510, 896, 530]})
        for point, skip, thumb_y, focus in (
            ("gaian-inventory", 0, 292, [TECHNOLOGIES[0]]), ("page-down", 11, 315, []),
            ("line-up", 10, 313, []), ("page-up", 0, 292, [TECHNOLOGIES[0]]),
            ("physics-focused", 0, 292, [PHYSICS]),
        ):
            with self.subTest(point=point):
                current = self.inventory(point)
                rows = current["rows"]
                self.assertEqual([row["name"]["label"] for row in rows], TECHNOLOGIES[skip:skip + 12])
                self.assertEqual([row["name"]["label"] for row in rows if row["selected"]], focus)
                self.assertEqual([row["bounds"] for row in rows],
                                 [[126, top, 876, top + 16] for top in range(270, 480, 19)])
                for row in rows:
                    _, top, _, bottom = row["bounds"]
                    self.assertTrue(top <= row["name"]["bounds"][1] < row["name"]["bounds"][3] <= bottom)
                    self.assertTrue(top <= row["status"]["bounds"][1] < row["status"]["bounds"][3] <= bottom)
                self.assertEqual(current["scrollbar"], {
                    "up": [878, 274, 894, 288], "track": [876, 290, 895, 476],
                    "thumb": [877, thumb_y, 895, thumb_y + 18], "down": [878, 477, 894, 490],
                })
        self.inside("page-down", panel["scrollbar"]["track"])
        self.inside("line-up", panel["scrollbar"]["up"])
        self.inside("page-up", panel["scrollbar"]["track"])
        self.inside("physics-focused", panel["rows"][5]["bounds"])

    def test_original_breakthrough_report_and_reversible_toggle(self):
        report = self.points["physics-granted"]["breakthrough"]
        self.inside("physics-granted", self.inventory("physics-focused")["buttons"]["toggle"]["bounds"])
        self.assertEqual(report["frame"], [244, 91, 780, 679])
        self.assertEqual(report["header"]["label"], "OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!")
        self.assertEqual(report["name"], {"label": PHYSICS, "bounds": [390, 136, 633, 175]})
        self.assertEqual(report["illustration"], [465, 183, 558, 330])
        self.assertEqual(set(report["panels"]), {"facilities", "technologies", "unit_advances", "miscellaneous"})
        self.assertEqual(report["panels"]["unit_advances"]["entries"],
                         [{"label": "LASER (2)", "bounds": [256, 474, 309, 488]}])
        self.assertEqual([entry["label"] for entry in report["panels"]["technologies"]["entries"]],
                         ["NONLINEAR MATHEMATICS", "HIGH ENERGY CHEMISTRY", "OPTICAL COMPUTERS"])
        self.assertEqual(report["ok"]["glyph"], {"label": "OK", "bounds": [502, 654, 521, 664]})
        self.inside("grant-acknowledged", report["ok"]["bounds"])
        self.inside("granted-editor-closed", self.inventory("grant-acknowledged")["buttons"]["done"]["bounds"])
        self.inside("physics-revoked", self.inventory("physics-focused-for-restore")["buttons"]["toggle"]["bounds"])
        for point, state in (
            ("gaian-inventory", "AVAILABLE"), ("hive-inventory", "AVAILABLE"), ("physics-focused", "AVAILABLE"),
            ("grant-acknowledged", "DISCOVERED"), ("grant-reread", "DISCOVERED"),
            ("physics-open-for-restore", "DISCOVERED"), ("physics-revoked", "AVAILABLE"),
            ("revoked-reread", "AVAILABLE"),
        ):
            with self.subTest(point=point):
                self.assertEqual(self.status(point, PHYSICS), state)
        self.assertEqual(self.inventory("grant-acknowledged"), self.inventory("grant-reread"))
        before = self.inventory("physics-focused")["rows"]
        after = self.inventory("grant-reread")["rows"]
        self.assertEqual([row for row in before if row["name"]["label"] != PHYSICS],
                         [row for row in after if row["name"]["label"] != PHYSICS])
        self.assertEqual(self.inventory("physics-focused"), self.inventory("revoked-reread"))

    def test_original_workshop_appearance_and_removal_of_laser(self):
        before, granted, revoked = (self.workshop(point) for point in
                                     ("baseline-weapons", "granted-weapons", "revoked-weapons"))
        for phase, elements in (("baseline", before), ("granted", granted), ("revoked", revoked)):
            options = [item for item in elements.values() if item["role"] == "option"]
            self.assertEqual(len(options), 20, phase)
            self.assertEqual([item["id"] for item in options if item["highlighted"]],
                             ["weapon-0-1" if phase == "granted" else "weapon-0-0"])
            self.assertEqual(elements["weapon-0-1"]["bounds"], [351, 172, 456, 263])
        self.assertIsNone(before["weapon-0-1"]["label"])
        self.assertEqual(granted["weapon-0-1"]["label"], "LASER")
        self.assertEqual(granted["weapon-0-1-value"]["label"], "2")
        self.assertEqual(granted["weapon-0-1-name"]["bounds"], [387, 176, 419, 183])
        self.assertEqual(granted["weapon-0-1-value"]["bounds"], [446, 250, 453, 259])
        self.assertEqual(before, revoked)
        for point, names in (
            ("baseline-draft", ["SCOUT INFANTRY", "COST: 10", "1-1-1"]),
            ("granted-draft", ["LASER SQUAD", "COST: 20", "2-1-1"]),
            ("revoked-draft", ["SCOUT INFANTRY", "COST: 10", "1-1-1"]),
        ):
            draft = self.workshop(point)
            self.assertEqual([draft[key]["label"] for key in ("draft-name", "draft-cost", "draft-stats")], names)


if __name__ == "__main__":
    unittest.main()
