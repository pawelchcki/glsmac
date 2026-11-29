"""Check original Cloaking Device authoring and the matched zone-of-control move."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-cloaking-device"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopCloakingDeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        cases = validate_observations(cls.record, suite)
        cls.stock, cls.cloaked = (cases[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_pinned_fixture_and_cleared_reselected_original_draft(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], scout_prototype=64), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Surface"])
        for key in ("opening", "workshop", "committed"):
            self.assertEqual(self.stock[key], self.cloaked[key])
        stages = {item["phase"]: item for item in self.cloaked["workshop"]}
        self.assertEqual([stage["draft"]["ability_flags"] for stage in stages.values()], [4, 4, 0, 0, 0, 4, 4])
        for phase in ("open-workshop", "clear-ability", "choose-cloaking-device", "apply"):
            self.assertEqual(stages[phase]["render"]["cost_minerals"], 8)
        for phase, selected in (("open-ability-picker", False), ("reopen-ability-picker", False),
                                ("focus-cloaking-device", True)):
            choice = self.elements(stages[phase])["option-1"]
            self.assertEqual(choice["label"], "CLOAKING DEVICE: INVISIBLE; IGNORES ZOCS")
            self.assertEqual(choice["bounds"], [211, 384, 811, 400])
            self.assertIs(choice["selected"], selected)
        self.assertEqual(self.cloaked["committed"], {
            "ability_flags": 4, "armor_id": 0, "chassis_id": 0, "name": "Cloaked Scout Infantry",
            "obsolete_for_player": False, "prototyped": True, "reactor_id": 1, "slot": 64,
            "stored_cost": 1, "weapon_id": 0,
        })

    def test_stock_move_is_blocked_and_original_help_closes(self):
        phases = self.phases(self.stock)
        staged, blocked, settled = [phases[name] for name in ("staged-position", "blocked-zoc-help", "settled-map")]
        self.assertEqual(blocked["world"], staged["world"])
        self.assertEqual(settled["world"], staged["world"])
        actor = settled["world"]["units"][0]
        self.assertEqual((actor["prototype_id"], actor["x"], actor["y"], actor["movement_spent"]), (2, 21, 67, 0))
        panel = self.elements(blocked)
        self.assertEqual(panel["zone-line-6"]["label"],
                         '* UNITS WITH THE "CLOAKING DEVICE" ABILITY MAY IGNORE ZONES OF CONTROL.')
        self.assertEqual(panel["zone-help"]["bounds"], [380, 530, 1018, 760])
        self.assertEqual(panel["zone-leader"]["bounds"], [671, 335, 700, 530])
        self.assertEqual(panel["zone-close"]["bounds"], [398, 725, 998, 745])
        self.assertEqual(panel["zone-close"]["label"], "CLOSE")
        fields = self.elements(settled)
        self.assertEqual(fields["unit-movement"]["label"], "MOVES: 1")
        self.assertEqual(fields["tile-coordinates"]["label"], "(21,67)")
        self.assertEqual(fields["unit-order"]["label"], "NO ORDERS")
        self.assertNotIn("zone-help", fields)
        self.assertEqual([blocked["modal"], settled["modal"]], [0, 0])

    def test_cloaked_scout_crosses_and_first_contact_closes(self):
        phases = self.phases(self.cloaked)
        before = phases["staged-position"]["world"]
        moved = deepcopy(before)
        moved["units"][0].update(x=23, y=67, movement_spent=3)
        for phase, selected in (("crossed-contact", 0), ("close-contact-focused", 1)):
            point = phases[phase]
            self.assertEqual(point["world"], moved)
            self.assertEqual(point["modal"], 1)
            fields = self.elements(point)
            self.assertEqual(fields["contact-caption"]["label"], "COMMUNICATIONS OFFICER")
            self.assertIn("CHAIRMAN YANG OF THE HIVE", fields["contact-message"]["label"])
            self.assertTrue(fields[f"contact-choice-{selected}"]["selected"])
        settled = phases["settled-map"]
        self.assertEqual(settled["world"], moved)
        self.assertEqual(settled["modal"], 0)
        self.assertEqual(settled["selection"], [0, -1])
        fields = self.elements(settled)
        self.assertEqual(fields["unit-movement"]["label"], "ALREADY MOVED")
        self.assertEqual(fields["unit-stats"]["label"], "(1-1-1, CLOAKED)")
        self.assertEqual(fields["tile-coordinates"]["label"], "(23,67)")

    def test_all_player_world_vehicle_masks_and_sampled_tiles(self):
        stock, cloak = self.phases(self.stock), self.phases(self.cloaked)
        setup = deepcopy(stock["staged-position"]["world"])
        setup["units"][0].update(prototype_id=64, prototype_name="Cloaked Scout Infantry")
        self.assertEqual(setup, cloak["staged-position"]["world"])
        for trace in (stock, cloak):
            opening = trace["staged-position"]
            for point in trace.values():
                self.assertEqual([player["id"] for player in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(point["world"]["bases"], opening["world"]["bases"])
                self.assertEqual(point["world"]["units"][1:], opening["world"]["units"][1:])
                self.assertEqual(point["energy"], opening["energy"])
                enemy = point["world"]["units"][1]
                self.assertEqual((enemy["owner"], enemy["x"], enemy["y"]), (2, 22, 68))
            self.assertEqual(opening["visibility_at_vehicles"][:2], [{"slot": 0, "mask": 0}, {"slot": 1, "mask": 0}])
            end = trace["settled-map"]
            self.assertEqual(end["visibility_at_vehicles"][:2], [{"slot": 0, "mask": 0}, {"slot": 1, "mask": 2}])
            by_xy = {(tile["x"], tile["y"]): tile for tile in end["tiles"]}
            self.assertEqual(set(by_xy), {(19, 67), (1, 3), (21, 67), (23, 67), (22, 68)})
            self.assertTrue(by_xy[22, 68]["items"] & 2)
            occupied = (21, 67) if trace is stock else (23, 67)
            unoccupied = (23, 67) if trace is stock else (21, 67)
            self.assertTrue(by_xy[occupied]["items"] & 2)
            self.assertFalse(by_xy[unoccupied]["items"] & 2)
            initial_destination, = [tile for tile in opening["tiles"] if (tile["x"], tile["y"]) == (23, 67)]
            self.assertEqual((initial_destination["visibility_mask"], initial_destination["items"]), (0, 0))
            final_destination = by_xy[23, 67]
            self.assertEqual((final_destination["visibility_mask"], final_destination["items"]),
                             (0, 0) if trace is stock else (2, 1048578))

    def test_measured_viewports_and_matched_map_anchors(self):
        for case in (self.stock, self.cloaked):
            for checkpoint in case["workshop"] + case["trace"]:
                layout = checkpoint["locations"]
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    x1, y1, x2, y2 = item["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)
        end = [self.elements(self.phases(case)["settled-map"]) for case in (self.stock, self.cloaked)]
        for label in ("home-city-label", "rival-badge"):
            self.assertEqual(end[0][label]["bounds"], end[1][label]["bounds"])


if __name__ == "__main__":
    unittest.main()
