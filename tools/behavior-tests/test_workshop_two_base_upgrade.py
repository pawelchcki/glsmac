"""Verify the original two-base Workshop retrofit and its production queue effects."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-two-base-upgrade"
PAIRED = "design-workshop-queued-upgrade"
BASELINE = "design-workshop-upgrade"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


def pack(slug):
    case_table = read_json(UI / f"cases/{slug}.json")
    record = read_json(UI / f"observations/smacx-gog-2.0-{slug}.json")
    output, = validate_observations(record, case_table).values()
    return case_table["cases"][0], record, output["trace"]


class WorkshopTwoBaseUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.trace = pack(SLUG)
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    @staticmethod
    def own_cities(point):
        return {row["id"]: (row["current"], row["waiting"]) for row in point["cities"] if row["owner"] == 1}

    def test_repeat_matches_independent_natural_source_birth_and_original_runtime(self):
        _, prior, known = pack(BASELINE)
        _, paired, _ = pack(PAIRED)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.record["reference"]["source_adapter_sha256"], prior["reference"]["adapter_sha256"])
        self.assertEqual(self.record["reference"]["paired_adapter_sha256"], paired["reference"]["adapter_sha256"])
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], prior["reference"][key])
        prior_birth, = [row for row in known if row["action"] == "advance-turn-2104"]
        for key in ("world", "energy", "map_selection"):
            self.assertEqual(self.points["original-born"][key], prior_birth[key])
        self.assertEqual(len(self.trace), 36)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 1056)
        for step, point in zip(self.case["input"]["steps"], self.trace, strict=True):
            self.assertEqual((point["action"], point["screen"], point["controls"], point["world"]["turn"]),
                             (step["id"], step["screen"], step["controls"], step["turn"]))
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(set(point["energy"]), set("1234567"))

    def test_original_editor_authors_a_pod_and_minerals_then_original_turn_builds_unit(self):
        founding = self.points["name-new-city"]
        pod, = [row for row in founding["world"]["units"] if row["runtime_id"] == 8]
        self.assertEqual((pod["owner"], pod["prototype_id"], pod["x"], pod["y"], pod["home_base_id"]), (1, 0, 23, 67, 0))
        first_city = self.points["new-born-city"]
        self.assertFalse(any(row["runtime_id"] == 8 for row in first_city["world"]["units"]))
        base = first_city["world"]["bases"][7]
        self.assertEqual((base["owner"], base["x"], base["y"], base["project_id"], base["raw_minerals"]),
                         (1, 23, 67, 64, 10))
        self.assertEqual(self.elements("new-born-city")["city-name"]["label"], "GARDEN OF PARADISE")
        selected = self.points["select-second-laser-project"]["picker"]
        self.assertEqual(selected["options"][selected["selected_index"]]["native_id"], 66)
        self.assertEqual(self.elements("select-second-laser-project")["option-0"]["bounds"], [176, 69, 308, 174])
        staged = self.points["set-mineral-input"]
        self.assertEqual((staged["world"]["bases"][7]["project_id"], staged["world"]["bases"][7]["raw_minerals"]), (66, 15))
        self.assertTrue(staged["editor"]["active"])
        self.assertEqual(self.points["editor-off"]["editor"], {"active": False, "used": True})
        researched = self.points["next-turn-research"]
        self.assertFalse(researched["editor"]["active"])
        born = self.points["second-unit-born"]
        unit, = [row for row in born["world"]["units"] if row["runtime_id"] == 8]
        self.assertEqual((unit["owner"], unit["prototype_id"], unit["x"], unit["y"], unit["home_base_id"]), (1, 66, 23, 67, 7))
        self.assertEqual(born["world"]["bases"][7]["raw_minerals"], 0)
        self.assertEqual(born["world"]["turn"], 5)

    def test_two_unit_quote_and_decline_preserve_prepared_world(self):
        source = self.points["select-built-source"]
        self.assertEqual(self.own_cities(source), {0: (66, [66, 2, 66]), 7: (66, [2, 66, 65])})
        fields = ("world", "cities", "prototypes", "energy", "map_selection", "editor", "draft")
        for action, selected in (("request-upgrade", 0), ("reopen-upgrade", 0), ("select-confirm", 1)):
            with self.subTest(action=action):
                point = self.points[action]
                quote = point["upgrade_quote"]
                self.assertEqual((quote["cost_energy"], quote["available_energy"], quote["selected"]), (80, 115, selected))
                self.assertEqual(quote["caption"], "OPERATIONS DIRECTOR")
                layout = self.elements(action)
                self.assertEqual(layout["choice-highlight"]["parent"], f"choice-{selected}")
                self.assertTrue(layout[f"choice-{selected}"]["selected"])
                self.assertFalse(layout[f"choice-{1 - selected}"]["selected"])
                self.assertEqual(layout["ok-label"]["label"], "OK")
                for key in fields:
                    self.assertEqual(point[key], source[key])
        for key in fields:
            self.assertEqual(self.points["decline-upgrade"][key], source[key])

    def test_confirm_retrofits_same_two_units_and_only_matching_projects_and_orders(self):
        before = self.points["select-confirm"]
        after = self.points["confirm-upgrade"]
        units = [dict(row, prototype_id=65, prototype_name="Laser Squad") if row["runtime_id"] in (7, 8) else row
                 for row in before["world"]["units"]]
        bases = [dict(row, project_id=65) if row["runtime_id"] in (0, 7) else row for row in before["world"]["bases"]]
        self.assertEqual(after["world"], dict(before["world"], units=units, bases=bases))
        self.assertEqual(after["energy"], dict(before["energy"], **{"1": 35}))
        self.assertEqual(after["prototypes"], [row for row in before["prototypes"] if row["slot"] != 66])
        self.assertEqual(after["draft"]["slot"], 65)
        self.assertEqual(self.own_cities(after), {0: (65, [65, 2, 65]), 7: (65, [2, 65, 65])})
        self.assertEqual([row for row in after["cities"] if row["owner"] != 1],
                         [row for row in before["cities"] if row["owner"] != 1])
        self.assertEqual(after["editor"], {"active": False, "used": True})

    def test_painted_usage_and_reopened_queues_preserve_both_independent_views(self):
        for action, count in (("select-built-source", 5), ("decline-upgrade", 5), ("confirm-upgrade", 1)):
            with self.subTest(action=action):
                layout = self.elements(action)
                self.assertEqual(layout["active-count"]["label"], "2 ACTIVE")
                self.assertEqual(layout["production-count"]["label"], f"{count} IN PRODUCTION")
        for action, expected in (
            ("inspect-first-waiting-queue", ["LASER SQUAD", "SCOUT PATROL", "LASER SQUAD"]),
            ("inspect-second-waiting-queue", ["SCOUT PATROL", "LASER SQUAD", "LASER SQUAD"]),
        ):
            with self.subTest(action=action):
                layout = self.elements(action)
                self.assertEqual(layout["active-project"]["label"], "LASER SQUAD")
                self.assertEqual([layout[f"waiting-{i}"]["label"] for i in (1, 2, 3)],
                                 [f"{i}. {name}" for i, name in enumerate(expected, start=1)])
                options = [layout[f"option-{i}"] for i in range(20)]
                native_ids = [row["native_id"] for row in options if row["occupied"]]
                self.assertIn(65, native_ids)
                self.assertNotIn(66, native_ids)
                for name in ("help", "ok", "replace", "insert", "delete", "cancel"):
                    self.assertEqual(layout[f"queue-{name}"]["measurement"], "native-rect-and-paint")
        self.assertEqual(self.points["navigate-to-first-city"]["city"], 0)
        self.assertEqual(self.elements("navigate-to-first-city")["previous-city"]["bounds"], [270, 585, 288, 618])
        final = self.elements("final-map")
        self.assertEqual(final["map-city-0"]["bounds"], [296, 235, 377, 246])
        self.assertEqual(final["map-city-7"]["bounds"], [476, 235, 581, 244])
        self.assertEqual(final["map-project-0"]["label"], "LASER SQUAD")
        self.assertEqual(final["map-project-7"]["label"], "LASER SQUAD")

    def test_locations_are_distinct_and_inside_the_original_viewport(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                layout = point["locations"]
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                elements = layout["elements"]
                ids = {row["id"] for row in elements}
                self.assertEqual(len(ids), len(elements))
                for element in elements:
                    left, top, right, bottom = element["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(element["parent"], ids | {None})


if __name__ == "__main__":
    unittest.main()
