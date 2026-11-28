"""Check the frozen original Workshop upgrade trace without optional runtimes."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_upgrade_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-upgrade.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-upgrade.json"


class WorkshopUpgradeTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(evidence, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def test_fixture_and_checkpoint_set(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(len(self.points), 23)
        initial = self.points["initial"]
        self.assertEqual(initial["world"]["players"][0]["owned_tech_ids"], [1, 3])
        self.assertEqual(initial["energy"]["1"], 111)
        self.assertEqual(set(initial["energy"]), set(map(str, range(1, 8))))

    def test_source_is_authored_and_really_built(self):
        initial = self.points["initial"]
        self.assertNotIn(contract.OLD_SLOT, {row["slot"] for row in initial["designs"]})
        applied = self.points["apply-source-design"]
        source, = [row for row in applied["designs"] if row["slot"] == contract.OLD_SLOT]
        target, = [row for row in applied["designs"] if row["slot"] == contract.NEW_SLOT]
        self.assertEqual((source["name"], source["weapon_id"], source["armor_id"]), ("Laser Infantry", 1, 0))
        self.assertEqual((target["name"], target["weapon_id"], target["armor_id"]), ("Laser Squad", 1, 1))
        self.assertTrue(source["prototyped"])
        self.assertTrue(target["prototyped"])
        queued = self.points["confirm-production"]
        self.assertEqual(queued["human_base"]["project_id"], contract.OLD_SLOT)
        self.assertEqual(queued["render"]["turn_estimate_label"], "TURNS: 3")
        self.assertFalse(any(row["prototype_id"] == contract.OLD_SLOT for row in queued["world"]["units"]))
        built = self.points["advance-turn-2104"]
        unit, = [row for row in built["world"]["units"] if row["prototype_id"] == contract.OLD_SLOT]
        self.assertEqual((unit["runtime_id"], unit["owner"], unit["home_base_id"]), (7, 1, 0))
        self.assertEqual(built["render"]["selected_unit"], "LASER INFANTRY")

    def test_cancel_preserves_world_and_reopening_resets_highlight(self):
        first = self.points["request-upgrade"]
        quote = first["render"]
        self.assertEqual((quote["cost_energy"], quote["available_energy"], quote["selected"]), (40, 114, 0))
        self.assertIn("LASER INFANTRY (2-1-1)", quote["lines"][0])
        self.assertIn("LASER SQUAD (2-2-1)", quote["lines"][1])
        self.assertEqual(quote, self.points["reopen-quote"]["render"])
        self.assertEqual(self.points["highlight-confirm"]["render"], {**quote, "selected": 1})
        canceled = self.points["cancel-default"]
        for field in ("world", "human_base", "energy", "designs", "draft"):
            with self.subTest(field=field):
                self.assertEqual(canceled[field], first[field])

    def test_confirm_charges_quote_and_upgrades_unit_and_current_production(self):
        before = self.points["highlight-confirm"]
        after = self.points["confirm-upgrade"]
        old, = [unit for unit in before["world"]["units"] if unit["runtime_id"] == contract.BIRTH_INDEX]
        new, = [unit for unit in after["world"]["units"] if unit["runtime_id"] == contract.BIRTH_INDEX]
        self.assertEqual(new, {**old, "prototype_id": contract.NEW_SLOT, "prototype_name": "Laser Squad"})
        self.assertEqual(after["energy"], {**before["energy"], "1": 74})
        self.assertEqual(before["energy"]["1"] - after["energy"]["1"], before["render"]["cost_energy"])
        self.assertEqual(after["human_base"], {**before["human_base"], "project_id": contract.NEW_SLOT})
        self.assertEqual(after["designs"], [row for row in before["designs"] if row["slot"] != contract.OLD_SLOT])
        self.assertEqual(after["draft"]["slot"], contract.NEW_SLOT)
        returned = self.points["return-to-map"]
        self.assertEqual(returned["render"]["selected_unit"], "LASER SQUAD")
        self.assertEqual(returned["map_selection"], {"mode": 1, "unit_runtime_id": contract.BIRTH_INDEX})

    def test_missing_confirm_highlight_fails(self):
        invalid = deepcopy(self.output)
        point = next(row for row in invalid["trace"] if row["action"] == "highlight-confirm")
        point["render"]["selected"] = 0
        with self.assertRaises(ProtocolError):
            contract.validate_output(invalid)


if __name__ == "__main__":
    unittest.main()
