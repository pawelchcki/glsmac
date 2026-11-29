"""Check original Polymorphic Encryption and a real field Scout subversion."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-polymorphic-encryption"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopPolymorphicEncryptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.secure = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(case):
        return {point["phase"]: point for point in case["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_same_original_workshop_authoring_and_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], target_prototype=64), self.inputs[1])
        fixture = self.inputs[0]["fixture"]
        self.assertEqual((fixture["gaian_added_technology"], fixture["starting_probe_template"],
                          fixture["gaian_probe_treasury"]), ("Algor", 6, 500))
        for key in ("opening", "workshop", "committed"):
            self.assertEqual(self.stock[key], self.secure[key])
        stages = {row["phase"]: row for row in self.secure["workshop"]}
        for phase, selected in (("open-ability-picker", False), ("focus-encryption", True)):
            choice = self.elements(stages[phase])["option-1"]
            self.assertEqual(choice["label"], "POLYMORPHIC ENCRYPTION: X2 COST TO SUBVERT")
            self.assertEqual(choice["bounds"], [211, 384, 811, 400])
            self.assertIs(choice["selected"], selected)
        self.assertEqual([stage["draft"]["ability_flags"] for stage in stages.values()], [0, 0, 0, 4096, 4096])
        self.assertEqual(stages["open-workshop"]["render"]["cost_minerals"], 8)
        self.assertEqual(stages["apply"]["render"]["cost_minerals"], 8)
        self.assertEqual(self.secure["committed"], {
            "ability_flags": 4096, "armor_id": 0, "chassis_id": 0, "name": "Secure Scout Infantry",
            "obsolete_for_player": False, "prototyped": True, "reactor_id": 1, "slot": 64, "stored_cost": 1,
            "weapon_id": 0,
        })

    def test_same_original_approach_and_first_contact(self):
        for case, prototype in ((self.stock, 2), (self.secure, 64)):
            states = self.phases(case)
            world = deepcopy(states["selected-probe"]["world"])
            vehicle = world["units"][1]
            target = world["units"][2]
            self.assertEqual((vehicle["owner"], vehicle["prototype_id"], vehicle["x"], vehicle["y"],
                              vehicle["movement_spent"]), (1, 6, 19, 67, 0))
            self.assertEqual((target["owner"], target["prototype_id"], target["x"], target["y"]), (2, prototype, 22, 68))
            vehicle.update(x=21, y=67, movement_spent=3)
            for stage, selected in (("first-contact", 0), ("close-contact-focused", 1)):
                point = states[stage]
                self.assertEqual(point["world"], world)
                self.assertEqual(point["modal"], 1)
                menu = self.elements(point)
                self.assertIn("CHAIRMAN YANG OF THE HIVE", menu["contact-message"]["label"])
                self.assertTrue(menu[f"contact-choice-{selected}"]["selected"])
            ready = states["ready-to-probe"]
            self.assertEqual(ready["world"], world)
            self.assertEqual(ready["modal"], 0)
            actor = self.elements(ready)
            self.assertEqual(actor["unit-movement"]["label"], "MOVES: 1")
            self.assertEqual(actor["tile-coordinates"]["label"], "(21,67)")

    def test_field_offer_and_abort_capture_the_actual_quotes(self):
        for case, cost in ((self.stock, 7), (self.secure, 14)):
            states = self.phases(case)
            ready = states["ready-to-probe"]
            aborted = states["abort-preserves-actors"]
            self.assertEqual(aborted["world"], ready["world"])
            self.assertEqual(aborted["energy"], ready["energy"])
            self.assertEqual(aborted["modal"], 0)
            self.assertEqual(aborted["energy"]["1"], 500)
            options = ["ABORT MISSION.", f"EXPEND {cost} CREDITS. (100%, 50%)",
                       f"SPEND {cost} AND ATTEMPT UNTRACEABLE CAPTURE. (50%, 0%)"]
            for phase, focus in (("field-offer", 0), ("reopened-offer", 0), ("expend-focused", 1)):
                point = states[phase]
                self.assertEqual(point["world"], ready["world"])
                self.assertEqual(point["energy"], ready["energy"])
                self.assertEqual(point["modal"], 1)
                self.assertEqual((point["cost"], point["focus"]), (cost, focus))
                self.assertEqual([row["label"] for row in point["choices"]], options)
                self.assertEqual([row["chances"] for row in point["choices"]], [[], [100, 50], [50, 0]])
                panel = self.elements(point)
                self.assertEqual(panel["subvert-title"]["label"], "OPERATIONS DIRECTOR")
                self.assertEqual(panel["subvert-dialog"]["bounds"], [155, 255, 868, 549])
                self.assertEqual(panel["subvert-ok"]["bounds"], [182, 414, 839, 434])
                for row, label in enumerate(options):
                    item = panel[f"subvert-option-{row}"]
                    self.assertEqual(item["label"], label)
                    self.assertEqual(item["bounds"], [182, 340 + 22 * row, 839, 360 + 22 * row])
                    self.assertIs(item["selected"], row == focus)
                self.assertEqual(panel["subvert-ok"]["label"], "OK")

    def test_payment_transfers_same_scout_and_probes_join_it(self):
        for case, cost, prototype in ((self.stock, 7, 2), (self.secure, 14, 64)):
            states = self.phases(case)
            ready, resolved = states["ready-to-probe"], states["captured-scout"]
            expected = deepcopy(ready["world"])
            expected["units"][1].update(x=22, y=68, movement_spent=6)
            expected["units"][2].update(owner=1, home_base_id=0)
            self.assertEqual(resolved["world"], expected)
            self.assertEqual(resolved["world"]["units"][2]["prototype_id"], prototype)
            self.assertEqual(resolved["selection"], [1, 2])
            self.assertEqual(resolved["modal"], 0)
            self.assertEqual(resolved["energy"], dict(ready["energy"], **{"1": 500 - cost}))
            self.assertEqual([actor["linked_slots"] for actor in ready["observed_actors"]], [[-1, -1], [-1, -1]])
            self.assertEqual([actor["linked_slots"] for actor in resolved["observed_actors"]], [[-1, 2], [1, -1]])
            fields = self.elements(resolved)
            self.assertEqual(fields["treasury"]["label"], f"ENERGY: {500 - cost}")
            self.assertEqual(fields["tile-coordinates"]["label"], "(22,68)")
            self.assertEqual(fields["unit-home"]["label"], "GAIA'S LANDING")
            self.assertEqual([fields[f"stack-stat-{i}"]["label"] for i in range(2)], ["1-1-1", "0-1-2"])

    def test_all_players_and_measured_viewports(self):
        stock, secure = self.phases(self.stock), self.phases(self.secure)
        for phase in stock:
            paired = deepcopy(stock[phase]["world"])
            paired["units"][2].update(prototype_id=64, prototype_name="Secure Scout Infantry")
            self.assertEqual(secure[phase]["world"], paired)
            self.assertEqual([row["id"] for row in secure[phase]["world"]["players"]], list(range(1, 8)))
            for key in ("observed_actors", "tiles", "relations", "native_minerals"):
                self.assertEqual(secure[phase][key], stock[phase][key], (phase, key))
            if phase != "captured-scout":
                self.assertEqual(secure[phase]["energy"], stock[phase]["energy"], phase)
        for case in (self.stock, self.secure):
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


if __name__ == "__main__":
    unittest.main()
