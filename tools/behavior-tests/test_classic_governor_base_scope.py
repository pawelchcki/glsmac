"""Verify the original two-city Governor scope and its measured report and city controls."""

import unittest
from pathlib import Path

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
GAIA = "GAIA'S LANDING"
GROVE = "TEST GROVE"


class ClassicGovernorBaseScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-governor-base-scope.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-governor-base-scope.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {p["id"]: p["paint"] for p in cls.trace}
        cls.steps = {s["id"]: s for s in cls.case["input"]["steps"]}

    def inside(self, step, box):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = box
        self.assertTrue(left <= x < right and top <= y < bottom, (step, box))

    def test_repeat_metadata_and_frozen_landing(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 35)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-advanced-governor.json"),
                                        read_json(UI / "cases/classic-advanced-governor.json"))
        accepted = earlier[self.case["input"]["settings_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.trace[:3], accepted["trace"][:3])
        self.assertEqual(self.output["preserved"], {"treasury": True, "post_founding_mineral_stocks": True,
                                                    "test_grove_project_after_bulk_enable": True})

    def test_actual_second_gaian_city_founded_with_editor_disabled(self):
        self.assertEqual(self.points["build-site"], {"terrain": "land", "steps_from_capital": 2})
        selected = [row["label"] for row in self.points["create-pod"]["rows"] if row["selected"]]
        self.assertEqual(selected, ["COLONY POD"])
        unit = self.points["pod-ready-editor-off"]
        self.assertEqual([unit[k]["label"] for k in ("unit", "home", "moves", "editor")],
                         ["COLONY POD", GAIA, "MOVES:1", "SCENARIO EDITOR DEACTIVATED."])
        self.assertEqual(self.steps["build-name-default"]["actions"], [{"click": "pod-sprite"}, "b"])
        self.assertEqual(self.points["build-name-default"]["initial_name"],
                         {"selected": True, "present": True, "selection_origin": [323, 294]})
        draft = self.points["build-name-test-grove"]
        self.assertEqual(draft["name"], {"label": GROVE, "bounds": [323, 298, 398, 310]})
        self.inside("founding-archive", draft["buttons"]["ok"]["bounds"])
        notice = self.points["founding-notice"]
        self.assertEqual(notice["founding"]["label"], "TEST GROVE FOUNDED IN 2101.")
        self.inside("test-grove-founded", notice["ok"]["bounds"])
        self.assertEqual(self.points["test-grove-founded"]["base"]["label"], GROVE)
        self.assertEqual([row["city"]["label"] for row in self.points["starting-report"]["rows"]], [GAIA, GROVE])

    def test_original_row_focus_and_select_all(self):
        for step, selected in (
            ("starting-report", []), ("scope-test-grove", [1]), ("single-settings", [1]),
            ("reselect-test-grove", [1]), ("select-all", [0, 1]), ("both-settings-shows-gaia", [0, 1]),
            ("focus-gaia-only", [0]), ("gaia-active-reread", [0]), ("focus-test-grove-only", [1]),
            ("test-grove-active-reread", [1]), ("report-reopened", [0]),
        ):
            with self.subTest(step=step):
                observed = [i for i, row in enumerate(self.points[step]["rows"]) if row["selected"]]
                self.assertEqual(observed, selected)
        start = self.points["starting-report"]
        gaia, grove = start["rows"]
        self.assertEqual(gaia["city"]["bounds"], [240, 65, 330, 74])
        self.assertEqual(grove["city"]["bounds"], [240, 107, 312, 116])
        self.assertEqual(self.points["scope-test-grove"]["rows"][1]["bounds"], [193, 101, 831, 141])
        self.assertEqual(self.points["focus-gaia-only"]["rows"][0]["bounds"], [193, 59, 831, 99])
        self.inside("scope-test-grove", grove["bounds"])
        self.inside("focus-gaia-only", gaia["bounds"])
        self.inside("focus-test-grove-only", grove["bounds"])
        buttons = {entry["id"]: entry for entry in start["governor"]["governor_buttons"]}
        self.assertEqual(buttons["select-all"]["bounds"], [13, 602, 236, 622])
        self.assertEqual(buttons["advanced-settings"]["bounds"], [13, 712, 236, 732])
        self.inside("select-all", buttons["select-all"]["bounds"])
        self.inside("both-settings-shows-gaia", buttons["advanced-settings"]["bounds"])

    def test_per_base_then_bulk_settings_reach_two_distinct_cities(self):
        settings = self.points["single-settings"]["settings"]
        options = settings["options"]
        self.assertEqual(len(options), 19)
        self.assertEqual([i for i, option in enumerate(options) if not option["checked"]], [1, 2, 18])
        flag = options[0]
        self.assertEqual(flag["checkbox"], [185, 174, 203, 192])
        off = [{**flag, "checked": False}, *options[1:]]
        for identity, name, wanted in (
            ("single-settings", GROVE, options), ("single-off-draft", GROVE, off),
            ("both-settings-shows-gaia", GAIA, options), ("both-off-draft", GAIA, off),
            ("both-off-reread", GAIA, off), ("both-on-draft", GAIA, options),
            ("gaia-active-reread", GAIA, options), ("test-grove-active-reread", GROVE, options),
        ):
            with self.subTest(identity=identity):
                modal = self.points[identity]["settings"]
                self.assertEqual(modal["title"]["label"], f"GOVERNOR SETTINGS FOR {name}")
                self.assertEqual(modal["options"], wanted)
        for identity in ("single-off-draft", "both-off-draft", "both-on-draft"):
            self.inside(identity, flag["checkbox"])
        for identity in ("single-off-applied", "both-off-applied", "both-on-applied"):
            self.inside(identity, settings["buttons"]["ok"]["bounds"])
        for identity, active in (
            ("starting-report", (True, True)), ("single-off-applied", (True, False)),
            ("both-off-applied", (False, False)), ("both-on-applied", (True, True)),
            ("report-reopened", (True, True)),
        ):
            rows = self.points[identity]["rows"]
            self.assertEqual(tuple(row["governor_active"] for row in rows), active)
            for index, row in enumerate(rows):
                if active[index]:
                    self.assertNotIn("status", row)
                else:
                    self.assertEqual(row["status"], {
                        "label": "GOVERNOR OFF", "bounds": [260, 85 + 42 * index, 332, 94 + 42 * index],
                    })

    def test_branch_specific_project_and_independent_city_rereads(self):
        for identity, projects in (
            ("starting-report", (("FORMERS", 20), ("SCOUT PATROL", 10))),
            ("both-off-applied", (("FORMERS", 20), ("SCOUT PATROL", 10))),
        ):
            rows = self.points[identity]["rows"]
            self.assertEqual(tuple((r["project"]["label"], r["project_cost"]) for r in rows), projects)
            self.assertEqual(self.points[identity]["campaign_footer"]["year"]["label"], "MISSION YEAR 2101")
        for identity in ("both-on-applied", "report-reopened"):
            gaia, grove = self.points[identity]["rows"]
            self.assertEqual((gaia["project"]["label"], gaia["project_cost"]), ("FORMERS", 20))
            self.assertEqual(grove["project"], {"unit_visible": True})
            self.assertEqual(self.points[identity]["campaign_footer"]["year"]["label"], "MISSION YEAR 2101")
            self.assertEqual(self.steps[identity]["projects"][1], ["SCOUT PATROL", "COLONY POD"])
        self.assertEqual(self.points["both-on-draft"]["rows"][1]["project"]["label"], "SCOUT PATROL")
        for identity, name, project in (
            ("test-grove-founded", GROVE, "SCOUT PATROL"), ("gaia-city-open", GAIA, "FORMERS"),
            ("next-city-test-grove", GROVE, None), ("previous-city-gaia", GAIA, "FORMERS"),
        ):
            city = self.points[identity]
            self.assertEqual(city["base"]["label"], name)
            if project:
                self.assertEqual(city["project"]["label"], project)
            else:
                self.assertEqual(city["project"], {"unit_visible": True})
                self.assertEqual(self.steps[identity]["project"], ["SCOUT PATROL", "COLONY POD"])
            self.assertEqual((city["year"]["label"], city["population"]["amount"]), ("M.Y. 2101", 1))
            self.assertTrue(city["governor"]["governor"]["enabled"])
        gaia = self.points["gaia-city-open"]
        grove = self.points["next-city-test-grove"]
        self.assertEqual(gaia, self.points["previous-city-gaia"])
        self.assertEqual(gaia["city_arrows"], {"previous": [270, 585, 288, 618], "next": [737, 585, 755, 618]})
        self.inside("next-city-test-grove", gaia["city_arrows"]["next"])
        self.inside("previous-city-gaia", grove["city_arrows"]["previous"])


if __name__ == "__main__":
    unittest.main()
