"""Check two original runs of ordinary production for the auto-designed Recon Rover."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-auto-recon-production"
PREFIX = "design-workshop-auto-design-proposal-yes"
RECON = {
    "runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 64, "prototype_name": "Recon Rover",
    "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": 0,
}


class WorkshopAutoReconProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases" / f"{PACK}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{PACK}.json")
        cls.case, = cases["cases"]
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["action"]: row for row in cls.output["trace"]}

    def city(self, checkpoint):
        city, = [row for row in self.points[checkpoint]["world"]["bases"] if row["owner"] == 1]
        return city

    def elements(self, checkpoint):
        return {row["id"]: row for row in self.points[checkpoint]["locations"]["elements"]}

    def designs(self, checkpoint):
        return {row["slot"]: row for row in self.points[checkpoint]["prototypes"]}

    def test_repeat_and_frozen_proposal_prefix(self):
        path = UI / "observations" / f"smacx-gog-2.0-{PREFIX}.json"
        before = read_json(path)
        self.assertEqual(self.output["prefix_sha256"], sha256(path.read_bytes()).hexdigest())
        self.assertEqual(self.output["prefix_sha256"],
                         "7914074dc404db4433063522b99d7051fcab8041fc1c2770109bfada7a79ee2e")
        self.assertEqual(self.record["repeat"], 2)
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], before["reference"][key])
        tail = before["observations"][0]["output"]["trace"][-1]
        initial = self.points["initial"]
        self.assertEqual(initial["prototypes"], tail["prototypes"])
        self.assertEqual(initial["queue"], tail["queue"])
        initial_world = initial["world"]
        old_world = tail["world"]
        for key in ("players", "turn", "bases", "map"):
            self.assertEqual(initial_world[key], old_world[key])
        self.assertEqual([{k: v for k, v in row.items() if k != "home_base_id"} for row in initial_world["units"]],
                         old_world["units"])

    def test_real_selection_sets_project_and_spends_minerals_on_completion(self):
        offer = self.points["open-production"]["picker"]
        focus = self.points["focus-recon"]["picker"]
        self.assertEqual(offer["options"][4]["label"], "Formers")
        self.assertEqual((offer["selected_index"], focus["selected_index"]), (4, 0))
        self.assertEqual(focus["options"][0], {"native_id": 64, "label": "Recon Rover", "details": ["2 turns", "2-1-2"]})
        self.assertTrue(self.elements("focus-recon")["option-0"]["selected"])
        self.assertEqual(self.elements("focus-recon")["focus-outline"]["bounds"], [177, 70, 307, 173])
        effects = [("initial", 1, 14), ("confirm-recon", 64, 14), ("city-one-year", 64, 15),
                   ("birth-and-breakthrough", 64, 0), ("city-after-birth", 64, 0)]
        for action, project, minerals in effects:
            with self.subTest(action=action):
                city = self.city(action)
                self.assertEqual((city["project_id"], city["raw_minerals"]), (project, minerals))
                self.assertEqual(self.points[action]["queue"], {"current": project, "waiting": []})
        for action, value in (("confirm-recon", 2), ("city-one-year", 1), ("city-after-birth", 16)):
            self.assertEqual(self.elements(action)["project-turns"]["label"], f"TURNS: {value}")
            self.assertEqual([self.elements(action)[f"queue-slot-{n}"]["label"] for n in range(1, 9)],
                             [f"{n}. EMPTY SLOT" for n in range(1, 9)])

    def test_ordinary_turns_link_the_new_unit_to_its_native_design_and_home(self):
        expected_unit = False
        for step in self.case["input"]["steps"]:
            point = self.points[step["id"]]
            self.assertEqual(point["world"]["turn"], step["turn"])
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(point["world"]["map"], {"width": 40, "height": 80})
            for location in [*point["world"]["units"], *point["world"]["bases"]]:
                self.assertTrue(0 <= location["x"] < 40 and 0 <= location["y"] < 80)
                self.assertEqual((location["x"] + location["y"]) % 2, 0)
            if step["turn"] == 8:
                expected_unit = True
            with self.subTest(action=step["id"]):
                matches = [row for row in point["world"]["units"] if row["owner"] == 1 and row["prototype_id"] == 64]
                self.assertEqual(matches, [RECON] if expected_unit else [])
                self.assertEqual(point["source_garrison"], [0, 7] if expected_unit else [0])
                self.assertEqual(self.designs(step["id"])[64], self.designs("initial")[64])
                self.assertEqual(self.designs(step["id"])[65], self.designs("initial")[65])
        design = self.designs("finish")[64]
        self.assertEqual((design["chassis_id"], design["weapon_id"], design["armor_id"], design["reactor_id"],
                          design["stored_cost"], design["prototyped"]), (1, 1, 0, 1, 2, True))
        finished = self.points["finish"]
        self.assertEqual(finished["city_name"], "Gaia's Landing")
        self.assertEqual(finished["map_selection"]["unit_runtime_id"], 7)
        self.assertEqual(finished["camera"], {
            "pixel_origin_xy": [0, 0], "pixels_per_tile_xy": [96, 48], "target_tile_xy": [19, 67],
            "top_left_tile_xy": [8, 54], "zoom_factor": 0,
        })
        self.assertEqual([self.city("finish")[axis] for axis in ("x", "y")], [RECON["x"], RECON["y"]])

    def test_simultaneous_research_and_original_birth_notice(self):
        breakthrough = self.elements("birth-and-breakthrough")
        self.assertEqual(breakthrough["breakthrough-technology"]["label"], "DOCTRINE: FLEXIBILITY")
        self.assertEqual(breakthrough["foil"]["label"], "FOIL (4)")
        self.assertEqual(breakthrough["selected-unit"]["label"], "RECON ROVER")
        self.assertEqual(self.elements("birth-notice-and-proposal")["production-notice"]["label"],
                         "GAIA'S LANDING BUILDS RECON ROVER.")
        self.assertTrue(self.elements("birth-notice-and-proposal")["proposal-no"]["selected"])
        before = self.designs("leave-city-one-year")
        after = self.designs("birth-and-breakthrough")
        self.assertEqual({slot: after[slot]["name"] for slot in after.keys() - before.keys()},
                         {66: "Laser Skimship", 67: "Sea Formers", 68: "Sea Colony Pod"})
        by_id = {row["id"]: row for row in self.points["finish"]["world"]["players"]}
        self.assertEqual((by_id[1]["owned_tech_ids"], by_id[1]["research_target"]), ([3, 5, 6, 36], 78))

    def test_recon_and_scout_remain_available_and_original_map_matches(self):
        picker = self.points["production-after-birth"]["picker"]
        self.assertEqual(picker["selected_index"], 0)
        self.assertEqual(picker["options"][0], {"native_id": 64, "label": "Recon Rover", "details": ["16 turns", "2-1-2"]})
        self.assertEqual(picker["options"][1], {"native_id": 65, "label": "Scout Rover", "details": ["16 turns", "1-1-2"]})
        finish = self.elements("finish")
        self.assertEqual(finish["selected-unit-home"]["label"], "GAIA'S LANDING")
        self.assertEqual(finish["selected-unit-moves"]["label"], "MOVES: 2")
        self.assertEqual(finish["tile-coordinates"]["label"], "(19,67)")
        self.assertEqual((finish["stack-recon"]["label"], finish["stack-scout"]["label"]), ("2-1-2", "1-1-1"))
        self.assertEqual(self.points["production-after-birth"]["world"], self.points["finish"]["world"])

    def test_all_recorded_elements_are_viewport_locations(self):
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])
        for action, point in self.points.items():
            with self.subTest(action=action):
                locations = point["locations"]
                self.assertEqual((locations["space"], locations["size"]), ("viewport-pixels-top-left", [1024, 768]))
                identities = self.elements(action)
                self.assertEqual(len(identities), len(locations["elements"]))
                for row in locations["elements"]:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"] is not None:
                        self.assertIn(row["parent"], identities)
        for before, after, identity in (
            ("open-city", "open-production", "change"),
            ("open-production", "focus-recon", "option-0"),
            ("focus-recon", "confirm-recon", "ok"),
            ("leave-city", "advance-one-year", "turn-complete"),
            ("leave-city-one-year", "birth-and-breakthrough", "turn-complete"),
            ("birth-and-breakthrough", "birth-notice-and-proposal", "breakthrough-ok"),
            ("birth-notice-and-proposal", "decline-new-proposal", "proposal-ok"),
            ("production-after-birth", "cancel-production-after-birth", "cancel"),
        ):
            x, y = self.points[after]["control"]
            left, top, right, bottom = self.elements(before)[identity]["bounds"]
            self.assertTrue(left <= x < right and top <= y < bottom, (before, after))


if __name__ == "__main__":
    unittest.main()
