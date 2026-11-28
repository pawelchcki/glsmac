from pathlib import Path
import unittest

from compare import read_json, validate_observations
from diplomacy_original import ALGORITHM, validate_case
from original import EXECUTABLE_SHA256
from protocol import ProtocolError


DIRECTORY = Path(__file__).with_name("diplomacy")


class DiplomacyReferenceTests(unittest.TestCase):
    def test_relationship_record_contains_every_declared_action(self):
        suite = read_json(DIRECTORY / "relationship-flags-cases.json")
        record = read_json(DIRECTORY / "smacx-gog-2.0-relationship-flags.json")
        outputs = validate_observations(record, suite)
        self.assertEqual(record["reference"]["contract"], ALGORITHM)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["repeat"], 2)
        self.assertEqual(len(outputs), 4)
        for case in suite["cases"]:
            actions = validate_case(case)["actions"]
            checkpoints = outputs[case["id"]]["checkpoints"]
            self.assertEqual(len(actions), len(checkpoints))
            for step, (action, point) in enumerate(zip(actions, checkpoints, strict=True), start=1):
                with self.subTest(case=case["id"], step=step):
                    self.assertEqual(point["step"], step)
                    if action["kind"] == "query":
                        self.assertEqual(set(point), {"step", "changed_relationships", "matched_mask"})
                        self.assertEqual(point["changed_relationships"], [])
                        self.assertTrue(0 <= point["matched_mask"] <= 0xFFFFFFFF)
                    else:
                        self.assertEqual(set(point), {"step", "changed_relationships"})
                        changes = point["changed_relationships"]
                        self.assertLessEqual(len(changes), 1)
                        for change in changes:
                            self.assertEqual(set(change), {"from", "to", "status", "native_counter"})
                            self.assertEqual((change["from"], change["to"]), (action["from"], action["to"]))
                            self.assertTrue(0 <= change["status"] <= 0xFFFFFFFF)
                            self.assertTrue(-(2**31) <= change["native_counter"] < 2**31)

    def test_fixture_rejects_ambiguous_or_out_of_scope_actions(self):
        action = {"kind": "set", "from": 1, "to": 7, "mask": 8, "enabled": True}
        for invalid in (dict(action, **{"to": 1}), dict(action, mask=-1),
                        dict(action, enabled=1), dict(action, kind="other")):
            with self.subTest(invalid=invalid), self.assertRaises(ProtocolError):
                validate_case({"algorithm": ALGORITHM, "input": {"initial": [], "actions": [invalid]}})
