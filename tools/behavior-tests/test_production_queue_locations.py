from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
WAITING = [[], [], [], [], [2], [2], [2, 0], [2, 0], [2, 0], [0], [0], [0]]
ROW_FOCUS = [1, 1, 2, 2, 3, None, 1, 1, None]
PICKER_FOCUS = [0, 0, 1, 0, 0, 1, 1, 1, 0, 0, 0, 0]
FOOTER = ("help", "ok", "replace", "insert", "delete", "cancel")
LABELS = {None: "EMPTY SLOT", 2: "SCOUT PATROL", 0: "COLONY POD"}


class ProductionQueueLocationsTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(UI / "cases/production-queue-locations.json")
        self.record = read_json(UI / "observations/smacx-gog-2.0-production-queue-locations.json")
        self.case, = suite["cases"]
        self.output = validate_observations(self.record, suite)[self.case["id"]]
        self.trace = self.output["trace"]
        self.visible_city = [point for point in self.trace if point["view"] != "map"]
        self.visible_picker = [point for point in self.trace if point["view"] == "queue"]

    def test_repeat_binding_and_all_player_guards(self):
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["base_name"], "Gaia's Landing")
        earlier = read_json(UI / "observations/smacx-gog-2.0-choose-production-locations.json")
        frozen = earlier["observations"][0]["output"]
        self.assertEqual(self.output["world"], frozen["world"])
        self.assertEqual(self.output["prototypes"], frozen["prototypes"])
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        by_owner = {base["owner"]: base for base in world["bases"]}
        self.assertEqual(sorted(by_owner), list(range(1, 8)))
        self.assertEqual((by_owner[1]["project_id"], by_owner[1]["raw_minerals"]), (1, 9))
        rivals = self.output["rival_queues"]
        self.assertEqual([queue["owner"] for queue in rivals], list(range(2, 8)))
        for queue in rivals:
            base = by_owner[queue["owner"]]
            self.assertEqual((queue["base_id"], queue["current_project"]), (base["runtime_id"], base["project_id"]))
            self.assertEqual((queue["size"], queue["waiting"], queue["unused_words"]), (0, [], [0] * 9))

    def test_insert_delete_and_ok_preserve_active_project(self):
        self.assertEqual([point["id"] for point in self.trace], [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual([point["view"] for point in self.trace], [step["view"] for step in self.case["input"]["steps"]])
        self.assertEqual([point["queue"]["waiting"] for point in self.trace], WAITING)
        for point in self.trace:
            queue = point["queue"]
            self.assertEqual(queue["size"], len(queue["waiting"]))
            self.assertEqual(queue["current_project"], 1)
            self.assertEqual(queue["unused_words"], [0] * (9 - queue["size"]))
        self.assertIsNone(self.trace[0]["queue_paint"])
        self.assertIsNone(self.trace[-1]["queue_paint"])

    def test_painted_rows_follow_native_waiting_list_and_focus(self):
        self.assertEqual([point["queue_paint"]["focused_slot"] for point in self.visible_city],
                         [None, *ROW_FOCUS])
        for point in self.visible_city:
            paint = point["queue_paint"]
            self.assertEqual(paint["queue"]["bounds"], [143, 574, 238, 594])
            self.assertEqual(paint["queue-label"]["bounds"], [167, 579, 214, 592])
            left, top, right, bottom = paint["queue-pane"]["bounds"]
            self.assertEqual((left, right, bottom), (139, 241, 713))
            self.assertIn(top, (571, 574))
            rows = paint["rows"]
            self.assertEqual([row["slot"] for row in rows], list(range(1, 9)))
            waiting = point["queue"]["waiting"]
            self.assertEqual([row["native_id"] for row in rows], waiting + [None] * (8 - len(waiting)))
            for row in rows:
                slot = row["slot"]
                item = row["native_id"]
                top = 598 + 14 * (slot - 1)
                self.assertEqual(row["label"]["text"], f"{slot}. {LABELS[item]}")
                right, height = {None: (219, 11), 2: (226, 9), 0: (223, 11)}[item]
                self.assertEqual(row["label"]["bounds"], [149, top + 3, right, top + 3 + height])
                expected = [148, top, 233, top + 14] if slot == paint["focused_slot"] else None
                self.assertEqual(row["highlight_bounds"], expected)

    def test_native_card_focus_and_six_painted_footer_controls(self):
        self.assertEqual([point["picker_native"]["selected_index"] for point in self.trace], PICKER_FOCUS)
        for point in self.trace:
            shown = point["view"] == "queue"
            self.assertEqual(point["picker_native"]["visible"], shown)
            self.assertEqual(point["picker_native"]["modal_state"], int(shown))
            self.assertEqual(point["picker_paint"] is not None, shown)
        for point in self.visible_picker:
            native, paint = point["picker_native"], point["picker_paint"]
            self.assertEqual([(option["native_id"], option["label"], option["details"][0])
                              for option in native["options"]],
                             [(2, "Scout Patrol", "8 turns"), (0, "Colony Pod", "24 turns"),
                              (1, "Formers", "16 turns"), (69, "Stockpile Energy", "1 Energy per turn"),
                              (72, "The Weather Paradigm", "160 turns")])
            self.assertEqual(native["local_bounds"], [0, 0, 758, 490])
            self.assertEqual(paint["footer_bounds"], [200, 502, 821, 528])
            self.assertEqual(tuple(button["id"] for button in paint["buttons"]), FOOTER)
            self.assertEqual(sorted(native["button_registry_indices"].values()), list(range(6)))
            for index, button in enumerate(paint["buttons"]):
                name = button["id"]
                left = 203 + index * 103
                self.assertEqual(button["bounds"], [left, 505, left + 100, 525])
                self.assertEqual(button["label"]["text"], name.upper())
                x, y, right, bottom = native["button_local_bounds"][name]
                self.assertEqual(button["bounds"], [x + 149, y + 65, right + 149, bottom + 65])
            card_left = 177 + 135 * native["selected_index"]
            self.assertEqual(paint["card_focus_outline"], [card_left, 70, card_left + 130, 173])

        open_queue = self.visible_picker[0]["picker_native"]["button_registry_indices"]
        after_insert = next(point for point in self.visible_picker if point["id"] == "insert-scout")
        self.assertEqual(open_queue["insert"], 3)
        self.assertEqual(after_insert["picker_native"]["button_registry_indices"]["insert"], 0)
        before_delete, after_delete = self.visible_picker[-2:]
        self.assertEqual(before_delete["picker_native"]["button_registry_indices"]["delete"], 4)
        self.assertEqual(after_delete["picker_native"]["button_registry_indices"]["delete"], 0)

    def test_pointer_transitions_use_measured_targets(self):
        targets = {"open-queue": "queue", "insert-scout": "insert", "insert-pod": "insert",
                   "accept-insertions": "ok", "delete-first-row": "delete", "accept-deletion": "ok"}
        for previous, step in zip(self.trace[:-1], self.case["input"]["steps"][1:], strict=True):
            target = targets.get(step["id"])
            if target is None:
                continue
            if target == "queue":
                bounds = previous["queue_paint"][target]["bounds"]
            else:
                button, = [button for button in previous["picker_paint"]["buttons"] if button["id"] == target]
                bounds = button["bounds"]
            x, y = step["input"]
            left, top, right, bottom = bounds
            self.assertTrue(left <= x < right and top <= y < bottom)
        reopened = next(point for point in self.trace if point["id"] == "reopen-first-row")
        row, *_ = reopened["queue_paint"]["rows"]
        click = next(step["input"] for step in self.case["input"]["steps"] if step["id"] == reopened["id"])
        left, top, right, bottom = row["highlight_bounds"]
        self.assertTrue(left <= click[0] < right and top <= click[1] < bottom)
