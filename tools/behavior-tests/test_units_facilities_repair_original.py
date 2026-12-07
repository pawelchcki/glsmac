"""Asset-free checks for the original repair phase and monolith records."""

import unittest

from protocol import ProtocolError
from units_facilities.evidence import EvidenceMixin
from units_facilities.repair_original import ALGORITHM, validate_case


class RepairTests(EvidenceMixin, unittest.TestCase):
    topic = "repair"
    case_count = 1079
    observation_sha256 = "455cb6e0bbf87e246a0ccb56d2189a57f67174d54a0b30cfcbf27eda1de7a685"

    def test_strict_action_specific_inputs(self):
        field = self.suite["cases"][0]["input"]
        monolith = next(r["input"] for r in self.suite["cases"] if r["input"]["action"] == "monolith")
        for values, changes in (
            (field, {"damage": 10}), (field, {"damage": -1}), (field, {"reactor": False}),
            (field, {"unit": {}}), (field, {"facility": "command_center"}),
            (field, {"host": "own"}), (field, {"project": "nano_factory"}),
            (field, {"site": "orbit"}), (field, {"moved": 0}), (field, {"prior_upgrade": True}),
            (monolith, {"facility": "none"}), (monolith, {"multiplayer_active": 1}),
            (monolith, {"damage": True}), (monolith, {"prior_upgrade": "yes"}),
        ):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                validate_case({"algorithm": ALGORITHM, "input": {**values, **changes}})
        with self.assertRaises(ProtocolError):
            validate_case({"algorithm": "unit.other.v1", "input": field})
        with self.assertRaises(ProtocolError):
            validate_case({"algorithm": ALGORITHM, "input": {k: v for k, v in field.items() if k != "sentry"}})

    def test_whole_roster_and_bookkeeping(self):
        rival = dict(owner=2, damage=7, state=4, flags=4096, moves_spent=3, iterations=2, order=1)
        for row in self.suite["cases"]:
            values = row["input"]
            out = self.outputs[row["id"]]
            self.assertEqual(out["rival"], rival, row["id"])
            self.assertLessEqual(out["unit"]["damage"], values["damage"], row["id"])
            self.assertEqual(out["unit"]["owner"], 1)
            if values["action"] == "repair_phase":
                self.assertEqual((out["checkpoint"], out["odp_deployed"]), ("before_message_pump", 0))
                self.assertEqual(tuple(out["unit"][k] for k in ("iterations", "moves_spent", "flags")),
                                 (0, 0, 0), row["id"])
                if values["moved"] or values["unit"].startswith("ogre"):
                    self.assertEqual(out["unit"]["damage"], values["damage"], row["id"])

    def test_sentry_at_field_limit_and_all_live_damage_inputs(self):
        for reactor in range(1, 5):
            for damage in range(10 * reactor):
                for sentry in range(2):
                    self.assertIn(f"field-r{reactor}-d{damage}-s{sentry}", self.outputs)
        for case_id, damage, order in (
            ("field-r1-d9-s1", 8, 1), ("field-r4-d39-s1", 35, 1),
            ("field-r2-d3-s1", 3, 1), ("field-r2-d4-s1", 4, 1),
            ("field-r2-d5-s1", 4, 0), ("field-r2-d6-s1", 4, 0), ("field-r2-d7-s1", 5, 1),
        ):
            unit = self.outputs[case_id]["unit"]
            self.assertEqual((unit["damage"], unit["order"]), (damage, order), case_id)

    def test_terrain_facilities_and_project_ownership(self):
        for case_id, damage in (
            ("site-worms-fungus-f0-m0", 7), ("site-worms-deep_fungus-f0-m0", 8),
            ("site-worms-fungus-f1-m0", 6), ("site-worms-fungus-f1-m1", 9),
            ("site-land-bunker-f0-m0", 7), ("site-air-airbase-f0-m0", 7),
            ("local-land-command_center-base-r4", 0), ("local-land-naval_yard-base-r4", 27),
            ("local-sea-naval_yard-base-r4", 0), ("local-air-aerospace_complex-base-r4", 0),
            ("local-worms-biology_lab-base-r4", 0), ("local-worms-biology_lab-rioting_base-r4", 31),
            ("project-air-cloudbase_academy-own-base", 0), ("project-air-cloudbase_academy-rival-base", 13),
            ("project-land-nano_factory-own-open", 0), ("project-land-nano_factory-rival-open", 15),
            ("project-land-xenoempathy_dome-own-fungus", 13), ("project-land-xenoempathy_dome-rival-fungus", 15),
        ):
            self.assertEqual(self.outputs[case_id]["unit"]["damage"], damage, case_id)

    def test_monolith_decisions(self):
        for case_id, checkpoint, damage in (
            ("site-land-monolith-f0-m0", "before_message_pump", 8),
            ("monolith-land-r1-up0-critical", "before_unit_skip", 0),
            ("monolith-land-r1-up0-fresh", "before_upgrade", 0),
            ("monolith-colony-r1-up0-fresh", "encounter_exit", 0),
            ("monolith-ogre3-r4-up0-critical", "encounter_exit", 39),
            ("monolith-order-land-s1-mp0", "encounter_exit", 7),
            ("monolith-order-land-s1-mp1", "before_unit_skip", 0),
        ):
            out = self.outputs[case_id]
            self.assertEqual((out["checkpoint"], out["unit"]["damage"]), (checkpoint, damage), case_id)
        self.assertEqual(self.outputs["monolith-colony-r1-up0-fresh"]["unit"]["state"], 256)


if __name__ == "__main__":
    unittest.main()
