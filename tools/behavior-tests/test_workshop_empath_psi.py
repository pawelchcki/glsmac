"""Verify the repeat-backed original Empath Workshop and player-led psi fight."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-empath-psi"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopEmpathPsiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.scout, cls.empath = (outputs[case["id"]] for case in suite["cases"])
        cls.cases = [case["input"] for case in suite["cases"]]

    def test_pinned_original_and_prepared_all_player_pair(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.cases[0], attacker_prototype=64), self.cases[1])
        for field in ("opening_world", "workshop", "committed_design"):
            self.assertEqual(self.scout[field], self.empath[field])
        source = deepcopy(self.scout["staged"])
        source["world"]["units"][0].update(prototype_id=64, prototype_name="Empath Scout Infantry")
        self.assertEqual(source, self.empath["staged"])
        pairs = self.empath["fixture_stack_links"]
        self.assertEqual(pairs, self.scout["fixture_stack_links"])
        self.assertEqual([row["slot"] for row in pairs], [1, 2])
        self.assertEqual([sorted(row["before"]) for row in pairs], [[-1, 2], [-1, 1]])
        self.assertEqual([row["after"] for row in pairs], [[-1, -1], [-1, -1]])
        self.assertNotEqual(pairs[0]["before"].index(-1), pairs[1]["before"].index(-1))
        hive = [u for u in source["world"]["units"] if u["owner"] == 2]
        self.assertEqual([(u["prototype_id"], u["x"], u["y"], u["damage"]) for u in hive], [(2, 1, 3, 0), (8, 20, 68, 0)])
        self.assertEqual([(tile["role"], tile["x"], tile["y"]) for tile in source["encounter"]["tiles"]],
                         [("attacker_tile", 19, 67), ("defender_tile", 20, 68)])

    def test_actual_picker_and_native_authored_recipe(self):
        trace = {row["action"]: row for row in self.empath["workshop"]}
        self.assertEqual(list(trace), ["open-workshop", "open-ability-picker", "focus-empath", "choose-empath", "apply-design"])
        for phase in ("open-ability-picker", "focus-empath"):
            elements = {element["id"]: element for element in trace[phase]["locations"]["elements"]}
            self.assertEqual(elements["dialog"]["bounds"], [199, 325, 825, 445])
            self.assertEqual(elements["option-1"]["label"], "EMPATH SONG: +50% ATTACK VS. PSI")
            self.assertEqual(elements["option-1"]["bounds"], [211, 384, 811, 400])
            self.assertEqual(elements["option-1-label"]["bounds"], [218, 386, 454, 400])
            self.assertEqual(elements["option-1-cost"]["label"], "COST: 2")
            self.assertIs(elements["option-1"]["selected"], phase == "focus-empath")
            self.assertEqual(trace[phase]["draft"]["ability_flags"], 0)
        self.assertEqual(trace["open-workshop"]["render"]["cost_minerals"], 8)
        self.assertEqual(trace["choose-empath"]["designs"], [])
        self.assertEqual(trace["choose-empath"]["draft"]["ability_flags"], 2048)
        self.assertEqual(trace["apply-design"]["render"]["cost_minerals"], 16)
        self.assertEqual(self.empath["committed_design"], {
            "slot": 64, "name": "Empath Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 2048, "stored_cost": 2,
            "obsolete_for_player": False, "prototyped": True,
        })
        self.assertEqual(trace["apply-design"]["designs"], [self.empath["committed_design"]])

    def test_measured_geometry_and_all_player_world(self):
        for result in (self.scout, self.empath):
            for step in [*result["workshop"], *result["combat"]]:
                locations = step["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                elements = {row["id"]: row for row in locations["elements"]}
                self.assertEqual(len(elements), len(locations["elements"]))
                for row in elements.values():
                    x, y, right, bottom = row["bounds"]
                    self.assertTrue(0 <= x < right <= 1024 and 0 <= y < bottom <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], elements)
            for step in result["combat"]:
                self.assertEqual([row["id"] for row in step["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(step["world"]["bases"]), 7)
                self.assertEqual(step["world"]["turn"], 1)

    def test_original_odds_choices_and_actual_clean_psi_commit(self):
        for output, attacker in ((self.scout, 2), (self.empath, 64)):
            phases = self.combat_points(output)
            self.assertEqual(list(phases)[:3], ["enemy-spotted", "odds", "proceed-selected"])
            first, second = phases["odds"], phases["proceed-selected"]
            self.assertEqual(first["odds"], second["odds"])
            self.assertEqual((first["selected"], second["selected"]), (0, 1))
            self.assertEqual(first["entries"], ["NO. CALL OFF THE ATTACK.", "YES. PROCEED AS ORDERED."])
            rows = {element["id"]: element for element in first["locations"]["elements"]}
            self.assertEqual(rows["row-0"]["bounds"], [183, 420, 838, 440])
            self.assertEqual(rows["row-1"]["bounds"], [183, 442, 838, 462])
            self.assertEqual(rows["ok"]["bounds"], [183, 472, 838, 492])
            self.assertEqual(rows["odds-quote"]["measurement"], "highlighted-glyph-pixels")
            self.assertEqual(rows["odds-quote"]["label"], f"{first['odds'][0]} TO {first['odds'][1]}")
            events = output["events"]
            fight, = [row for row in events if row["kind"] == "battle-fight"]
            self.assertEqual((fight["turn"], fight["active"], fight["option"], fight["target"]), (1, 1, 1, [20, 68]))
            self.assertEqual(fight["attacker"]["prototype_id"], attacker)
            for row in events:
                if row["kind"] in ("battle-compute", "battle-compute-return"):
                    defender = row["defender"]
                    self.assertEqual((defender["owner"], defender["prototype_id"], defender["x"], defender["y"]),
                                     (2, 8, 20, 68))
        self.assertEqual(self.combat_points(self.scout)["odds"]["odds"], [6, 2])
        self.assertEqual(self.strengths(self.scout), [(633, 448)] * 2)

    def test_plain_scout_wins_and_promotes_under_the_same_original_seed(self):
        result = self.combat_points(self.scout)
        self.assertEqual(list(result)[-4:], ["promotion", "milestone", "gallery", "resolved"])
        report = {row["id"]: row for row in result["promotion"]["locations"]["elements"]}
        self.assertEqual(report["report-2"]["label"], "ACHIEVED GREEN STATUS.")
        self.assertEqual(report["ok"]["bounds"], [182, 422, 840, 442])
        removed, = [row["unit"] for row in self.scout["events"] if row["kind"] == "vehicle-remove"]
        self.assertEqual((removed["owner"], removed["prototype_id"], removed["x"], removed["y"], removed["damage"]),
                         (2, 8, 20, 68, 13))
        resolved = result["resolved"]
        survivor, = [unit for unit in resolved["world"]["units"] if unit["owner"] == 1]
        self.assertEqual((survivor["prototype_id"], survivor["x"], survivor["y"], survivor["damage"],
                          survivor["movement_spent"]), (2, 19, 67, 4, 3))
        self.assertEqual(resolved["unit_morale"][0], {"runtime_id": 0, "value": 2})

    def test_empath_changes_original_odds_strength_and_resolved_damage(self):
        result = self.combat_points(self.empath)
        self.assertEqual(result["odds"]["odds"], [9, 2])
        odds = {row["id"]: row for row in result["odds"]["locations"]["elements"]}
        self.assertEqual(odds["odds-quote"]["bounds"], [452, 313, 494, 325])
        self.assertEqual(self.strengths(self.empath), [(950, 448)] * 2)
        self.assertEqual(list(result)[-4:], ["promotion", "milestone", "gallery", "resolved"])
        report = {row["id"]: row for row in result["promotion"]["locations"]["elements"]}
        self.assertIn("EMPATH SCOUT INFANTRY", report["report-1"]["label"])
        self.assertEqual(report["report-2"]["label"], "NOW ACHIEVED GREEN STATUS.")
        removed = [row["unit"] for row in self.empath["events"] if row["kind"] == "vehicle-remove"]
        plain_removal = [row["unit"] for row in self.scout["events"] if row["kind"] == "vehicle-remove"]
        self.assertEqual(removed, plain_removal)
        resolved = result["resolved"]
        defender, = [unit for unit in resolved["world"]["units"] if unit["owner"] == 1]
        self.assertEqual((defender["prototype_id"], defender["x"], defender["y"], defender["damage"],
                          defender["movement_spent"]), (64, 19, 67, 6, 3))
        self.assertEqual(resolved["unit_morale"][0], {"runtime_id": 0, "value": 2})
        plain = deepcopy(self.combat_points(self.scout)["resolved"]["world"])
        plain["units"][0].update(prototype_id=64, prototype_name="Empath Scout Infantry", damage=6)
        self.assertEqual(resolved["world"], plain)

    @staticmethod
    def combat_points(output):
        return {row["phase"]: row for row in output["combat"]}

    @staticmethod
    def strengths(output):
        return [(row["offense"], row["defense"]) for row in output["events"]
                if row["kind"] == "battle-compute-return" and row["attacker"].get("slot") == 0
                and row["defender"].get("prototype_id") == 8]


if __name__ == "__main__":
    unittest.main()
