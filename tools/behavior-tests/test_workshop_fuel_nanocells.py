"""Check original Fuel Nanocells authoring, flight, and settled removal."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-fuel-nanocells"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
COMPONENTS = ("chassis_id", "weapon_id", "armor_id", "reactor_id")
AIRCRAFT = 7


class WorkshopFuelNanocellsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.stock, cls.nanocell = (indexed[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(layout):
        return {row["id"]: row for row in layout["elements"]}

    def test_original_workshop_authors_and_commits_a_matched_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], aircraft_prototype=66), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocAir", "MatComp"])
        for key in ("opening", "designs", "workshop"):
            self.assertEqual(self.stock[key], self.nanocell[key])
        stock, nanocell = self.nanocell["designs"][-2:]
        for design, identity in ((stock, (65, "Gun Needlejet", 0, 2)),
                                 (nanocell, (66, "Nanocell Gun Needlejet", 1 << 27, 3))):
            self.assertEqual(tuple(design[key] for key in ("slot", "name", "ability_flags", "stored_cost")), identity)
            self.assertEqual(tuple(design[key] for key in COMPONENTS), (5, 0, 0, 1))
            self.assertTrue(design["prototyped"])
            self.assertFalse(design["obsolete_for_player"])
        steps = {row["phase"]: row for row in self.nanocell["workshop"]}
        for focus, phase in enumerate(("open-picker", "focus-superiority", "focus-nanocells")):
            paint = self.elements(steps[phase]["locations"])
            self.assertEqual([row["id"] for row in paint.values() if row.get("selected") is True], [f"option-{focus}"])
            self.assertEqual(paint["option-2"]["label"], "FUEL NANOCELLS: INCREASED AIR RANGE")
            self.assertEqual(paint["option-2"]["bounds"], [211, 393, 811, 409])
            self.assertEqual(steps[phase]["draft"]["ability_flags"], 0)
        self.assertEqual([steps[phase]["render"]["cost_minerals"] for phase in
                          ("select-stock", "choose-nanocells", "apply-nanocells")], [16, 24, 24])
        self.assertEqual(steps["choose-nanocells"]["designs"], self.nanocell["designs"][:-1])
        self.assertEqual(steps["choose-nanocells"]["draft"]["ability_flags"], 1 << 27)
        paint = self.elements(steps["choose-nanocells"]["locations"])
        self.assertEqual((paint["draft-name-0"]["label"], paint["draft-name-1"]["label"], paint["draft-stats"]["label"]),
                         ("NANOCELL GUN", "NEEDLEJET", "1-1-12 NANOCELL"))

    def test_real_editor_picker_selects_one_independently_verified_aircraft(self):
        for output, prototype, name in ((self.stock, 65, "GUN NEEDLEJET"),
                                        (self.nanocell, 66, "NANOCELL GUN NEEDLEJET")):
            placement = output["placement"]
            selected = [row["label"] for row in placement["focused"]["elements"]
                        if row["role"] == "option" and row["selected"]]
            self.assertEqual(selected, [name])
            actor = placement["unit"]
            keys = ("runtime_id", "owner", "x", "y", "home_base_id", "prototype_id", "damage", "movement_spent")
            self.assertEqual(tuple(actor[key] for key in keys), (AIRCRAFT, 1, 19, 67, 0, prototype, 0, 0))
            self.assertEqual(actor, self.phases(output)["at-home"]["world"]["units"][AIRCRAFT])
            for focus, warning in enumerate(output["editor_warnings"]):
                self.assertTrue(self.elements(warning)[("editor-no", "editor-yes")[focus]]["selected"])

    def test_original_fuel_numbers_and_movement_are_independently_visible(self):
        for output, fuel, y in ((self.stock, 20, 712), (self.nanocell, 24, 726)):
            points = self.phases(output)
            for name, used, available, moves, xy, hue in (
                ("at-home", 0, fuel, fuel // 2, "(19,67)", [0, 255, 0]),
                ("first-flight", 3, fuel - 1, fuel // 2 - 1, "(21,67)", [0, 255, 0]),
                ("first-end-settled", 0, fuel // 2, fuel // 2, "(21,67)", [255, 255, 0]),
            ):
                row = points[name]
                items = self.elements(row["locations"])
                actor = row["world"]["units"][AIRCRAFT]
                self.assertEqual((actor["movement_spent"], actor["work"]), (used, int(name == "first-end-settled")))
                self.assertEqual(row["selection"], [1, AIRCRAFT])
                self.assertEqual(items["unit-moves"]["label"], f"MOVES: {moves}")
                self.assertEqual(items["visible-fuel"]["label"], f"{available}/{fuel}")
                self.assertEqual((items["visible-fuel"]["rgb"], items["visible-fuel"]["bounds"]),
                                 (hue, [45, y, 75, y + 9]))
                self.assertEqual(items["tile-coordinates"]["label"], xy)
                self.assertEqual(items["mission-year"]["label"], "MISSION YEAR 2101")
                self.assertTrue(items["selected-aircraft-card"]["selected"])

    def test_second_off_base_confirmation_leaves_both_aircraft_absent(self):
        for output in (self.stock, self.nanocell):
            points = self.phases(output)
            for ordinal, before in (("first", "first-flight"), ("second", "first-end-settled")):
                for suffix, selected in (("default", 0), ("focused", 1)):
                    row = points[f"{ordinal}-end-{suffix}"]
                    items = self.elements(row["locations"])
                    self.assertEqual(row["world"], points[before]["world"])
                    self.assertEqual(row["modal"], 1)
                    self.assertEqual([items[f"end-choice-{n}"]["selected"] for n in (0, 1)],
                                     [selected == 0, selected == 1])
                    self.assertEqual(items["end-choice-1"]["label"], "YES, END THE TURN.")
            after = points["second-end-settled"]
            self.assertEqual((after["world"]["turn"], after["modal"], after["selection"]), (2, 0, [0, -1]))
            self.assertEqual([row["runtime_id"] for row in after["world"]["units"] if row["owner"] == 1], [0])
            paint = self.elements(after["locations"])
            self.assertEqual((paint["mission-year"]["label"], paint["tile-coordinates"]["label"]),
                             ("MISSION YEAR 2102", "(21,67)"))
            self.assertNotIn("visible-fuel", paint)
            stages = [points[phase] for phase in ("first-flight", "first-end-settled", "second-end-settled")]
            self.assertEqual([row["energy"]["1"] for row in stages], [11, 12, 13])
            self.assertEqual([row["native_minerals"]["minerals_stored"] for row in stages], [9, 10, 11])
            away = [next(tile for tile in row["tiles"] if (tile["x"], tile["y"]) == (21, 67)) for row in stages]
            self.assertEqual([tile["items"] & 2 for tile in away], [2, 2, 0])

    def test_all_player_native_state_and_location_measurements_stay_paired(self):
        stock, nanocell = (self.phases(output) for output in (self.stock, self.nanocell))
        self.assertEqual(list(stock), list(nanocell))
        for phase, point in stock.items():
            expected = deepcopy(point["world"])
            if phase != "second-end-settled":
                expected["units"][AIRCRAFT].update(prototype_id=66, prototype_name="Nanocell Gun Needlejet")
            self.assertEqual(nanocell[phase]["world"], expected)
            self.assertEqual([p["id"] for p in expected["players"]], list(range(1, 8)))
            for key in ("camera", "tiles", "selection", "energy", "native_minerals", "editor"):
                self.assertEqual(point[key], nanocell[phase][key], (phase, key))
            self.assertEqual({(tile["x"], tile["y"]) for tile in point["tiles"]}, {(19, 67), (21, 67)})

        for output in (self.stock, self.nanocell):
            placement = output["placement"]
            layouts = ([row["locations"] for row in output["trace"] + output["workshop"]]
                       + output["editor_warnings"] + placement["pages"] + [placement["menu"], placement["focused"]])
            for layout in layouts:
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = self.elements(layout)
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in ids.values():
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)


if __name__ == "__main__":
    unittest.main()
