"""Verify an original authored Police Infantry's effect on the actual city Psych view."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-police-city-effect"
PAIRED = "design-workshop-police-chassis-eligibility"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
EFFECTS = ("scout-alone", "empty-garrison", "police-infantry-alone")


def pack(slug):
    suite = read_json(UI / f"cases/{slug}.json")
    record = read_json(UI / f"observations/smacx-gog-2.0-{slug}.json")
    case, = suite["cases"]
    return case, record, validate_observations(record, suite)[case["id"]]


class WorkshopPoliceCityEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.output = pack(SLUG)
        cls.trace = cls.output["trace"]
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def units(self, action):
        return {row["runtime_id"]: row for row in self.points[action]["world"]["units"] if row["owner"] == 1}

    def test_original_repeats_match_known_eligibility_and_authored_prototype(self):
        case, prior, output = pack(PAIRED)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.record["reference"]["paired_adapter_sha256"], prior["reference"]["adapter_sha256"])
        self.assertEqual(self.case["input"]["fixture"], case["input"]["fixture"])
        for key in ("executable_sha256", "assets_sha256", "engine_version", "gaian_source", "map_sha256"):
            self.assertEqual(self.record["reference"][key], prior["reference"][key])
        authored, = [row for row in output["trace"] if row["action"] == "apply-police-infantry"]
        self.assertEqual(self.output["authored_design"], authored["committed_design"])
        self.assertEqual(self.output["workshop_quote"], authored["render"])
        self.assertEqual(self.output["workshop_quote"]["cost_minerals"], 8)
        self.assertEqual(self.output["authored_design"]["slot"], 65)
        self.assertEqual(self.output["authored_design"]["ability_flags"], 4194304)
        self.assertTrue(self.output["authored_design"]["prototyped"])
        opening = self.trace[0]["world"]
        units = [{key: value for key, value in row.items() if key != "home_base_id"} for row in opening["units"]]
        self.assertEqual(dict(opening, units=units), output["world"])
        self.assertEqual(len(self.trace), 19)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 197)
        self.assertEqual(len(self.output["workshop_locations"]["elements"]), 33)
        for step, point in zip(self.case["input"]["steps"], self.trace, strict=True):
            self.assertEqual((point["action"], point["screen"], point["controls"], point["garrison"], point["editor"]["active"]),
                             (step["id"], step["screen"], step["controls"], step["garrison"], step["editor"]))
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(point["world"]["turn"], 1)

    def test_original_editor_prepares_eight_worked_tiles_and_the_actual_design(self):
        first = self.points["authored-map"]["world"]["bases"][0]
        grown = self.points["prepare-eight-inhabitants"]["world"]["bases"][0]
        workers = self.points["work-eight-tiles"]["world"]["bases"][0]
        self.assertEqual((first["population"], first["workers"], first["specialists"]), (1, 0, 1))
        self.assertEqual((grown["population"], grown["workers"], grown["specialists"]), (8, 0, 8))
        self.assertEqual((workers["population"], workers["workers"], workers["specialists"], workers["worked_mask"]), (8, 8, 0, 511))
        layout = self.elements("work-eight-tiles")
        self.assertEqual([layout[f"worked-tile-{i}"]["role"] for i in range(1, 9)], ["marker"] * 8)
        choice = self.elements("focus-police-infantry")["create-option-2"]
        self.assertEqual(choice["label"], "POLICE INFANTRY")
        self.assertTrue(choice["selected"])
        unit = self.units("place-police-outside")[7]
        self.assertEqual((unit["prototype_id"], unit["home_base_id"], unit["x"], unit["y"], unit["movement_spent"]),
                         (65, 0, 21, 67, 0))
        self.assertEqual(self.points["disable-editor"]["editor"], {"active": False, "used": True})

    def test_real_movement_changes_physical_garrison_membership_in_a_paused_year(self):
        expected = (
            ([(0, 2, -1, 19, 67, 0), (7, 65, 0, 21, 67, 0)], [0]),
            ([(0, 2, -1, 17, 67, 3), (7, 65, 0, 21, 67, 0)], []),
            ([(0, 2, -1, 17, 67, 3), (7, 65, 0, 19, 67, 3)], [7]),
        )
        for action, (actors, garrison) in zip(EFFECTS, expected, strict=True):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["garrison"], garrison)
                self.assertEqual([(u["runtime_id"], u["prototype_id"], u["home_base_id"], u["x"], u["y"], u["movement_spent"])
                                  for u in self.units(action).values()], actors)
                self.assertEqual(point["editor"], {"active": False, "used": True})
        for action in ("move-scout-west", "move-police-home"):
            self.assertEqual(self.points[action]["controls"], ["KP_Left"])

    def test_actual_psych_rows_measure_one_ordinary_police_effect_and_two_for_the_ability(self):
        for action, drones, police_row in (("scout-alone", 1, True), ("empty-garrison", 2, False),
                                           ("police-infantry-alone", 0, True)):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["social"]["1"]["ratings"][5], -1)
                psych = point["psych"]
                self.assertEqual(psych["unmodified"], ["worker"] * 6 + ["drone"] * 2)
                self.assertEqual(psych["inhabitants"], ["worker"] * (8 - drones) + ["drone"] * drones)
                layout = self.elements(action)
                self.assertTrue(layout["psych-tab"]["selected"])
                self.assertEqual(layout["psych-tab"]["bounds"], [578, 299, 706, 319])
                self.assertEqual(layout["psych-unmodified-label"]["label"], "UNMODIFIED")
                self.assertEqual(layout["psych-unmodified-citizen-8"]["bounds"], [478, 100, 508, 138])
                self.assertEqual(layout["inhabitant-8"]["bounds"], [605, 628, 644, 676])
                if police_row:
                    self.assertEqual(psych["police"], psych["inhabitants"])
                    self.assertEqual(layout["psych-police-label"]["label"], "POLICE")
                    self.assertEqual(layout["psych-police-citizen-8"]["bounds"], [478, 139, 508, 177])
                else:
                    self.assertNotIn("police", psych)
                    self.assertNotIn("psych-police", layout)
                for index, kind in enumerate(psych["inhabitants"], start=1):
                    self.assertEqual(layout[f"inhabitant-{index}"]["kind"], kind)

    def test_city_and_other_factions_remain_identical_as_the_two_units_move(self):
        ordinary = self.points["scout-alone"]
        self.assertEqual(ordinary["energy"]["1"], 11)
        for action in (*EFFECTS, "finish-map"):
            point = self.points[action]
            for key in ("cities", "energy", "social", "prototypes"):
                self.assertEqual(point[key], ordinary[key])
            for key in ("bases", "players", "map", "turn"):
                self.assertEqual(point["world"][key], ordinary["world"][key])
            self.assertEqual([row for row in point["world"]["units"] if row["owner"] != 1],
                             [row for row in ordinary["world"]["units"] if row["owner"] != 1])

    def test_all_measured_positions_are_distinct_elements_in_original_viewport(self):
        locations = [row["locations"] for row in self.trace] + [self.output["workshop_locations"]]
        for location in locations:
            self.assertEqual(location["space"], "viewport-pixels-top-left")
            self.assertEqual(location["size"], [1024, 768])
            items = location["elements"]
            ids = {row["id"] for row in items}
            self.assertEqual(len(ids), len(items))
            for item in items:
                left, top, right, bottom = item["bounds"]
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                self.assertIn(item["parent"], ids | {None})


if __name__ == "__main__":
    unittest.main()
