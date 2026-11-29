"""Check the original Classic Stockpile Energy comparison from the same save."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
STOCKPILE = "STOCKPILE ENERGY"
FORMERS = "FORMERS"


class ClassicStockpileEnergyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-stockpile-energy.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-stockpile-energy.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry["paint"] for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        cls.opening = validate_observations(
            read_json(UI / "observations/smac-gog-classic-city-governor-turn.json"),
            read_json(UI / "cases/classic-city-governor-turn.json"),
        )[cls.case["input"]["setup_prefix"]]

    def assert_click_inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_fresh_repeat_uses_matching_stock_opening_and_world(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 37)
        self.assertEqual(self.output["prefix"], self.opening["prefix"])
        self.assertEqual(self.trace[:5], self.opening["trace"][:5])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[5:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["paired"], {
            "same_original_save": True, "same_starting_treasury": True,
            "same_selected_tile_and_base_caption": True, "additional_treasury_credit": 1,
        })

    def test_original_save_selector_and_reload_restore_the_same_baseline(self):
        opened, draft, load = (self.points[step] for step in ("save-open", "save-draft", "load-open"))
        filename = self.case["input"]["save_name"]
        self.assertTrue(opened["filename"]["selected"])
        self.assertEqual(opened["filename"]["glyph"]["label"], "DEIRDRE OF THE GAIANS, 2101.SAV")
        self.assertFalse(draft["filename"]["selected"])
        self.assertEqual(draft["filename"]["glyph"]["label"], filename)
        self.assertEqual(load["filename"]["glyph"]["label"], filename)
        self.assertEqual([item["label"]["label"] for item in load["entries"] if item["selected"]], [filename])
        self.assert_click_inside("save-written", draft["buttons"]["ok"]["bounds"])
        self.assert_click_inside("load-summary", load["buttons"]["ok"]["bounds"])
        self.assert_click_inside("loaded-map", self.points["load-summary"]["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["loaded-map"], self.points["save-written"])
        self.assertEqual(self.points["loaded-city"]["stock_grid"]["stock"], 12)

    def test_picker_measures_real_energy_offer_and_commit(self):
        start, selected = (self.points[step] for step in ("change-open", "stockpile-focus"))
        self.assertEqual((start["selected_index"], selected["selected_index"]), (2, 3))
        card = selected["cards"][3]
        self.assertEqual((card["option"]["label"], card["bounds"]), (STOCKPILE, [581, 69, 713, 174]))
        self.assertEqual(selected["stockpile"], {
            "rate": {"label": "1 ENERGY PER TURN", "bounds": [607, 153, 686, 162]},
            "conversion": {"label": "MINERALS TO ENERGY", "bounds": [605, 161, 692, 172]},
        })
        self.assert_click_inside("stockpile-focus", start["cards"][3]["bounds"])
        self.assert_click_inside("stockpile-selected", selected["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["stockpile-selected"]["project"]["label"], STOCKPILE)
        self.assertEqual(self.points["stockpile-selected"]["economy"]["bonus"]["amount"], 0)

    def test_paired_ordinary_turns_measure_different_minerals_and_one_extra_credit(self):
        start, control, stockpile = (self.points[step] for step in
                                    ("control-before-report", "control-after-report", "stockpile-after-report"))
        for point, project, minerals, cost in ((start, FORMERS, 12, 20), (control, FORMERS, 14, 20),
                                                (stockpile, STOCKPILE, 0, 0)):
            row = point["row"]
            self.assertEqual(row["project"]["label"], project)
            self.assertEqual((row["stock_display"]["amount"], row["stock_display"]["cost"]), (minerals, cost))
            self.assertEqual(point["reserve_label"]["bounds"], [491, 606, 594, 613])
        self.assertEqual(self.points["stockpile-before-report"]["row"], stockpile["row"])
        self.assertEqual(self.points["stockpile-turn-result"]["project"], {
            "label": STOCKPILE, "bounds": [-9, 14, 88, 25], "space": "base-caption-top-left-pixels",
        })
        for prefix in ("control", "stockpile"):
            warning, yes = (self.points[f"{prefix}-turn-{tail}"]["dialog"] for tail in ("warning", "confirm"))
            self.assertTrue(warning["choices"]["cancel"]["selected"])
            self.assertTrue(yes["choices"]["yes"]["selected"])
            self.assert_click_inside(f"{prefix}-turn-result", yes["ok"]["bounds"])
            point = self.points[f"{prefix}-after-city"]
            self.assertEqual(point["minerals_intake"]["amount"], 2)
            self.assertEqual(point["year"]["label"], "M.Y. 2102")
            self.assertEqual(point["queue"]["waiting"], [])
            self.assertNotIn("edit_base", point)
        self.assertEqual(self.points["control-after-city"]["economy"]["bonus"]["amount"], 0)
        self.assertEqual(self.points["stockpile-after-city"]["economy"]["bonus"],
                         {"amount": 1, "marked": True, "bounds": [607, 447, 618, 456]})

    def test_original_editor_readback_after_both_turns_preserves_city_and_stock(self):
        field = self.points["stored-minerals"]["field"]
        self.assertEqual((field["title"]["label"], field["value"], field["value_bounds"]),
                         ("SET MINERALS ACCUMULATED", 12, [253, 374, 267, 386]))
        self.assert_click_inside("readback-canceled", field["buttons"]["cancel"]["bounds"])
        before, after = (self.points[step] for step in ("editor-city", "readback-canceled"))
        self.assertEqual({key: value for key, value in before.items() if key != "edit_base"},
                         {key: value for key, value in after.items() if key != "edit_base"})
        self.assertEqual(before["edit_base"]["glyph"], after["edit_base"]["glyph"])
        ordinary = self.points["stockpile-after-city"]
        self.assertEqual(ordinary["roster"], self.points["control-after-city"]["roster"])
        self.assertEqual(ordinary["facilities"], self.points["control-after-city"]["facilities"])
        self.assertEqual(ordinary["population"]["population"], 1)
        ordered = [item["id"] for item in self.trace]
        self.assertGreater(ordered.index("editor-warning"), ordered.index("stockpile-after-report"))


if __name__ == "__main__":
    unittest.main()
