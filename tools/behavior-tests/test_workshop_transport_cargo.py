"""Validate original coastal Transport boarding and disembarkation evidence."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_transport_cargo_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-transport-cargo.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-transport-cargo.json"


class WorkshopTransportCargoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def units(self, action):
        return {row["runtime_id"]: row for row in self.points[action]["world"]["units"] if row["owner"] == 1}

    def test_repeated_original_scope_matches_the_existing_coastal_build(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 10)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 155)
        earlier = read_json(UI / "observations/smacx-gog-2.0-design-workshop-naval-launch.json")
        built = earlier["observations"][0]["output"]["trace"][-2]
        self.assertEqual(built["action"], "complete-production")
        for field in ("world", "tile_anchors", "human_base", "garrison", "design"):
            self.assertEqual(self.points["docked"][field], built[field])

    def test_original_board_and_unload_menu_rows_are_measured(self):
        ready = self.elements("open-board-menu")
        board = self.elements("open-board-action")
        unload = self.elements("open-unload-action")
        self.assertFalse(ready["action-header"]["selected"])
        self.assertTrue(board["action-header"]["selected"])
        self.assertEqual(board["action-header"]["bounds"], [5, 421, 133, 439])
        self.assertEqual(board["command-board"]["label"], contract.BOARD_LABEL)
        self.assertEqual(board["command-board"]["bounds"], [140, 361, 418, 381])
        self.assertEqual(board["command-board-shortcut"]["label"], "L")
        self.assertNotIn("command-unload", board)
        self.assertEqual(unload["command-unload"]["label"], contract.UNLOAD_LABEL)
        self.assertEqual(unload["command-unload"]["bounds"], [140, 272, 418, 292])
        self.assertEqual(unload["command-unload-shortcut"]["label"], "SHIFT+U")
        self.assertEqual(unload["command-unload-shortcut"]["bounds"], [357, 276, 404, 288])

    def test_boarding_updates_selection_orders_native_word_and_visible_cargo(self):
        self.assertEqual(self.units("docked")[0]["order_code"], 2)
        self.assertEqual(self.units("pick-scout")[0]["order_code"], 0)
        self.assertEqual(self.elements("pick-scout")["selected-stack-card"]["bounds"], [275, 707, 340, 755])
        self.assertEqual(self.points["pick-scout"]["map_selection"], {"mode": 1, "unit_runtime_id": 0})
        board = self.points["board-scout"]
        self.assertEqual(board["garrison"], [0, 7])
        self.assertEqual(board["map_selection"], {"mode": 1, "unit_runtime_id": 7})
        self.assertEqual((self.points["pick-scout"]["scout_boarding_word"], board["scout_boarding_word"]), (-1, 7))
        self.assertEqual(self.units("board-scout")[0]["order_code"], 1)
        self.assertEqual(self.elements("docked")["cargo"]["label"], "CARGO: 0/2")
        self.assertEqual(self.elements("board-scout")["cargo"]["label"], "CARGO: 1/2")

    def test_loaded_launch_carries_both_units_spending_only_ship_movement(self):
        native = self.units("launch-loaded")
        self.assertEqual([(u["x"], u["y"], u["movement_spent"]) for u in native.values()],
                         [(21, 67, 0), (21, 67, 3)])
        self.assertEqual(self.points["launch-loaded"]["garrison"], [])
        land, shallow = self.points["launch-loaded"]["tile_anchors"]
        self.assertFalse(land["vehicle_present"])
        self.assertTrue(shallow["vehicle_present"])
        self.assertEqual((shallow["contour"], shallow["region"]), (50, 65))
        paint = self.elements("launch-loaded")
        self.assertEqual(paint["tile-terrain"]["label"], "OCEAN SHELF")
        self.assertEqual(paint["tile-height"]["label"], "DEPTH: 488M")
        self.assertEqual(paint["cargo"]["label"], "CARGO: 1/2")
        self.assertEqual(paint["cargo"]["bounds"], [15, 712, 70, 723])

    def test_unload_activates_the_passenger_then_scout_steps_ashore(self):
        wake = self.units("activate-unload")
        self.assertEqual((wake[0]["x"], wake[0]["order_code"], wake[0]["movement_spent"]), (21, 0, 0))
        self.assertEqual(self.points["activate-unload"]["map_selection"], {"mode": 1, "unit_runtime_id": 0})
        self.assertNotIn("cargo", self.elements("activate-unload"))
        self.assertEqual(self.elements("activate-unload")["moves"]["label"], "MOVES: 1")
        final = self.units("disembark")
        self.assertEqual((final[0]["x"], final[0]["movement_spent"], final[0]["home_base_id"]), (19, 3, -1))
        self.assertEqual(final[7], wake[7])
        self.assertEqual(self.points["disembark"]["scout_boarding_word"], 7)
        self.assertEqual(self.points["disembark"]["garrison"], [0])
        self.assertEqual(self.points["disembark"]["map_selection"], {"mode": 1, "unit_runtime_id": 7})
        self.assertEqual(self.elements("disembark")["cargo"]["label"], "CARGO: 0/2")

    def test_reject_wrong_boarding_word_or_rival_change(self):
        for change in ("boarding-word", "rival"):
            with self.subTest(change=change):
                result = deepcopy(self.output)
                last = result["trace"][-1]
                if change == "boarding-word":
                    last["scout_boarding_word"] = -1
                else:
                    last["world"]["players"][1]["research_accumulated"] += 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result)


if __name__ == "__main__":
    unittest.main()
