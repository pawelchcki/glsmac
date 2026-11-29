"""Verify the paired original Classic capture and captured-city readbacks."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-conquer-capture.json"
EVIDENCE = UI / "observations/smac-gog-classic-conquer-capture.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
GARDEN = "Gaia's High Garden"


class ClassicConquerCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(EVIDENCE)
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def locations(self, identity):
        return self.points[identity]["locations"]

    def native(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds, index=0):
        action = self.steps[identity]["actions"][index]
        x, y = action["double"] if isinstance(action, dict) else action
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_repeat_metadata_and_declared_original_inputs(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual(self.output["scenario_sha256"], self.case["input"]["asset_sha256"])
        self.assertEqual(self.output["seed_readback"], {"crt": 1, "game": 1})
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 27)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[1:]],
                         [(point["id"], point["view"]) for point in self.steps.values()])
        self.assertEqual([point["id"] for point in self.trace if "world" in point],
                         [step["id"] for step in self.steps.values() if step.get("world")])

    def test_editor_fixture_is_one_independent_rover(self):
        self.assertEqual(self.native("stock-world"), self.native("adjacent-dry-tile"))
        stock, staged, ready = (self.native(phase) for phase in ("stock-world", "rover-created", "before-attack"))
        self.assertEqual(stock["bases"], staged["bases"])
        self.assertEqual(staged["units"][:-1], stock["units"])
        self.assertEqual(staged["units"], ready["units"])
        extra = staged["units"][-1]
        self.assertEqual((extra["owner"], extra["name"], extra["xy"], extra["home_slot"], extra["raw_damage"]),
                         (5, "Unity Rover", [28, 14], -1, 0))
        self.assertEqual(self.locations("adjacent-dry-tile")["elevation"]["label"], "ELEV: 10M")
        self.assertEqual(self.locations("editor-off")["editor_deactivated"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        self.assertEqual(self.locations("before-attack")["rover"]["morale"]["label"], "ELITE (+)")
        self.assertEqual(self.locations("before-attack")["rover"]["home"]["label"], "INDEPENDENT")

    def test_combat_removes_defender_before_separate_entry_transfers_city(self):
        before, defeated, after = (self.native(phase) for phase in
                                   ("before-attack", "defender-defeated", "ordinary-entry-captures-base"))
        self.assertEqual(defeated, self.native("after-combat-before-entry"))
        target, combat_city, captured = (point["bases"][1] for point in (before, defeated, after))
        self.assertEqual([(base["name"], base["xy"], base["population"]) for base in (target, combat_city, captured)],
                         [(GARDEN, [28, 12], 2)] * 3)
        self.assertEqual([base["owner"] for base in (target, combat_city, captured)], [1, 1, 5])
        defender, = [unit for unit in before["units"] if unit["xy"] == [28, 12]]
        self.assertEqual((defender["owner"], defender["name"], defender["home_slot"]), (1, "Scout Patrol", 1))
        self.assertEqual([len(point["units"]) for point in (before, defeated, after)], [10, 9, 9])
        self.assertTrue(all(unit["xy"] != [28, 12] for unit in defeated["units"]))
        rovers = [point["units"][-1] for point in (before, defeated, after)]
        self.assertEqual([actor["xy"] for actor in rovers], [[28, 14], [28, 14], [28, 12]])
        self.assertEqual([actor["raw_damage"] for actor in rovers], [0, 3, 0])
        self.assertEqual([actor["raw_moves_spent"] for actor in rovers], [0, 3, 6])
        self.assertEqual([actor["home_slot"] for actor in rovers], [-1, -1, -1])
        for key in ("defender-defeated", "ordinary-entry-captures-base"):
            self.assertEqual(self.steps[key]["actions"], ["KP_Up"])
        self.assertEqual(self.locations("defender-defeated")["topic"], "damage")
        self.assertEqual(self.locations("after-combat-before-entry")["rover"]["damage"]["label"], "DAMAGED: 30%")
        self.assert_click("after-combat-before-entry", self.locations("defender-defeated")["close"]["bounds"])
        self.assertEqual([(tile["has_base"], tile["has_unit"]) for tile in after["focus_tiles"]],
                         [(False, False), (True, True)])

    def test_all_player_actors_and_unrelated_bases_are_accounted_for(self):
        start, combat, final = (self.native(phase) for phase in
                                ("before-attack", "defender-defeated", "ordinary-entry-captures-base"))
        for point in (start, combat, final):
            self.assertEqual(point["dimensions"], [48, 48])
            self.assertEqual(point["valid_staggered_tiles"], 1152)
            self.assertEqual([player["slot"] for player in point["players"]], list(range(1, 8)))
            for kind in ("bases", "units"):
                slots = [slot for player in point["players"] for slot in player[kind]]
                if kind == "units":
                    slots.extend(point["native_unit_slots"])
                self.assertEqual(sorted(slots), list(range(len(point[kind]))))
            for actor in point["bases"] + point["units"]:
                x, y = actor["xy"]
                self.assertEqual((x + y) % 2, 0)
                self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)
        self.assertEqual([player["bases"] for player in final["players"]], [[4], [], [], [], [0, 1, 2, 3], [], [5]])
        self.assertEqual(final["bases"][4]["name"], "Virgin Soil")
        self.assertEqual(final["bases"][4]["owner"], 1)

        def unchanged(world):
            return [base for base in world["bases"] if base["slot"] != 1]

        # Native slots compact after a defender is removed. Support-list slot numbers can follow that compaction.
        for kind in ("name", "xy", "owner", "population", "production"):
            self.assertEqual([entry[kind] for entry in unchanged(start)], [entry[kind] for entry in unchanged(final)])
        opened = self.native("captured-map")
        virgin_soil, revised = (world["bases"][4] for world in (final, opened))
        self.assertEqual(virgin_soil["production"]["name"], "Scout Patrol")
        self.assertEqual(revised, {**virgin_soil, "production": {"design": 1, "name": "Formers",
                                                                 "minerals": 0, "waiting_count": 0}})
        self.assertEqual(opened, {**final, "bases": [revised if city["slot"] == 4 else city
                                                    for city in final["bases"]]})
        for phase in ("captured-resource", "captured-support", "captured-city-closed"):
            self.assertEqual(opened, self.native(phase))

    def test_captured_production_support_and_diverted_credits_are_visible(self):
        before, combat, captured = (self.native(phase)["bases"][1] for phase in
                                    ("before-attack", "defender-defeated", "ordinary-entry-captures-base"))
        self.assertEqual([point["production"] for point in (before, combat, captured)], [
            {"design": 1, "name": "Formers", "minerals": 0, "waiting_count": 0},
            {"design": 2, "name": "Scout Patrol", "minerals": 0, "waiting_count": 0},
            {"design": 2, "name": "Scout Patrol", "minerals": 0, "waiting_count": 0},
        ])
        self.assertEqual([base["supported_unit_slots"] for base in (before, combat, captured)], [[4], [], []])
        notice = self.locations("ordinary-entry-captures-base")
        self.assertEqual((notice["title"]["label"], notice["captured_city"], notice["diverted_credits"]),
                         ("SECURITY CHIEF", GARDEN, 87))
        self.assert_click("captured-map", notice["ok"]["bounds"])
        self.assertEqual(self.locations("before-attack")["campaign"]["energy"]["amount"], 91)
        self.assertEqual(notice["campaign"]["energy"]["amount"], 178)
        self.assertEqual(notice["campaign"]["year"]["label"], "MISSION YEAR 2169")
        painted_map = self.locations("captured-map")
        self.assertEqual(painted_map["base_marker"]["project"]["label"], "(OBJECTIVE: SCOUT PATROL)")
        self.assertEqual(painted_map["base_marker"]["population"]["label"], "2")
        self.assertEqual(painted_map["rover"]["tile"]["coordinates"], [28, 12])
        for identity, tab in (("captured-resource", "resource"), ("captured-support", "support")):
            city = self.locations(identity)
            self.assertEqual(city["name"]["label"], GARDEN.upper())
            self.assertTrue(city["tabs"][tab]["selected"])
            self.assertEqual(city["energy"], 178)
            self.assertEqual(city["project"]["label"], "SCOUT PATROL")
            self.assertEqual((city["stock"]["stock"], len(city["stock"]["cells"])), (0, 20))
            self.assertEqual((city["mineral_flow"]["intake"], city["mineral_flow"]["consumption"]), (1, 0))
            self.assertEqual(len(city["population"]["citizen_bounds"]), 2)
            self.assertEqual([row["item"] for row in city["queue"]["rows"]], [None] * 8)
            self.assertEqual(city["support"]["units"], [])
            self.assertTrue(city["stationed"]["stats_bounds"])
        self.assert_click("captured-support", self.locations("captured-resource")["tabs"]["support"]["bounds"])
        self.assert_click("captured-city-closed", self.locations("captured-support")["controls"]["ok"]["bounds"])


if __name__ == "__main__":
    unittest.main()
