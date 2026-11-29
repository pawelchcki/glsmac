"""Check the original Marine Detachment picker and matched naval combat."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-marine-detachment"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ABILITY = "MARINE DETACHMENT: CAPTURE ENEMY SHIPS"


class WorkshopMarineDetachmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.stock, cls.marine = (indexed[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {element["id"]: element for element in point["locations"]["elements"]}

    def test_original_combat_foil_accepts_the_ability_and_retains_the_stock_design(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], attacker_prototype=68), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocFlex", "AdapDoc"])
        for field in ("opening", "workshop", "designs", "preferences"):
            self.assertEqual(self.stock[field], self.marine[field])
        self.assertEqual(self.stock["opening"]["morale"], [{"slot": 0, "value": 1}, {"slot": 1, "value": 1}])
        designs = {row["slot"]: row for row in self.marine["designs"]}
        stock, marine = designs[65], designs[68]
        self.assertEqual((stock["name"], marine["name"]), ("Gun Foil", "Marine Gun Foil"))
        self.assertEqual((stock["ability_flags"], marine["ability_flags"]), (0, 1 << 26))
        self.assertEqual((stock["stored_cost"], marine["stored_cost"]), (2, 3))
        for design in (stock, marine):
            self.assertEqual(tuple(design[key] for key in ("chassis_id", "weapon_id", "armor_id", "reactor_id")),
                             (3, 0, 0, 1))
            self.assertTrue(design["prototyped"])
            self.assertFalse(design["obsolete_for_player"])
        steps = {point["phase"]: point for point in self.marine["workshop"]}
        self.assertEqual(steps["cancel-transport"]["draft"], steps["select-transport"]["draft"])
        transport = self.elements(steps["transport-picker"])
        self.assertEqual([item["label"] for item in transport.values() if item["role"] == "option"],
                         ["NO SPECIAL ABILITY"])
        for phase, focus in (("gun-foil-picker", 0), ("focus-marine", 1)):
            items = self.elements(steps[phase])
            self.assertEqual([item["label"] for item in items.values() if item["role"] == "option"],
                             ["NO SPECIAL ABILITY", ABILITY])
            self.assertTrue(items[f"option-{focus}"]["selected"])
            self.assertEqual(items["option-1"]["bounds"], [211, 384, 811, 400])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")
        self.assertEqual([steps[phase]["render"]["cost_minerals"] for phase in
                          ("select-gun-foil", "choose-marine", "apply-marine")], [16, 24, 24])

    def test_original_launch_closes_contact_before_the_attack(self):
        self.assertEqual(self.inputs[0]["fixture"]["defender_damage"], 8)
        for output, prototype, name in ((self.stock, 65, "GUN FOIL"), (self.marine, 68, "MARINE GUN FOIL")):
            phases = self.phases(output)
            prepared = phases["prepared"]["world"]
            attacker, target = prepared["units"][:2]
            self.assertEqual((attacker["owner"], attacker["prototype_id"], attacker["x"], attacker["y"]),
                             (1, prototype, 19, 67))
            self.assertEqual((target["owner"], target["prototype_id"], target["x"], target["y"], target["damage"]),
                             (2, 3, 21, 67, 8))
            launch = deepcopy(prepared)
            launch["units"][0].update(x=20, y=66, movement_spent=3)
            for phase in ("launch-contact", "close-channel-focused", "launch-settled"):
                self.assertEqual(phases[phase]["world"], launch)
            for phase, choice in (("launch-contact", 0), ("close-channel-focused", 1)):
                items = self.elements(phases[phase])
                self.assertIn("CHAIRMAN YANG OF THE HIVE", items["contact-message"]["label"])
                self.assertTrue(items[f"contact-choice-{choice}"]["selected"])
            items = self.elements(phases["launch-settled"])
            self.assertEqual([items[key]["label"] for key in ("unit-name", "tile-coordinates", "unit-movement")],
                             [name, "(20,66)", "MOVES: 3"])

    def test_original_damaged_ship_forecast_matches_in_both_cases(self):
        for output in (self.stock, self.marine):
            phases = self.phases(output)
            expected = deepcopy(phases["launch-settled"]["world"])
            expected["units"][0]["movement_spent"] = 6
            for phase, choice in (("odds-open", 0), ("proceed-focused", 1)):
                event = phases[phase]
                self.assertEqual(event["world"], expected)
                self.assertEqual(event["morale"], [{"slot": 0, "value": 1}, {"slot": 1, "value": 1}])
                self.assertEqual((event["odds"], event["selected"]), ([120, 7], choice))
                self.assertEqual(event["combat_values"],
                                 {"attacker": {"strength": "1.50", "power": "10"},
                                  "defender": {"strength": "0.43", "power": "2"}})
                items = self.elements(event)
                self.assertEqual(items["odds-quote"]["bounds"], [638, 313, 695, 325])
                self.assertEqual(items["defender-modifier"]["label"], "NON COMBAT -50%")
                self.assertTrue(items[f"row-{choice}"]["selected"])

    def test_confirmed_battle_sinks_the_hive_vessel_under_the_sampled_seed(self):
        for output, second_line in ((self.stock, "GREEN STATUS."), (self.marine, "ACHIEVED GREEN STATUS.")):
            phases = self.phases(output)
            outcome = deepcopy(phases["proceed-focused"]["world"])
            outcome["units"][0]["damage"] = 1
            outcome["units"][1]["damage"] = 10
            promoted = phases["promotion"]
            self.assertEqual(promoted["world"], outcome)
            self.assertEqual(promoted["morale"], [{"slot": 0, "value": 2}, {"slot": 1, "value": 1}])
            items = self.elements(promoted)
            message = " ".join(items[f"report-{index}"]["label"] for index in (1, 2))
            self.assertTrue(message.endswith("ACHIEVED GREEN STATUS."))
            self.assertEqual(items["report-2"]["label"], second_line)
            outcome["units"].pop(1)
            for actor in outcome["units"][1:]:
                actor["runtime_id"] -= 1
            for phase in ("milestone", "gallery"):
                self.assertEqual(phases[phase]["world"], outcome)
            self.assertEqual(self.elements(phases["milestone"])["caption"]["label"], "FIRST PLANETARY BATTLE")
            outcome["units"][0]["movement_spent"] = 15
            final = phases["settled-map"]
            self.assertEqual(final["world"], outcome)
            self.assertEqual(final["selection"], [0, -1])
            self.assertEqual(self.elements(final)["tile-coordinates"]["label"], "(21,67)")
            self.assertEqual(final["morale"], [{"slot": 0, "value": 2}])
            self.assertFalse(any(actor["prototype_id"] == 3 for actor in final["world"]["units"]))
            host_before, host_after = [
                next(row for row in point["tiles"] if row["tile_xy"] == [21, 67]) for point in (promoted, final)
            ]
            self.assertEqual((host_before["contour"], host_after["contour"]), (50, 50))
            self.assertEqual((host_before["occupant"], host_after["occupant"]), (2, 2))
            self.assertEqual((host_before["items"], host_after["items"]), (0x1002, 0x1000))

    def test_original_all_player_world_and_viewports(self):
        stock, marine = self.phases(self.stock), self.phases(self.marine)
        self.assertEqual(list(stock), list(marine))
        for phase, point in stock.items():
            expected = deepcopy(point["world"])
            expected["units"][0].update(prototype_id=68, prototype_name="Marine Gun Foil")
            self.assertEqual(marine[phase]["world"], expected)
            self.assertEqual([player["id"] for player in expected["players"]], list(range(1, 8)))
            for field in ("relations", "energy", "native_minerals", "morale", "tiles"):
                self.assertEqual(point[field], marine[phase][field], (phase, field))
        for output in (self.stock, self.marine):
            for layout in [point["locations"] for point in output["workshop"] + output["trace"]] + [output["preferences"]]:
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)


if __name__ == "__main__":
    unittest.main()
