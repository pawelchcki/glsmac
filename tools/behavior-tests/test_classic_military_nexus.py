"""Verify repeat-backed classic original Military Command Nexus evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicMilitaryNexusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-military-nexus.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-military-nexus.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        action = self.steps[identity]
        x, y = action["double"] if "double" in action else action["clicks"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_classic_executable_prefix_and_measured_entry(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 12)
        command, = [row for row in self.points["headquarters"]["child"]["rows"]
                    if row.get("label") == "MILITARY COMMAND NEXUS..."]
        self.assertEqual(command["bounds"], [140, 620, 423, 640])
        self.inside_action("nexus-open", command["bounds"])

    def test_report_rows_glyphs_and_all_visible_fixed_controls(self):
        opening = self.points["nexus-open"]
        self.assertEqual(opening["title"], {"label": "GAIAN SECURITY NEXUS", "bounds": [433, 13, 591, 24]})
        self.assertEqual(opening["panes"], {
            "heading": [190, 6, 834, 31], "unit-list": [190, 29, 834, 503],
            "footer": [262, 507, 762, 533], "summary": [266, 581, 759, 679],
        })
        self.assertEqual(opening["summary"]["title"],
                         {"label": "GAIAN SECURITY NEXUS, M.Y. 2101", "bounds": [435, 587, 665, 600]})
        self.assertEqual([(item["id"], item["bounds"]) for item in opening["buttons"]], [
            ("datalinks", [265, 510, 511, 530]), ("close", [513, 510, 759, 530]),
        ])
        self.assertEqual([(item["id"], item["bounds"]) for item in opening["automation"]["buttons"]], [
            ("select-all", [788, 599, 1011, 619]), ("automate-units", [788, 621, 1011, 641]),
            ("cancel-orders", [788, 643, 1011, 663]),
        ])
        self.assertEqual([item["index"] for item in opening["report_icons"]], list(range(7)))
        self.assertEqual([item["index"] for item in opening["report_icons"] if item["selected"]], [5])
        formers, scout = opening["rows"]
        self.assertEqual((formers["bounds"], scout["bounds"]), ([193, 31, 831, 72], [193, 74, 831, 115]))
        self.assertEqual((formers["flag"], scout["flag"]), ([201, 36, 210, 50], [201, 79, 210, 93]))
        self.assertEqual((formers["sprite"], scout["sprite"]), ([204, 45, 242, 70], [212, 81, 225, 108]))
        for row, labels in ((formers, ("FORMERS", "PLANTING/TERRAFORMING", "0 ACTIVE,", "1 PROD,", "0 LOST")),
                            (scout, ("SCOUT PATROL", "EXPLORE/DEFENSE, 1/1/1", "1 ACTIVE,", "0 PROD,", "0 LOST"))):
            glyphs = [row["name"], row["role"], *(row["counts"][name] for name in ("active", "production", "lost"))]
            self.assertEqual([item["label"] for item in glyphs], list(labels))
            self.assertEqual([item["bounds"][0] for item in glyphs], sorted(item["bounds"][0] for item in glyphs))
            self.assertLess(glyphs[-1]["bounds"][2], row["bounds"][2])

    def test_five_original_filters_change_rows_and_keep_tallies(self):
        opening = self.points["nexus-open"]
        original = opening["filters"]["entries"]
        self.assertEqual([item["label"]["label"] for item in original],
                         ["LAND UNITS", "NAVAL UNITS", "AIR UNITS", "NON-COMBAT UNITS", "ALL UNITS"])
        self.assertEqual([item["totals"]["label"] for item in original], ["1-0-0", "0-0-0", "0-0-0", "0-1-0", "1-1-0"])
        for point_id, active, names in (
            ("land-filter", "land", ["scout"]), ("naval-filter", "naval", []), ("air-filter", "air", []),
            ("non-combat-filter", "non-combat", ["formers"]), ("all-restored", "all", ["formers", "scout"]),
        ):
            with self.subTest(checkpoint=point_id):
                paint = self.points[point_id]
                selected, = [item for item in paint["filters"]["entries"] if item["selected"]]
                self.assertEqual(selected["id"], active)
                self.inside_action(point_id, selected["label"]["bounds"])
                for found, initial in zip(paint["filters"]["entries"], original, strict=True):
                    self.assertEqual(found["label"], initial["label"])
                    self.assertEqual(found["totals"], initial["totals"])
                self.assertEqual([row["id"] for row in paint["rows"]], names)
                if paint["rows"]:
                    self.assertEqual(paint["rows"][0]["bounds"], [193, 31, 831, 72])
        self.assertEqual(self.points["all-restored"], self.points["scout-selected"])

    def test_row_and_bulk_selection_cancel_on_ready_scout_and_map_restore(self):
        opening = self.points["nexus-open"]
        self.inside_action("scout-selected", opening["rows"][1]["bounds"])
        self.assertEqual([row["selected"] for row in opening["rows"]], [False, False])
        selected = self.points["select-all"]
        self.assertEqual([row["selected"] for row in selected["rows"]], [True, True])
        self.inside_action("select-all", selected["automation"]["buttons"][0]["bounds"])
        self.inside_action("cancel-ready-orders", selected["automation"]["buttons"][2]["bounds"])
        self.assertEqual(selected, self.points["cancel-ready-orders"])
        self.inside_action("scout-double-click", selected["rows"][1]["bounds"])
        self.assertEqual(self.points["scout-double-click"], self.points["scout-selected"])
        self.inside_action("map-restored", opening["buttons"][1]["bounds"])
        self.assertEqual(self.points["map-restored"]["labels"][0]["label"], "MISSION YEAR 2101")
        self.assertEqual(self.trace[-1]["energy"], self.output["opening_energy"])
        self.assertEqual(self.trace[-1]["scout"], self.output["opening_scout"])
        self.assertEqual([self.trace[-1]["scout"][key]["label"] for key in ("name", "moves", "order")],
                         ["SCOUT PATROL", "MOVES: 1", "NO ORDERS"])
        self.assertEqual(self.output["preserved"], {"scout_status": True, "treasury": True, "tile_panel_paint": True})


if __name__ == "__main__":
    unittest.main()
