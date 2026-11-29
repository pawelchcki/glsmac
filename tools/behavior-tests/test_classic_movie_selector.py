"""Verify the classic original Scenario Editor movie picker and Cancel route."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicMovieSelectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-movie-selector.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-movie-selector.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["click"]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_exact_original_landing_and_two_repeated_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 19)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["landing_prefix"]]
        self.assertEqual(self.output["prefix"], prefix)

    def test_actual_scenario_editor_availability_and_movie_entry(self):
        disabled, enabled = (self.points[key]["menu"]["child"] for key in ("scenario-disabled", "scenario-enabled"))
        off, on = [
            next(row for row in menu["rows"] if row.get("label") == "VIEW MOVIES...") for menu in (disabled, enabled)
        ]
        self.assertEqual((off["tone"], on["tone"]), ("dark", "light"))
        self.assertEqual(off["bounds"], [140, 341, 427, 361])
        self.assertEqual(on["bounds"], off["bounds"])
        self.assertEqual(on["shortcut"], {"label": "SHIFT+F8", "bounds": [359, 345, 413, 357]})
        self.inside_action("movie-picker", on["bounds"])
        no, yes = (self.points[key]["dialog"]["choices"] for key in ("editor-warning", "enable-focused"))
        self.assertTrue(no["no"]["selected"])
        self.assertTrue(yes["yes"]["selected"])
        self.inside_action("enable-focused", yes["yes"]["bounds"])

    def test_pages_expose_all_33_names_and_measured_rows(self):
        pages = [self.points[key]["selector"] for key in ("movie-picker", "next-page", "late-page", "list-end")]
        lists = [[row["label"] for row in page["rows"]] for page in pages]
        self.assertEqual([len(rows) for rows in lists], [12, 12, 11, 1])
        self.assertEqual([rows[-1] for rows in lists[:-1]], [rows[0] for rows in lists[1:]])
        names = list(dict.fromkeys(name for rows in lists for name in rows))
        self.assertEqual(len(names), 33)
        self.assertEqual(names[0], "CLINICAL IMMORTALITY")
        self.assertEqual(names[-2:], ["THE WEATHER PARADIGM", "THE XENOEMPATHY DOME"])
        self.assertEqual(pages[0]["title"], {"label": "SELECT SECRET PROJECT MOVIE", "bounds": [395, 221, 625, 231]})
        self.assertEqual(pages[0]["frame"], [171, 210, 853, 546])
        self.assertEqual(pages[0]["list_frame"], [178, 245, 844, 476])
        for page in pages:
            for index, row in enumerate(page["rows"]):
                y = 248 + 19 * index
                self.assertEqual(row["bounds"], [181, y, 841, y + 16])
                left, top, right, bottom = row["glyph_bounds"]
                self.assertTrue(181 < left < right < 841 and y <= top < bottom <= y + 16)
        thumbs = [page["scrollbar"]["thumb"] for page in pages]
        self.assertEqual(thumbs, [[868, y, 886, y + 18] for y in (259, 318, 377, 431)])
        self.assertEqual(pages[0]["scrollbar"]["up"], [869, 237, 885, 251])
        self.assertEqual(pages[0]["scrollbar"]["down"], [869, 456, 885, 469])
        for identity in ("next-page", "late-page", "list-end"):
            self.inside_action(identity, pages[0]["scrollbar"]["track"])
            self.assertFalse(any(row["selected"] for row in self.points[identity]["selector"]["rows"]))

    def test_focus_cancel_map_and_reopened_default(self):
        start, ascent, last, reopen = [self.points[key]["selector"] for key in (
            "movie-picker", "ascent-focused", "last-focused", "picker-reopened",
        )]
        self.inside_action("ascent-focused", start["rows"][1]["bounds"])
        self.assertEqual([row["label"] for row in ascent["rows"] if row["selected"]], ["THE ASCENT TO TRANSCENDENCE"])
        self.inside_action("last-focused", last["rows"][0]["bounds"])
        self.assertEqual([row["label"] for row in last["rows"] if row["selected"]], ["THE XENOEMPATHY DOME"])
        self.assertEqual(start, reopen)
        self.assertEqual([row["label"] for row in reopen["rows"] if row["selected"]], ["CLINICAL IMMORTALITY"])
        self.assertEqual(start["buttons"]["ok"]["bounds"], [181, 488, 508, 508])
        self.assertEqual(start["buttons"]["cancel"]["bounds"], [514, 488, 841, 508])
        for identity in ("picker-canceled", "reopened-picker-canceled"):
            self.inside_action(identity, start["buttons"]["cancel"]["bounds"])
            self.assertEqual(len(self.points[identity]["menu"]["headers"]), 9)
            self.assertIsNone(self.points[identity]["menu"]["child"])
        finished = self.points["editor-map-restored"]
        self.assertEqual(finished, self.points["editor-map"])
        self.inside_action("editor-map-restored", finished["map"]["menu"]["bounds"])
        self.assertEqual(finished["map"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(finished["map"]["order"]["label"], "NO ORDERS")
        self.assertEqual(finished["editor"]["status"]["brush-value"]["value"], 0)
        self.assertEqual(self.output["preserved"], {"treasury": True, "tile_labels": True})


if __name__ == "__main__":
    unittest.main()
