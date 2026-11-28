from pathlib import Path
import unittest

from combat_original import ALGORITHM, validate_case
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from protocol import ProtocolError


DIRECTORY = Path(__file__).with_name("combat")


class CombatReferenceTests(unittest.TestCase):
    def test_repeat_record_contains_both_directions_and_morale_slots(self):
        suite = read_json(DIRECTORY / "basic-strengths-cases.json")
        record = read_json(DIRECTORY / "smacx-gog-2.0-basic-strengths.json")
        outputs = validate_observations(record, suite)
        self.assertEqual(record["reference"]["contract"], ALGORITHM)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["repeat"], 2)
        self.assertEqual(len(outputs), 6)
        sequence = (("offense", 0, 1), ("defense", 1, 0), ("offense", 1, 0), ("defense", 0, 1))
        for case in suite["cases"]:
            validate_case(case)
            observed_slots = [-1, -1]
            for point, action in zip(outputs[case["id"]]["checkpoints"], sequence, strict=True):
                with self.subTest(case=case["id"], action=action):
                    self.assertEqual(set(point), {"kind", "actor", "other", "strength", "morale_output"})
                    self.assertEqual((point["kind"], point["actor"], point["other"]), action)
                    self.assertIs(type(point["strength"]), int)
                    self.assertGreater(point["strength"], 0)
                    self.assertEqual(len(point["morale_output"]), 2)
                    index = int(action[0] == "defense")
                    value = point["morale_output"][index]
                    self.assertIs(type(value), int)
                    self.assertIn(value, range(7))
                    self.assertEqual(point["morale_output"][1 - index], observed_slots[1 - index])
                    observed_slots[index] = value

    def test_fixture_rejects_ambiguous_or_unsupported_combatants(self):
        unit = {
            "owner": 2, "weapon_offense": 1, "armor_defense": 1, "unit_morale": 2,
            "social_morale": 0, "faction_morale": 0, "damage": 0, "abilities": [],
        }
        for invalid in (
            dict(unit, owner=2), dict(unit, owner=0), dict(unit, owner=7, weapon_offense=-1),
            dict(unit, owner=7, unit_morale=True), dict(unit, owner=7, abilities=["unknown"]),
            dict(unit, owner=7, abilities=["soporific_gas", "soporific_gas"]),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ProtocolError):
                validate_case({"algorithm": ALGORITHM, "input": {"units": [unit, invalid]}})
