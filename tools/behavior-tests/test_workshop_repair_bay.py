"""Check original Repair Bay cargo recovery and measured controls."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-repair-bay"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ABILITY = "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD"


class WorkshopRepairBayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.stock, cls.repair = (indexed[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_original_workshop_applies_repair_bay_to_the_stock_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], ship_prototype=127), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocFlex", "Metal"])
        for key in ("opening", "designs", "workshop"):
            self.assertEqual(self.stock[key], self.repair[key])
        design = self.repair["designs"][-1]
        self.assertEqual((design["slot"], design["name"], design["ability_flags"], design["stored_cost"]),
                         (127, "Repair Transport", 1 << 21, 4))
        self.assertTrue(design["prototyped"])
        self.assertFalse(design["obsolete_for_player"])
        steps = {point["phase"]: point for point in self.repair["workshop"]}
        for phase in ("select-stock", "choose-repair", "apply-repair"):
            components = ("chassis_id", "weapon_id", "armor_id", "reactor_id")
            self.assertEqual(tuple(steps[phase]["draft"][key] for key in components), (3, 19, 0, 1))
        self.assertEqual(steps["select-stock"]["draft"]["ability_flags"], 0)
        self.assertEqual(steps["choose-repair"]["draft"]["ability_flags"], 1 << 21)
        self.assertEqual([steps[phase]["render"]["cost_minerals"] for phase in
                          ("select-stock", "choose-repair", "apply-repair")], [24, 32, 32])
        for focus, phase in enumerate(("open-picker", "focus-hull", "focus-carrier", "focus-repair")):
            items = self.elements(steps[phase])
            self.assertTrue(items[f"option-{focus}"]["selected"])
            self.assertEqual(items["option-3"]["label"], ABILITY)
            self.assertEqual(items["option-3"]["bounds"], [211, 403, 811, 419])
            self.assertEqual(items["option-3-cost"]["label"], "COST: 1")

    def test_original_editor_places_the_selected_ship_and_uninjured_scout(self):
        for output, prototype, name in ((self.stock, 3, "TRANSPORT FOIL"),
                                        (self.repair, 127, "REPAIR TRANSPORT")):
            for phase, slot, design, expected in (("ship", 7, prototype, name), ("passenger", 8, 2, "SCOUT PATROL")):
                record = output["placement"][phase]
                actor = record["unit"]
                self.assertEqual((actor["runtime_id"], actor["owner"], actor["x"], actor["y"],
                                  actor["home_base_id"], actor["prototype_id"], actor["damage"]),
                                 (slot, 1, 19, 67, 0, design, 0))
                options = [item["label"] for item in record["focused"]["elements"]
                           if item["role"] == "option" and item["selected"]]
                self.assertEqual(options, [expected])
            for focus, warning in enumerate(output["editor_warnings"]):
                items = {item["id"]: item for item in warning["elements"]}
                self.assertTrue(items[("editor-no", "editor-yes")[focus]]["selected"])
            staged = self.phases(output)["damaged-passenger"]
            self.assertEqual(staged["editor"], {"active": False, "used": True})
            self.assertEqual(staged["world"]["units"][8]["damage"], 6)
            self.assertEqual(staged["boarding_words"], {"7": -1, "8": -1})
            damage = self.elements(staged)["damage-percent"]
            self.assertEqual((damage["label"], damage["bounds"]), ("60%", [75, 712, 99, 721]))

    def test_original_boarding_and_sailing_preserve_damage_and_attachment(self):
        for output in (self.stock, self.repair):
            phases = self.phases(output)
            before = phases["damaged-passenger"]["world"]
            self.assertEqual(phases["board-command"]["world"], before)
            self.assertEqual(phases["board-command"]["boarding_words"], {"7": -1, "8": -1})
            command = self.elements(phases["board-command"])["command-board"]
            self.assertIn("BOARD TRANSPORT", command["label"])
            self.assertEqual(command["tone"], "light")
            expected = deepcopy(before)
            expected["units"][8]["order_code"] = 1
            for index, (phase, position) in enumerate((
                ("boarded", (19, 67)), ("water-1", (20, 66)), ("water-2", (22, 66)), ("water-3", (24, 66)),
            )):
                row = phases[phase]
                for slot in (7, 8):
                    expected["units"][slot].update(x=position[0], y=position[1])
                expected["units"][7]["movement_spent"] = index * 3
                self.assertEqual(row["world"], expected)
                self.assertEqual(row["boarding_words"], {"7": -1, "8": 7})
                paint = self.elements(row)
                if phase == "water-3":
                    self.assertEqual(row["selection"], [0, -1])
                    self.assertEqual(paint["tile-coordinates"]["label"], "(22,66)")
                else:
                    self.assertEqual(row["selection"], [1, 7])
                    self.assertEqual(paint["cargo"]["label"], "CARGO: 1/2")

    def test_both_original_transports_restore_one_damage_unit_at_the_year_boundary(self):
        for output in (self.stock, self.repair):
            phases = self.phases(output)
            before, after = (phases[phase] for phase in ("water-3", "next-mission-year"))
            self.assertEqual((before["world"]["turn"], after["world"]["turn"]), (1, 2))
            self.assertEqual(self.elements(before)["mission-year"]["label"], "MISSION YEAR 2101")
            self.assertEqual(self.elements(after)["mission-year"]["label"], "MISSION YEAR 2102")
            self.assertEqual((before["world"]["units"][8]["damage"], after["world"]["units"][8]["damage"]), (6, 5))
            self.assertEqual(after["world"]["units"][8], dict(before["world"]["units"][8], damage=5))
            self.assertEqual(after["world"]["units"][7], dict(before["world"]["units"][7], movement_spent=0))
            self.assertEqual(after["boarding_words"], {"7": -1, "8": 7})
            self.assertEqual(after["selection"], [1, 7])
            items = self.elements(after)
            self.assertEqual([items[key]["label"] for key in ("tile-coordinates", "tile-terrain", "movement", "cargo")],
                             ["(24,66)", "DEPTH: 466M", "MOVES: 3", "CARGO: 1/2"])
            self.assertEqual(items["cargo"]["bounds"], [15, 712, 70, 723])
            tile, = [row for row in after["tiles"] if (row["x"], row["y"]) == (24, 66)]
            self.assertEqual((tile["contour"], tile["occupant_slot"]), (50, 1))
            self.assertTrue(tile["items"] & 2)

    def test_all_player_state_and_observed_viewports_stay_paired(self):
        stock, repair = (self.phases(output) for output in (self.stock, self.repair))
        self.assertEqual(list(stock), list(repair))
        for phase, observed in stock.items():
            expected = deepcopy(observed["world"])
            expected["units"][7].update(prototype_id=127, prototype_name="Repair Transport")
            self.assertEqual(repair[phase]["world"], expected)
            self.assertEqual([row["id"] for row in expected["players"]], list(range(1, 8)))
            for key in ("energy", "native_minerals", "editor", "tiles", "boarding_words"):
                self.assertEqual(observed[key], repair[phase][key], (phase, key))

        for output in (self.stock, self.repair):
            layouts = [point["locations"] for point in output["trace"] + output["workshop"]]
            layouts.extend(output["editor_warnings"])
            for placement in output["placement"].values():
                layouts.extend([placement["menu"], placement["focused"], *placement["pages"]])
            for layout in layouts:
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {e["id"] for e in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for element in layout["elements"]:
                    left, top, right, bottom = element["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, element)
                    if element.get("parent") is not None:
                        self.assertIn(element["parent"], ids)


if __name__ == "__main__":
    unittest.main()
