"""Check the original Workshop exits and their city production effects without assets."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-done-cancel"
LASER = {
    "slot": 64, "name": "Laser Squad", "chassis_id": 0, "weapon_id": 1, "armor_id": 0,
    "reactor_id": 1, "ability_flags": 0, "stored_cost": 2, "obsolete_for_player": False, "prototyped": False,
}
EMPTY = {"changed": [], "removed_slots": []}


class WorkshopDoneCancelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases" / f"{PACK}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{PACK}.json")
        cls.case, = suite["cases"]
        cls.output, = validate_observations(cls.record, suite).values()
        cls.points = {row["action"]: row for row in cls.output["trace"]}

    def nodes(self, action):
        return {element["id"]: element for element in self.points[action]["locations"]["elements"]}

    def test_two_original_repeats_use_the_same_starting_tech_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        metadata = self.record["reference"]
        self.assertEqual(metadata["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        source = read_json(UI / "observations/smacx-gog-2.0-design-workshop-creation.json")
        for key in ("executable_sha256", "assets_sha256", "map_sha256", "gaian_source"):
            self.assertEqual(metadata[key], source["reference"][key])
        prior, = source["observations"]
        self.assertEqual(self.output["world"], prior["output"]["world"])
        self.assertEqual(self.output["initial_prototypes"], prior["output"]["initial_prototypes"])
        self.assertEqual(self.output["world"]["turn"], 1)
        self.assertEqual([row["id"] for row in self.output["world"]["players"]], list(range(1, 8)))
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])

    def test_same_untouched_slot_selects_laser_before_both_exits(self):
        cancel, done = [self.points[f"draft-before-{name}"] for name in ("cancel", "done")]
        self.assertEqual(cancel["draft"], done["draft"])
        self.assertEqual(cancel["draft"], {
            "slot": 64, "chassis_id": 0, "weapon_id": 1, "armor_id": 0, "reactor_id": 1,
            "ability_flags": 0, "custom_name": "",
        })
        self.assertEqual(cancel["workshop_quote"], done["workshop_quote"])
        self.assertEqual(done["workshop_quote"], {
            "status": "DESIGNING NEW UNIT (SLOT #1)", "preview_name": "LASER SQUAD", "cost_minerals": 16,
        })
        self.assertEqual(cancel["prototype_changes"], EMPTY)
        self.assertEqual(done["prototype_changes"], EMPTY)
        self.assertEqual(cancel["locations"], done["locations"])
        nodes = self.nodes("draft-before-done")
        for name, box in (("apply", [243, 489, 348, 509]), ("done", [243, 515, 348, 535]),
                          ("cancel", [675, 515, 780, 535])):
            self.assertEqual(nodes[name]["bounds"], box)
        for action in ("weapon-for-cancel", "weapon-for-done"):
            self.assertEqual(self.nodes(action)["weapon-0-1"]["label"], "LASER")
            self.assertEqual(self.nodes(action)["weapon-0-1-value"]["label"], "2")

    def test_cancel_preserves_table_and_done_allocates_one_unbuilt_design(self):
        self.assertEqual(self.points["cancel-draft"]["prototype_changes"], EMPTY)
        self.assertEqual(self.points["done-with-draft"]["prototype_changes"], {"changed": [LASER], "removed_slots": []})
        self.assertEqual(self.points["reopen-after-done"]["draft"]["slot"], 65)
        selected = self.points["inspect-committed-design"]
        self.assertEqual(selected["draft"]["slot"], 64)
        self.assertEqual(selected["workshop_quote"]["status"], "EXAMINING PREVIOUS DESIGN")
        self.assertEqual(selected["workshop_quote"]["preview_name"], "LASER SQUAD")
        self.assertEqual(self.points["finish"]["prototype_changes"], selected["prototype_changes"])
        for phase in ("cancel-draft", "done-with-draft", "finish"):
            self.assertIsNone(self.points[phase]["draft"])
            self.assertEqual(self.points[phase]["screen"], "map")

    def test_only_done_exposes_production_without_changing_project_or_waiting_queue(self):
        before, after, focused = [self.points[name] for name in
                                  ("production-after-cancel", "production-after-done", "focus-new-offer")]
        self.assertEqual(before["picker"]["options"], after["picker"]["options"][1:])
        self.assertEqual(after["picker"]["options"][0],
                         {"native_id": 64, "label": "Laser Squad", "details": ["3 turns", "2-1-1"]})
        self.assertEqual(self.nodes("production-after-done")["option-0"]["label"], "LASER SQUAD")
        for phase, point in (("production-after-cancel", before), ("production-after-done", after)):
            index = point["picker"]["selected_index"]
            self.assertEqual(point["picker"]["options"][index]["label"], "Colony Pod")
            self.assertTrue(self.nodes(phase)[f"option-{index}"]["selected"])
        self.assertEqual(focused["picker"]["selected_index"], 0)
        self.assertTrue(self.nodes("focus-new-offer")["option-0"]["selected"])
        self.assertEqual(self.nodes("focus-new-offer")["option-0"]["bounds"], [176, 69, 308, 174])
        self.assertEqual(self.nodes("focus-new-offer")["focus-outline"]["bounds"], [177, 70, 307, 173])
        self.assertEqual(self.output["queue"], {"current": 0, "waiting": []})
        for point in self.points.values():
            self.assertEqual(point["queue"], self.output["queue"])
        for phase in ("city-after-cancel", "city-after-done", "cancel-second-production"):
            self.assertEqual(self.nodes(phase)["current-project"]["label"], "COLONY POD")
        self.assertFalse(any(unit["prototype_id"] == 64 for unit in self.output["world"]["units"]))
        city, = [base for base in self.output["world"]["bases"] if base["owner"] == 1]
        self.assertEqual((city["project_id"], city["raw_minerals"]), (0, 13))

    def test_locations_are_inside_viewport_and_match_original_pointer_inputs(self):
        for action, point in self.points.items():
            with self.subTest(action=action):
                location = point["locations"]
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                elements = self.nodes(action)
                self.assertEqual(len(elements), len(location["elements"]))
                for row in elements.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"]:
                        self.assertIn(row["parent"], elements)
        for prior, next_, element in (
            ("draft-before-cancel", "cancel-draft", "cancel"),
            ("draft-before-done", "done-with-draft", "done"),
            ("weapon-for-done", "draft-before-done", "weapon-0-1"),
            ("production-after-done", "focus-new-offer", "option-0"),
            ("focus-new-offer", "cancel-second-production", "cancel"),
        ):
            x, y = self.points[next_]["control"]
            left, top, right, bottom = self.nodes(prior)[element]["bounds"]
            self.assertTrue(left <= x < right and top <= y < bottom, next_)


if __name__ == "__main__":
    unittest.main()
