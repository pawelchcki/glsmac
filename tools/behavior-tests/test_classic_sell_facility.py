"""Verify original normal Scrap and Recycle sale, cancellation, and same-turn denial."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicSellFacilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-sell-facility.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-sell-facility.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_fresh_original_sale_matches_installation_fixture_then_exits_editor(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 35)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        accepted = validate_observations(
            read_json(UI / "observations/smac-gog-classic-scenario-base-facilities.json"),
            read_json(UI / "cases/classic-scenario-base-facilities.json"),
        )[self.case["input"]["installation_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.trace[:15], accepted["trace"][:15])
        disabled = self.points["editor-deactivated"]
        row, = (r for r in disabled["menu"]["child"]["rows"] if r.get("label") == "OMNISCIENT VIEW")
        self.assertEqual(row["tone"], "dark")
        for step in self.case["input"]["steps"]:
            if step["view"] == "normal-city":
                self.assertFalse(self.points[step["id"]]["editor_available"])

    def test_local_facility_menu_and_recycle_confirmation_foci(self):
        menu = self.points["tank-menu-before-cancel"]["dialog"]
        self.assertEqual(menu, self.points["tank-menu-before-sale"]["dialog"])
        self.assertEqual(menu["title"], {"label": "FACILITY RECYCLING TANKS", "bounds": [411, 251, 607, 261]})
        self.assertEqual(menu["title_frame"], [177, 243, 851, 270])
        self.assertEqual(menu["body_frame"], [380, 275, 849, 369])
        self.assertEqual(menu["illustration"], [178, 273, 378, 393])
        self.assertEqual([row["label"]["label"] for row in menu["choices"]], [
            "NEVER MIND.", "CONSULT DATALINKS.", "SCRAP AND RECYCLE.",
            "SCRAP AND RECYCLE RECYCLING TANKS AT ALL BASES.",
        ])
        self.assertEqual([row["bounds"] for row in menu["choices"]],
                         [[183, top, 838, top + 20] for top in (399, 421, 443, 465)])
        self.assertEqual([row["selected"] for row in menu["choices"]], [True, False, False, False])
        for phase in ("first-single-scrap-focused", "second-single-scrap-focused"):
            self.inside(phase, menu["choices"][2]["bounds"])
            self.assertEqual([row["selected"] for row in self.points[phase]["dialog"]["choices"]],
                             [False, False, True, False])
        self.assertEqual(menu["ok"]["bounds"], [183, 501, 838, 521])

        offer = self.points["sale-offer-before-cancel"]["dialog"]
        self.assertEqual(offer, self.points["sale-offer-before-confirm"]["dialog"])
        self.assertEqual(offer["offered_energy"], 20)
        self.assertEqual(offer["title_frame"], [177, 264, 851, 291])
        self.assertEqual(offer["body_frame"], [383, 294, 846, 342])
        self.assertEqual(offer["lines"][1], {"label": "ENERGY RESERVES BY 20 CREDITS.", "bounds": [390, 320, 601, 335]})
        self.assertEqual(offer["ok"]["bounds"], [183, 479, 838, 499])
        self.assertEqual([row["selected"] for row in offer["choices"]], [True, False])
        focused = self.points["sale-accept-focused"]["dialog"]
        self.assertEqual([row["selected"] for row in focused["choices"]], [False, True])
        self.inside("sale-accept-focused", offer["choices"][1]["bounds"])
        for point in ("sale-offer-before-cancel", "sale-offer-before-confirm"):
            self.inside(point, menu["ok"]["bounds"])
        for point in ("sale-cancelled", "sale-confirmed"):
            self.inside(point, offer["ok"]["bounds"])

    def test_cancel_keeps_tanks_and_confirm_updates_proceeds_and_resource_rows(self):
        ready = self.points["ordinary-city-installed"]
        self.assertEqual(self.points["sale-cancelled"], ready)
        sold = self.points["sale-confirmed"]
        self.assertEqual(ready["facilities"]["rows"], [
            {"label": "HEADQUARTERS", "bounds": [720, 126, 794, 137]},
            {"label": "RECYCLING TANKS", "bounds": [720, 140, 808, 151]},
        ])
        self.assertEqual(sold["facilities"]["rows"], ready["facilities"]["rows"][:1])
        for point in ("tank-menu-before-cancel", "tank-menu-before-sale"):
            self.inside(point, ready["facilities"]["rows"][1]["bounds"])
        self.assertEqual(ready["reserves"], {"bounds": [183, 474, 240, 485], "change_from_opening": 0})
        self.assertEqual(sold["reserves"], {"bounds": [183, 474, 240, 485], "change_from_opening": 20})
        for phase, delta in ((ready, 1), (sold, 0)):
            self.assertEqual({key: data["change_from_start"] for key, data in phase["intakes"].items()},
                             {"nutrients": delta, "minerals": delta, "energy": delta})
            self.assertEqual(phase["stock_grid"]["stock"], 12)
            self.assertEqual(phase["city"]["project"]["label"], "FORMERS")
            self.assertEqual(phase["year"]["label"], "M.Y. 2101")
        self.assertEqual(self.points["old-tanks-row-clicked"], sold)
        self.assertEqual(self.points["sold-city-reopened"], sold)

        before_map = self.points["ordinary-map-before-sale"]
        after_map = self.points["ordinary-map-after-sale"]
        self.assertEqual(before_map["reserves"], {"bounds": [789, 743, 845, 754], "change_from_opening": 0})
        self.assertEqual(after_map["reserves"], {"bounds": [789, 743, 845, 754], "change_from_opening": 20})
        self.assertEqual(after_map, {**before_map, "reserves": after_map["reserves"]})
        self.assertEqual(after_map["year"]["label"], "MISSION YEAR 2101")

    def test_observed_same_turn_denial_on_headquarters_and_clean_return(self):
        sold = self.points["sale-confirmed"]
        self.inside("headquarters-menu", sold["facilities"]["rows"][0]["bounds"])
        menu = self.points["headquarters-menu"]["dialog"]
        self.assertEqual(menu["title"]["label"], "FACILITY HEADQUARTERS")
        self.assertEqual(menu["choices"][3]["label"]["label"], "SCRAP AND RECYCLE HEADQUARTERS AT ALL BASES.")
        self.assertTrue(self.points["headquarters-scrap-focused"]["dialog"]["choices"][2]["selected"])
        self.inside("headquarters-scrap-focused", menu["choices"][2]["bounds"])
        self.inside("same-turn-scrap-denied", menu["ok"]["bounds"])
        denied = self.points["same-turn-scrap-denied"]["dialog"]
        self.assertEqual(denied["title_frame"], [176, 291, 848, 315])
        self.assertEqual(denied["lines"], [{
            "label": "ONLY ONE BASE FACILITY PER TURN CAN BE SCRAPPED AND RECYCLED.",
            "bounds": [389, 325, 816, 340],
        }])
        self.assertEqual(denied["choices"], [])
        self.assertEqual(denied["ok"]["bounds"], [182, 454, 840, 474])
        self.inside("denial-closed", denied["ok"]["bounds"])
        self.assertEqual(self.points["denial-closed"], sold)
        self.assertEqual(self.points["restored-city-closed"], self.points["ordinary-map-after-sale"])
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True})


if __name__ == "__main__":
    unittest.main()
