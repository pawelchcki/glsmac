"""Verify original Retire across two cities with matching and unrelated production."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-two-base-retirement"
PAIRED = "design-workshop-two-base-upgrade"
EXE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
NATIVE_GUARDS = ("world", "cities", "energy", "prototypes", "map_selection", "draft", "editor")


def pack(slug):
    suite = read_json(UI / f"cases/{slug}.json")
    record = read_json(UI / f"observations/smacx-gog-2.0-{slug}.json")
    result, = validate_observations(record, suite).values()
    return suite["cases"][0], record, result["trace"]


class WorkshopTwoBaseRetirementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.trace = pack(SLUG)
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    @staticmethod
    def own_cities(point):
        return {row["id"]: (row["current"], row["waiting"]) for row in point["cities"] if row["owner"] == 1}

    def test_exact_original_repeats_use_the_verified_two_unit_two_queue_preparation(self):
        _, funded, traced = pack(PAIRED)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXE)
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], funded["reference"][key])
        self.assertEqual(self.record["reference"]["paired_adapter_sha256"], funded["reference"]["adapter_sha256"])
        start = self.case["input"]["start_checkpoint"]
        source, = [dict(point) for point in traced if point["action"] == start]
        del source["upgrade_quote"]
        self.assertEqual(self.trace[0], source)
        self.assertEqual(len(self.trace), 12)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 481)
        for step, point in zip(self.case["input"]["steps"], self.trace[1:], strict=True):
            self.assertEqual((point["action"], point["screen"], point["controls"]),
                             (step["id"], step["screen"], step["controls"]))
            self.assertEqual(point["world"]["turn"], 5)
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(point["editor"], {"active": False, "used": True})

    def test_warning_identifies_two_units_and_default_responds_without_disbanding(self):
        initial = self.points["select-built-source"]
        self.assertEqual(self.own_cities(initial), {0: (66, [66, 2, 66]), 7: (66, [2, 66, 65])})
        for action, selected in (("request-retire", "decline"), ("reopen-retire", "decline"),
                                 ("select-confirmation", "confirm")):
            with self.subTest(action=action):
                point = self.points[action]
                for name in NATIVE_GUARDS:
                    self.assertEqual(point[name], initial[name])
                layout = self.elements(action)
                self.assertEqual(layout["caption"]["label"], "CHIEF ENGINEER")
                self.assertEqual([layout[f"warning-{i}"]["label"] for i in (0, 1)], [
                    'DO YOU WISH TO RETIRE THE "LASER INFANTRY" DESIGN? 2 UNITS OF THAT',
                    "TYPE STILL IN OPERATION WILL BE DISBANDED.",
                ])
                self.assertEqual(layout["decline"]["label"], "NEVER MIND.")
                self.assertEqual(layout["confirm"]["label"], 'RETIRE "LASER INFANTRY" DESIGN.')
                self.assertEqual(layout["choice-highlight"]["parent"], selected)
                self.assertEqual([row["id"] for row in layout.values() if row["role"] == "option" and row["selected"]],
                                 [selected])
                self.assertEqual(layout["ok-label"]["label"], "OK")
        self.assertEqual(self.elements("select-confirmation")["choice-highlight"]["bounds"], [183, 449, 838, 469])
        declined = self.points["decline-retire"]
        for name in NATIVE_GUARDS:
            self.assertEqual(declined[name], initial[name])
        self.assertEqual(self.elements("decline-retire")["active-count"]["label"], "2 ACTIVE")
        self.assertEqual(self.elements("decline-retire")["production-count"]["label"], "5 IN PRODUCTION")

    def test_confirm_disbands_two_units_and_removes_all_orders_for_the_retired_design(self):
        before = self.points["select-confirmation"]
        after = self.points["confirm-retire"]
        self.assertEqual([row["runtime_id"] for row in before["world"]["units"] if row["prototype_id"] == 66], [7, 8])
        self.assertEqual(after["world"], dict(before["world"],
            units=[row for row in before["world"]["units"] if row["runtime_id"] not in (7, 8)],
            bases=[dict(row, project_id=-69) if row["runtime_id"] in (0, 7) else row for row in before["world"]["bases"]]))
        self.assertEqual(after["energy"], before["energy"])
        self.assertEqual(after["energy"]["1"], 115)
        self.assertEqual([row["raw_minerals"] for row in after["world"]["bases"] if row["owner"] == 1], [1, 0])
        self.assertEqual(after["prototypes"], [row for row in before["prototypes"] if row["slot"] != 66])
        self.assertEqual([row for row in after["cities"] if row["owner"] != 1],
                         [row for row in before["cities"] if row["owner"] != 1])
        self.assertEqual(self.own_cities(after), {0: (-69, [2]), 7: (-69, [2, 65])})
        self.assertEqual(after["map_selection"]["unit_runtime_id"], -1)
        layout = self.elements("confirm-retire")
        self.assertEqual(layout["draft-name"]["label"], "SCOUT INFANTRY")
        self.assertEqual(layout["vacated-slot"]["label"], "EMPTY SLOT #3")
        self.assertEqual(layout["vacated-slot"]["bounds"], [387, 706, 457, 756])

    def test_reopened_cities_and_queues_show_stockpile_and_keep_unrelated_options(self):
        for action, expected, offers, waiting_focus, picker_focus in (
            ("inspect-landing-queue", [2], [65, 64, 2, 0, 69, 73], 2, -1),
            ("inspect-garden-queue", [2, 65], [65, 64, 2, 0, 1, 69, 73], 3, 0),
        ):
            with self.subTest(action=action):
                layout = self.elements(action)
                point = self.points[action]
                self.assertEqual(layout["active-project"]["label"], "STOCKPILE ENERGY")
                self.assertEqual(layout["active-project"]["bounds"], [36, 643, 101, 666])
                self.assertEqual([layout[f"waiting-{i}"]["native_id"] for i in (1, 2, 3)],
                                 expected + [None] * (3 - len(expected)))
                self.assertTrue(layout[f"waiting-{waiting_focus}"]["selected"])
                self.assertEqual([row["native_id"] for row in point["picker"]["options"]], offers)
                self.assertEqual(point["picker"]["selected_index"], picker_focus)
                self.assertEqual([i for i in range(20) if layout[f"option-{i}"]["selected"]],
                                 [] if picker_focus == -1 else [picker_focus])
                self.assertEqual([layout[f"option-{i}"]["native_id"] for i in range(len(offers))], offers)
                for name in ("help", "ok", "replace", "insert", "delete", "cancel"):
                    self.assertEqual(layout[f"queue-{name}"]["measurement"], "native-rect-and-paint")

    def test_map_caption_temporarily_disagrees_with_already_changed_native_project(self):
        found = self.elements("immediate-map")
        after = self.elements("return-to-map")
        self.assertEqual((found["map-project-0"]["label"], found["map-project-0"]["native_id"]),
                         ("LASER INFANTRY", -69))
        self.assertEqual((found["map-project-7"]["label"], found["map-project-7"]["native_id"]),
                         ("STOCKPILE ENERGY", -69))
        self.assertEqual([(after[f"map-project-{i}"]["label"], after[f"map-project-{i}"]["native_id"]) for i in (0, 7)],
                         [("STOCKPILE ENERGY", -69)] * 2)
        self.assertEqual(found["map-project-0"]["bounds"], [296, 249, 376, 260])
        self.assertEqual(after["map-project-0"]["bounds"], [287, 345, 384, 356])
        for layout in (found, after):
            for identity in (0, 7):
                self.assertLessEqual(layout[f"map-city-{identity}"]["bounds"][3],
                                     layout[f"map-project-{identity}"]["bounds"][1])
        for key in ("world", "cities", "energy", "prototypes"):
            self.assertEqual(self.points["immediate-map"][key], self.points["return-to-map"][key])

    def test_all_elements_have_exclusive_original_viewport_bounds_and_valid_parents(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                locations = point["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                elements = locations["elements"]
                identities = {row["id"] for row in elements}
                self.assertEqual(len(elements), len(identities))
                for row in elements:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(row["parent"], identities | {None})


if __name__ == "__main__":
    unittest.main()
