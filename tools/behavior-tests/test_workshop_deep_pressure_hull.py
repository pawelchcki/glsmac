"""Check original Deep Pressure Hull authoring and adjacent detection."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-deep-pressure-hull"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
HULL = "DEEP PRESSURE HULL: OPERATES UNDERWATER"
BAY = "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD"


class WorkshopDeepPressureHullTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.surface, cls.sub = (indexed[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    @staticmethod
    def masks(point):
        return [item["mask"] for item in point["visibility_at_vehicles"]]

    def test_original_hull_is_offered_for_the_foil_and_applies_as_sub_transport(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], target_prototype=127), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocFlex", "Metal"])
        for key in ("opening", "workshop", "designs"):
            self.assertEqual(self.surface[key], self.sub[key])
        designs = self.sub["designs"]
        self.assertEqual([(row["slot"], row["name"], row["ability_flags"]) for row in designs],
                         [(64, "Gun Foil", 0), (65, "Sea Formers", 0), (66, "Sea Colony Pod", 0),
                          (127, "Sub Transport", 64)])
        design = designs[-1]
        self.assertEqual(tuple(design[key] for key in ("chassis_id", "weapon_id", "armor_id", "reactor_id")),
                         (3, 19, 0, 1))
        self.assertEqual(design["stored_cost"], 4)
        self.assertTrue(design["prototyped"])
        self.assertFalse(design["obsolete_for_player"])
        phases = {row["phase"]: row for row in self.sub["workshop"]}
        phases_without_hull = ("surface-transport", "infantry-transport", "cancel-infantry", "reselect-transport")
        self.assertEqual([phases[phase]["draft"]["ability_flags"] for phase in phases_without_hull], [0] * 4)
        self.assertEqual([phases[phase]["draft"]["chassis_id"] for phase in phases_without_hull], [3, 0, 0, 3])
        for key in ("weapon_id", "armor_id", "reactor_id"):
            self.assertEqual([phases[phase]["draft"][key] for phase in phases_without_hull], [design[key]] * 4)
        infantry = self.elements(phases["infantry-picker"])
        self.assertEqual([row["label"] for row in infantry.values() if row["role"] == "option"],
                         ["NO SPECIAL ABILITY", BAY])
        for phase, focus in (("naval-picker", 0), ("focus-hull", 1)):
            items = self.elements(phases[phase])
            self.assertEqual([row["label"] for row in items.values() if row["role"] == "option"],
                             ["NO SPECIAL ABILITY", HULL, "CARRIER DECK: MOBILE AIRBASE", BAY])
            self.assertTrue(items[f"option-{focus}"]["selected"])
            self.assertEqual(items["option-1"]["bounds"], [211, 365, 811, 381])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")
        self.assertEqual([phases[phase]["render"]["cost_minerals"] for phase in
                          ("surface-transport", "infantry-transport", "reselect-transport", "choose-hull", "apply-sub")],
                         [24, 16, 24, 32, 32])

    def test_original_observer_launches_with_both_targets_unseen(self):
        for case, prototype, name in ((self.surface, 3, "Transport Foil"), (self.sub, 127, "Sub Transport")):
            phases = self.phases(case)
            for phase, xy, spent, terrain in (
                ("prepared", (19, 67), 0, "FLAT & ARID"), ("launch", (20, 66), 3, "DEPTH: 468M"),
            ):
                point = phases[phase]
                observer, target = point["world"]["units"][:2]
                self.assertEqual((observer["owner"], observer["prototype_id"], observer["x"], observer["y"],
                                  observer["movement_spent"]), (1, 64, *xy, spent))
                self.assertEqual((target["owner"], target["prototype_id"], target["prototype_name"],
                                  target["x"], target["y"], target["damage"], target["movement_spent"]),
                                 (2, prototype, name, 24, 66, 0, 0))
                items = self.elements(point)
                self.assertEqual(items["tile-terrain"]["label"], terrain)
                self.assertEqual(point["selection"], [1, 0])
                self.assertEqual(self.masks(point), [0] * 7)
                self.assertFalse(point["target_badge_painted"])
                self.assertNotIn("target-badge", items)

    def test_adjacent_surface_target_opens_original_contact_and_sub_stays_hidden(self):
        surface, sub = (self.phases(case) for case in (self.surface, self.sub))
        self.assertEqual(list(surface), ["prepared", "launch", "contact-open", "close-contact-focused", "approach"])
        self.assertEqual(list(sub), ["prepared", "launch", "approach"])
        for phase, option in (("contact-open", 0), ("close-contact-focused", 1)):
            point = surface[phase]
            self.assertEqual(point["modal"], 1)
            self.assertEqual(self.masks(point), [4, 2, 0, 0, 0, 0, 0])
            items = self.elements(point)
            self.assertIn("CHAIRMAN YANG OF THE HIVE", items["contact-message"]["label"])
            self.assertTrue(items[f"contact-choice-{option}"]["selected"])
        self.assertEqual(self.elements(surface["close-contact-focused"])["contact-choice-1"]["bounds"],
                         [183, 436, 838, 456])
        for point in (surface["approach"], sub["approach"]):
            observer = point["world"]["units"][0]
            self.assertEqual((observer["x"], observer["y"], observer["movement_spent"]), (22, 66, 6))
            self.assertEqual(point["modal"], 0)
            self.assertEqual(point["selection"], [1, 0])
            items = self.elements(point)
            self.assertEqual([items[key]["label"] for key in ("tile-coordinates", "tile-terrain", "unit-movement")],
                             ["(22,66)", "DEPTH: 492M", "MOVES: 2"])
        self.assertEqual(self.masks(surface["approach"]), [4, 2, 0, 0, 0, 0, 0])
        self.assertEqual(self.masks(sub["approach"]), [4, 0, 0, 0, 0, 0, 0])
        self.assertTrue(surface["approach"]["target_badge_painted"])
        self.assertEqual(self.elements(surface["approach"])["target-badge"]["bounds"], [742, 245, 758, 268])
        self.assertFalse(sub["approach"]["target_badge_painted"])
        self.assertNotIn("target-badge", self.elements(sub["approach"]))

    def test_both_vessels_remain_on_the_same_observed_shallow_tile(self):
        surface, sub = (self.phases(case) for case in (self.surface, self.sub))
        for phase in sub:
            expected = deepcopy(surface[phase]["world"])
            expected["units"][1].update(prototype_id=127, prototype_name="Sub Transport")
            self.assertEqual(sub[phase]["world"], expected)
            self.assertEqual([row["id"] for row in expected["players"]], list(range(1, 8)))
            for field in ("energy", "native_minerals", "editor", "tiles"):
                self.assertEqual(surface[phase][field], sub[phase][field], (phase, field))
        tile, = [item for item in sub["approach"]["tiles"] if (item["x"], item["y"]) == (24, 66)]
        self.assertEqual((tile["contour"], tile["occupant_slot"]), (50, 2))
        self.assertTrue(tile["items"] & 2)
        self.assertTrue(tile["visibility_mask"] & 2)

    def test_measures_original_viewport_geometry(self):
        for case in (self.surface, self.sub):
            for point in case["workshop"] + case["trace"]:
                layout = point["locations"]
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)
        chassis = next(row for row in self.sub["workshop"] if row["phase"] == "open-chassis")
        items = self.elements(chassis)
        self.assertEqual((items["cell-0-0"]["label"], items["cell-0-3"]["label"]), ("INFANTRY", "FOIL"))
        self.assertEqual(items["cell-0-3"]["bounds"], [567, 172, 672, 263])
        self.assertTrue(items["cell-0-3"]["selected"])


if __name__ == "__main__":
    unittest.main()
