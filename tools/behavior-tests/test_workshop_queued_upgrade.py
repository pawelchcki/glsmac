"""Validate original Workshop Upgrade across a built unit and its waiting production rows."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-queued-upgrade"
SOURCE = "design-workshop-upgrade"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
SOURCE_OFFERS = [66, 65, 64, 2, 0, 69, 73]
TARGET_OFFERS = SOURCE_OFFERS[1:]
FOOTER = ("help", "ok", "replace", "insert", "delete", "cancel")


class WorkshopQueuedUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases" / f"{SLUG}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{SLUG}.json")
        cls.case, = suite["cases"]
        cls.trace = validate_observations(cls.record, suite)[cls.case["id"]]["trace"]
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_independent_original_repeats_match_the_frozen_birth(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        source_suite = read_json(UI / "cases" / f"{SOURCE}.json")
        source_record = read_json(UI / "observations" / f"smacx-gog-2.0-{SOURCE}.json")
        output, = validate_observations(source_record, source_suite).values()
        built, = [row for row in output["trace"] if row["action"] == self.case["input"]["starting_checkpoint"]]
        for key in ("world", "energy", "human_base", "map_selection"):
            self.assertEqual(self.points["built-source"][key], built[key])
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], source_record["reference"][key])
        self.assertEqual(self.record["reference"]["source_adapter_sha256"], source_record["reference"]["adapter_sha256"])
        self.assertEqual(len(self.trace), 30)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 1160)
        self.assertEqual([row["action"] for row in self.trace], [step["id"] for step in self.case["input"]["steps"]])
        for step, point in zip(self.case["input"]["steps"], self.trace, strict=True):
            with self.subTest(action=point["action"]):
                self.assertEqual(point["control"], step.get("control"))
                self.assertEqual(point["screen"], step["screen"])
                self.assertEqual(point["world"]["turn"], step["turn"])
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(set(point["energy"]), set("1234567"))
                self.assertEqual([row["owner"] for row in point["rival_queues"]], list(range(2, 8)))
                self.assertEqual(point["queue"]["current"], point["human_base"]["project_id"])
                self.assertEqual(point["queue"]["size"], len(point["queue"]["waiting"]))

    def test_real_insert_increments_waiting_focus_and_preserves_source(self):
        for action, waiting, focus, selected in (
            ("open-queue", [], 1, 4),
            ("insert-first-source", [66], 2, 0),
            ("insert-scout", [66, 2], 3, 3),
            ("insert-second-source", [66, 2, 66], 4, 0),
        ):
            with self.subTest(action=action):
                point = self.points[action]
                layout = self.elements(action)
                self.assertEqual(point["queue"], {"current": 66, "size": len(waiting), "waiting": waiting})
                self.assertEqual(point["picker"]["selected_index"], selected)
                self.assertTrue(layout[f"waiting-{focus}"]["selected"])
                self.assertTrue(layout[f"option-{selected}"]["selected"])
        self.assertEqual(self.points["store-queue"]["queue"], self.points["insert-second-source"]["queue"])
        layout = self.elements("store-queue")
        self.assertEqual([layout[f"waiting-{i}"]["label"] for i in (1, 2, 3)],
                         ["1. LASER INFANTRY", "2. SCOUT PATROL", "3. LASER INFANTRY"])
        self.assertEqual(layout["waiting-1"]["bounds"], [149, 602, 223, 611])
        self.assertEqual(self.elements("insert-second-source")["waiting-4-focus"]["bounds"], [148, 640, 233, 654])

    def test_default_decline_keeps_full_original_state_and_reopen_defaults_to_decline(self):
        source = self.points["select-source-design"]
        decline = self.points["decline-upgrade"]
        for key in ("world", "energy", "rival_queues", "queue", "draft", "prototypes", "map_selection"):
            self.assertEqual(source[key], decline[key])
        for name, option in (("quote-default", 0), ("reopen-quote", 0), ("highlight-confirm", 1)):
            with self.subTest(action=name):
                quote = self.points[name]["upgrade_quote"]
                self.assertEqual(quote["caption"], "OPERATIONS DIRECTOR")
                self.assertEqual((quote["cost_energy"], quote["available_energy"], quote["selected"]),
                                 (40, 114, option))
                layout = self.elements(name)
                self.assertTrue(layout[f"choice-{option}"]["selected"])
                self.assertFalse(layout[f"choice-{1 - option}"]["selected"])
                self.assertEqual(layout["choice-highlight"]["parent"], f"choice-{option}")
                self.assertEqual(layout["ok-label"]["label"], "OK")
        accepted = self.elements("highlight-confirm")
        self.assertEqual(accepted["dialog"]["bounds"], [164, 253, 859, 514])
        self.assertEqual(accepted["choice-highlight"]["bounds"], [183, 449, 838, 469])

    def test_confirm_replaces_every_source_order_in_place_and_charges_once(self):
        before = self.points["highlight-confirm"]
        after = self.points["confirm-upgrade"]
        self.assertEqual(before["queue"], {"current": 66, "size": 3, "waiting": [66, 2, 66]})
        self.assertEqual(after["queue"], {"current": 65, "size": 3, "waiting": [65, 2, 65]})
        self.assertEqual(after["energy"], dict(before["energy"], **{"1": 74}))
        self.assertEqual(after["rival_queues"], before["rival_queues"])
        changed_base = dict(before["human_base"], project_id=65)
        self.assertEqual(after["human_base"], changed_base)
        units = [dict(row, prototype_id=65, prototype_name="Laser Squad") if row["runtime_id"] == 7 else row
                 for row in before["world"]["units"]]
        self.assertEqual(after["world"], dict(before["world"], units=units, bases=[changed_base, *before["world"]["bases"][1:]]))
        self.assertEqual(after["prototypes"], [row for row in before["prototypes"] if row["slot"] != 66])
        target, = [row for row in after["prototypes"] if row["slot"] == 65]
        self.assertEqual(target["name"], "Laser Squad")
        self.assertTrue(target["prototyped"])
        self.assertEqual(after["draft"]["slot"], 65)

    def test_workshop_usage_readout_and_native_queue_are_both_preserved(self):
        for action, count in (("select-source-design", 3), ("decline-upgrade", 3), ("confirm-upgrade", 0)):
            with self.subTest(action=action):
                layout = self.elements(action)
                self.assertEqual(layout["active-count"]["label"], "1 ACTIVE")
                self.assertEqual(layout["production-count"]["label"], f"{count} IN PRODUCTION")
                self.assertEqual(layout["active-count"]["bounds"], [161, 613, 200, 622])
        city = self.elements("reopen-city")
        self.assertEqual(city["active-project"]["label"], "LASER SQUAD")
        self.assertEqual([city[f"waiting-{i}"]["label"] for i in (1, 2, 3)],
                         ["1. LASER SQUAD", "2. SCOUT PATROL", "3. LASER SQUAD"])

    def test_queue_locations_measure_every_cell_native_footer_and_removed_offer(self):
        for action, offers in (("open-queue", SOURCE_OFFERS), ("inspect-converted-queue", TARGET_OFFERS),
                               ("inspect-next-turn-queue", TARGET_OFFERS)):
            with self.subTest(action=action):
                layout = self.elements(action)
                cells = [layout[f"option-{i}"] for i in range(20)]
                self.assertEqual([cell["native_id"] for cell in cells if cell["occupied"]], offers)
                for cell in cells[:len(offers)]:
                    self.assertEqual(layout[cell["id"] + "-name"]["label"], cell["label"])
                    self.assertEqual(layout[cell["id"] + "-details"]["measurement"], "native-text-and-glyphs")
                for name, left in zip(FOOTER, (203, 306, 409, 512, 615, 718), strict=True):
                    self.assertEqual(layout[f"queue-{name}"]["bounds"], [left, 505, left + 100, 525])
                    self.assertEqual(layout[f"queue-{name}"]["measurement"], "native-rect-and-paint")
                    self.assertEqual(layout[f"queue-{name}-label"]["label"], name.upper())

    def test_research_acknowledgment_and_ordinary_turn_preserve_queue_and_unit(self):
        before = self.points["hold-unit"]
        prompt = self.points["advance-one-turn"]
        after = self.points["finish-map"]
        self.assertEqual((before["world"]["turn"], prompt["world"]["turn"], after["world"]["turn"]), (4, 5, 5))
        self.assertEqual((before["human_base"]["raw_minerals"], after["human_base"]["raw_minerals"]), (0, 1))
        self.assertEqual((before["energy"]["1"], after["energy"]["1"]), (74, 75))
        self.assertEqual(after["queue"], before["queue"])
        self.assertEqual(after["queue"], self.points["inspect-next-turn-queue"]["queue"])
        for point in (before, prompt, after):
            unit, = [row for row in point["world"]["units"] if row["runtime_id"] == 7]
            self.assertEqual((unit["owner"], unit["home_base_id"], unit["x"], unit["y"], unit["prototype_id"],
                              unit["order_code"]), (1, 0, 19, 67, 65, 2))
        research = self.elements("advance-one-turn")
        self.assertEqual([research[f"priority-{i}-checkbox"]["checked"] for i in range(4)],
                         [True, False, False, False])
        self.assertEqual(research["research-ok-label"]["label"], "OK")
        self.assertEqual(research["research-ok"]["bounds"], [182, 436, 839, 456])
        self.assertEqual(research["priority-0-checkmark"]["bounds"], [186, 341, 202, 357])
        self.assertEqual(self.elements("open-next-turn-city")["active-project"]["label"], "LASER SQUAD")

    def test_all_locations_are_unique_and_viewport_bounded(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                locations = point["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                elements = locations["elements"]
                ids = {row["id"] for row in elements}
                self.assertEqual(len(ids), len(elements))
                for row in elements:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(row["parent"], ids | {None})


if __name__ == "__main__":
    unittest.main()
