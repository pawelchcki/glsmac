"""Check original classic Scout ownership transfer and View mode reversal."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FACTIONS = ["ALIENS", "GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]
COLONY = "GAIA'S LANDING"
FORMERS = "FORMERS"
SCOUT = "SCOUT PATROL"


class ClassicScenarioEditOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-edit-owner.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-edit-owner.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, (x, y), bounds))

    def test_repeat_binding_and_no_year_advance(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace], [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 32)
        city = validate_observations(
            read_json(UI / "observations/smac-gog-classic-city-production-locations.json"),
            read_json(UI / "cases/classic-city-production-locations.json"),
        )[self.case["input"]["city_prefix"]]
        self.assertEqual(self.output["prefix"], city["prefix"])
        self.assertEqual({p["year"]["label"] for p in self.points.values() if "year" in p}, {"MISSION YEAR 2101"})
        self.assertEqual(self.output["preserved"], {
            "selected_tile": True, "map_base_anchor": True, "treasury": True,
            "city_minerals": True, "city_supported_roster": True,
        })

    def test_real_guard_unit_and_switch_to_hive(self):
        guard_draft = self.points["guard-formers-focused"]["design"]
        self.assertEqual([r["label"] for r in guard_draft["rows"] if r["selected"]], [FORMERS])
        self.inside("guard-created", guard_draft["buttons"]["ok"]["bounds"])
        created = self.points["guard-created"]
        original = self.points["gaian-scout-selected"]
        self.assertEqual(created["unit"]["name"]["label"], FORMERS)
        self.assertEqual(created["unit"]["home"]["label"], COLONY)
        self.assertEqual(created["unit"]["moves"]["label"], "MOVES:1")
        self.inside("gaian-scout-selected", created["stack"]["occupants"][2]["frame"])
        self.assertEqual(original["unit"]["name"]["label"], SCOUT)
        self.assertEqual(original["unit"]["home"]["label"], "INDEPENDENT")

        start = self.points["gaian-owner-current"]["owner"]
        focused = self.points["hive-owner-focused"]["owner"]
        self.assertEqual(start["title"], {"label": "SELECT UNIT OWNER", "bounds": [437, 266, 582, 276]})
        self.assertEqual(start["list_frame"], [208, 290, 814, 445])
        self.assertEqual([r["label"] for r in start["rows"]], FACTIONS)
        self.assertEqual([r["bounds"] for r in start["rows"]],
                         [[211, top, 811, top + 16] for top in range(293, 427, 19)])
        self.assertEqual([r["label"] for r in start["rows"] if r["selected"]], ["GAIANS"])
        self.assertEqual([r["label"] for r in focused["rows"] if r["selected"]], ["HIVE"])
        self.inside("hive-owner-focused", start["rows"][2]["bounds"])
        self.inside("hive-owner-confirmed", focused["buttons"]["ok"]["bounds"])

        transferred = self.points["hive-owner-confirmed"]
        self.assertEqual(transferred["unit"], created["unit"])
        self.assertEqual(transferred["stack"]["occupants"][:2], created["stack"]["occupants"][:2])
        self.assertEqual([u["name"] for u in transferred["stack"]["occupants"]], [COLONY, FORMERS, SCOUT])
        self.assertEqual(transferred["stack"]["occupants"][2]["owner_marker"],
                         {"owner": "HIVE", "rgb": [0, 0, 255], "bounds": [282, 713, 298, 736]})
        self.assertEqual(transferred["stack"]["occupants"][2]["stats"], original["stack"]["occupants"][2]["stats"])
        self.inside("foreign-stack-click", transferred["stack"]["occupants"][2]["frame"])
        self.assertEqual(self.points["foreign-stack-click"], transferred)

    def test_view_mode_selects_the_foreign_unit_and_restores_owner(self):
        self.assertEqual(self.steps["view-mode-start"]["actions"], ["v"])
        original = self.points["view-mode-unit-picker"]["unit_picker"]
        focused = self.points["foreign-scout-picker-focus"]["unit_picker"]
        self.assertEqual(original["title"], {"label": "SELECT UNIT TO EDIT", "bounds": [436, 314, 583, 324]})
        self.assertEqual(original["list_frame"], [208, 338, 814, 427])
        self.assertEqual([r["glyph"]["label"] for r in original["rows"]], ["GREEN FORMERS", "GREEN SCOUT PATROL"])
        self.assertEqual([r["icon"] for r in focused["rows"]], [[219, 345, 253, 376], [219, 385, 241, 409]])
        self.assertEqual([r["owner_marker"]["owner"] for r in original["rows"]], ["GAIANS", "HIVE"])
        self.assertEqual([r["highlight"] for r in original["rows"]], [[211, 344, 261, 382], None])
        self.assertEqual([r["highlight"] for r in focused["rows"]], [None, [211, 384, 261, 422]])
        self.assertEqual(focused["buttons"]["cancel"]["bounds"], [514, 439, 811, 459])
        self.inside("foreign-scout-picker-focus", focused["rows"][1]["highlight"])
        self.inside("foreign-scout-editor", focused["buttons"]["ok"]["bounds"])
        current = self.points["hive-owner-reread"]["owner"]
        self.assertEqual(current, self.points["hive-owner-focused"]["owner"])
        self.inside("gaian-owner-focused", current["rows"][1]["bounds"])
        self.assertEqual(self.points["gaian-owner-focused"]["owner"], self.points["gaian-owner-current"]["owner"])
        self.inside("gaian-owner-restored", current["buttons"]["ok"]["bounds"])
        restored = self.points["gaian-owner-restored"]
        self.assertEqual(restored["stack"], self.points["guard-created"]["stack"])
        final = self.points["editor-map-restored"]
        self.assertEqual(final["stack"], self.points["gaian-scout-selected"]["stack"])
        self.assertEqual(final["unit"], self.points["gaian-scout-selected"]["unit"])
        self.assertEqual(final["unit"]["order"]["label"], "NO ORDERS")
        self.assertFalse(final["menu_open"])

    def test_city_stationed_subpane_tracks_the_faction_while_support_holds(self):
        before, during, after = (self.points[identity] for identity in (
            "support-before-transfer", "support-during-transfer", "support-after-restoration",
        ))
        self.assertEqual(before, after)
        self.assertEqual(before["supported"], during["supported"])
        self.assertEqual(during["supported"]["frame"], [783, 571, 1016, 759])
        self.assertEqual(during["supported"]["icon"], {"label": "Supported Formers", "bounds": [880, 665, 921, 694]})
        self.assertEqual(during["stationed"]["frame"], [244, 703, 764, 759])
        self.assertEqual([r["name"] for r in during["stationed"]["units"]], [FORMERS, SCOUT])
        self.assertEqual(during["stationed"]["units"][0], before["stationed"]["units"][0])
        unit = during["stationed"]["units"][1]
        self.assertEqual(unit["owner_marker"], {"owner": "HIVE", "rgb": [0, 0, 255], "bounds": [313, 711, 329, 734]})
        self.assertEqual(unit["stats"], before["stationed"]["units"][1]["stats"])


if __name__ == "__main__":
    unittest.main()
