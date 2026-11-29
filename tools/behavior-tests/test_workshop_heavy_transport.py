"""Verify the original Workshop gates and Heavy Transport cargo observations."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-heavy-transport"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
STOCK_RULES = "bb01e3ac23793da0a46713f4851d65e63b599c24aef8300ffe45e7e57b332c42"
ENABLED_RULES = "44247b15595c70c0d12b664aad4f9cc38d4f9d5420606f704e68f43993d8d5ca"
ABILITY = "HEAVY TRANSPORT: +50% TRANSPORT CAPACITY"


class WorkshopHeavyTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.disabled, cls.stock, cls.heavy = (indexed[row["id"]] for row in suite["cases"])
        cls.inputs = [row["input"] for row in suite["cases"]]

    @staticmethod
    def locations(checkpoint):
        return {item["id"]: item for item in checkpoint["locations"]["elements"]}

    def test_stock_rules_withhold_heavy_transport_through_cancel_and_reopen(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.record["reference"]["rules_original_sha256"], STOCK_RULES)
        self.assertEqual(self.disabled["rules"], {"prerequisite": "Disable", "rules_sha256": STOCK_RULES})
        traces = {row["phase"]: row for row in self.disabled["workshop"]}
        expected = ["NO SPECIAL ABILITY", "DEEP PRESSURE HULL: OPERATES UNDERWATER",
                    "CARRIER DECK: MOBILE AIRBASE", "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD"]
        for phase in ("open-picker", "reopen-picker"):
            offers = [item for item in self.locations(traces[phase]).values() if item["role"] == "option"]
            self.assertEqual([offer["label"] for offer in offers], expected)
            self.assertEqual([offer["label"] for offer in offers if offer["selected"]], [expected[0]])
            self.assertEqual(traces[phase]["draft"]["ability_flags"], 0)
        for checkpoint in self.disabled["workshop"]:
            self.assertEqual(checkpoint["designs"], self.disabled["designs"])
        self.assertEqual(self.disabled["opening"]["world"], self.disabled["after_workshop"]["world"])

    def test_private_gate_changes_availability_and_applies_an_unchanged_foil_recipe(self):
        self.assertEqual(dict(self.inputs[1], ship_prototype=127), self.inputs[2])
        self.assertEqual(self.record["reference"]["rules_enabled_sha256"], ENABLED_RULES)
        for branch in (self.stock, self.heavy):
            self.assertEqual(branch["rules"], {"prerequisite": "Metal", "rules_sha256": ENABLED_RULES})
            self.assertEqual(branch["designs"][:-1], self.disabled["designs"])
            self.assertEqual(branch["opening"]["world"], branch["after_workshop"]["world"])
        self.assertEqual(self.stock["workshop"], self.heavy["workshop"])
        steps = {row["phase"]: row for row in self.heavy["workshop"]}
        focus = self.locations(steps["focus-heavy-transport"])
        self.assertEqual((focus["option-3"]["label"], focus["option-3"]["bounds"], focus["option-3"]["selected"]),
                         (ABILITY, [211, 393, 811, 409], True))
        design = self.heavy["designs"][-1]
        identity = ("slot", "name", "ability_flags", "stored_cost", "prototyped", "obsolete_for_player")
        self.assertEqual(tuple(design[field] for field in identity), (127, "Heavy Transport", 1 << 19, 4, True, False))
        components = ("chassis_id", "weapon_id", "armor_id", "reactor_id")
        expected = (3, 19, 0, 1)
        self.assertEqual(tuple(design[key] for key in components), expected)
        for phase in ("select-stock", "choose-heavy-transport", "apply-heavy-transport"):
            self.assertEqual(tuple(steps[phase]["draft"][key] for key in components), expected)
        self.assertEqual([steps[phase]["render"]["cost_minerals"] for phase in
                          ("select-stock", "choose-heavy-transport", "apply-heavy-transport")], [24, 32, 32])

    def test_original_editor_places_one_homed_ship_and_three_matched_scouts(self):
        for branch, ship in ((self.stock, 3), (self.heavy, 127)):
            ship_row = branch["placements"]["ship"]["unit"]
            self.assertEqual((ship_row["runtime_id"], ship_row["prototype_id"], ship_row["home_base_id"]), (7, ship, 0))
            stages = {item["phase"]: item for item in branch["trace"]}
            empty = stages["empty-ship"]
            self.assertEqual(empty["world"]["units"][7], ship_row)
            self.assertEqual(empty["editor"], {"active": False, "used": True})
            self.assertEqual(empty["world"]["units"][0]["order_code"], 2)
            for slot in (8, 9, 10):
                record = branch["placements"][f"scout_{slot}"]
                actor = record["unit"]
                fields = ("runtime_id", "owner", "x", "y", "home_base_id", "damage", "movement_spent", "prototype_id")
                self.assertEqual(tuple(actor[field] for field in fields), (slot, 1, 19, 67, 0, 0, 0, 2))
                self.assertEqual(empty["world"]["units"][slot], actor)
                self.assertEqual(empty["boarding_words"][str(slot)], -1)
                self.assertEqual([row["label"] for row in record["focused"]["elements"]
                                  if row["role"] == "option" and row.get("selected")], ["SCOUT PATROL"])
            for path in branch["navigation"]:
                self.assertTrue(path["selections"])
                self.assertEqual(path["selections"][-1], [1, path["target"]])

    def test_actual_action_click_and_shortcut_fill_two_slots_then_branch(self):
        for branch, capacity in ((self.stock, 2), (self.heavy, 3)):
            stages = {item["phase"]: item for item in branch["trace"]}
            points = ("empty-ship", "after-board-9", "ship-before-departure", "ship-shallow-water")
            expected = [0, 2, capacity, capacity]
            for phase, count in zip(points, expected, strict=True):
                paint = self.locations(stages[phase])["cargo-capacity"]
                self.assertEqual((paint["label"], paint["bounds"]), (f"CARGO: {count}/{capacity}", [15, 712, 70, 723]))
            first = stages["first-board-option"]
            paint = self.locations(first)
            self.assertEqual(first["selection"], [1, 8])
            self.assertEqual(first["modal"], 1)
            self.assertEqual((paint["board-action"]["label"], paint["board-action"]["tone"], paint["board-action"]["bounds"]),
                             ("SENTRY/BOARD TRANSPORT", "light", [140, 361, 418, 381]))
            self.assertEqual(paint["board-action-shortcut"]["label"], "L")
            root = self.locations(stages["first-board-root-menu"])
            self.assertIn("map-menu", root)
            self.assertNotIn("action-menu", root)
            for phase, expected_links in (
                ("after-board-8", [-1, -1, -1]), ("after-board-9", [7, 7, -1]),
                ("after-board-10", [7, 7, 7 if capacity == 3 else -1]),
            ):
                point = stages[phase]
                self.assertEqual([point["boarding_words"][str(slot)] for slot in (8, 9, 10)], expected_links)
                actor = int(phase.rsplit("-", 1)[-1])
                self.assertEqual(point["world"]["units"][actor]["order_code"], 1)

    def test_the_full_stock_foil_leaves_third_scout_at_the_dock_on_real_departure(self):
        for branch, carried in ((self.stock, (8, 9)), (self.heavy, (8, 9, 10))):
            stages = {item["phase"]: item for item in branch["trace"]}
            start = stages["ship-before-departure"]
            sailed = stages["ship-shallow-water"]
            self.assertEqual(sailed["boarding_words"], start["boarding_words"])
            world = deepcopy(start["world"])
            world["units"][7].update(x=20, y=66, movement_spent=3)
            for passenger in carried:
                world["units"][passenger].update(x=20, y=66)
            self.assertEqual(sailed["world"], world)
            third = sailed["world"]["units"][10]
            self.assertEqual((third["x"], third["y"], third["order_code"]),
                             (20, 66, 1) if 10 in carried else (19, 67, 1))
            self.assertEqual(sailed["selection"], [1, 7])
            paint = self.locations(sailed)
            self.assertEqual([paint[name]["label"] for name in ("tile-coordinates", "tile-terrain", "unit-moves")],
                             ["(20,66)", "DEPTH: 468M", "MOVES: 2"])
            self.assertEqual({(row["x"], row["y"]) for row in sailed["tiles"]}, {(19, 67), (20, 66)})
            water, = [row for row in sailed["tiles"] if (row["x"], row["y"]) == (20, 66)]
            self.assertTrue(water["items"] & 2)

    def test_whole_world_and_all_measured_location_groups_are_checked(self):
        stock = self.stock["trace"]
        heavy = self.heavy["trace"]
        self.assertEqual([item["phase"] for item in stock], [item["phase"] for item in heavy])
        for control, experimental in zip(stock, heavy, strict=True):
            expected = deepcopy(control["world"])
            expected["units"][7].update(prototype_id=127, prototype_name="Heavy Transport")
            if control["phase"] == "ship-shallow-water":
                expected["units"][10].update(x=20, y=66)
            self.assertEqual(experimental["world"], expected)
            self.assertEqual([row["id"] for row in expected["players"]], list(range(1, 8)))
            for key in ("energy", "native_minerals", "editor", "selection", "modal", "tiles"):
                self.assertEqual(control[key], experimental[key], (control["phase"], key))
        for branch in (self.disabled, self.stock, self.heavy):
            layouts = [row["locations"] for row in branch["workshop"] + branch.get("trace", [])]
            layouts.extend(branch.get("editor_warnings", []))
            for placement in branch.get("placements", {}).values():
                layouts.extend([placement["menu"], placement["focused"], *placement["pages"]])
            for layout in layouts:
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {element["id"] for element in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for element in layout["elements"]:
                    left, top, right, bottom = element["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, element)
                    if element["parent"] is not None:
                        self.assertIn(element["parent"], ids)


if __name__ == "__main__":
    unittest.main()
