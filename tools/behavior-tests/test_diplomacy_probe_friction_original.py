"""Asset-free directed treaty, cache, mood and patience witnesses."""

import unittest

from diplomacy_probe import friction_original
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from generate_diplomacy_probe_friction import generate
from protocol import ProtocolError


class FrictionTests(RecordedSuiteChecks, unittest.TestCase):
    adapter = friction_original
    generate = staticmethod(generate)
    count = 1081
    input_hash = "2cae82000ba12f80d5e524c92c1272381dc33a0734057eeaba6386693689e0f1"
    output_hash = "ff3d1c7e87802ea366dfb982976646735c2aaf17328232f1f90f6f0e6ae6212b"
    file_hash = "0df2461eb0bb86db3883d811302af8835f8052c6a30690b55e7ba7c60e55c070"

    def test_ordered_cache_and_relationship_witnesses(self):
        for pair, cached, patience, moods in (
            ("1-7", [40, 19, 20], [-1, 2, 2], [8, 7, 8]),
            ("7-1", [19, 19, 19], [2, 2, 2], [7, 7, 7]),
            ("6-7", [19, 19, 19], [2, 2, 2], [7, 7, 7]),
            ("1-6", [19, 19, 19], [2, 2, 2], [7, 7, 7]),
        ):
            steps = self.outputs[f"change-19-21-cache-{pair}"]["checkpoints"]
            for field, expected in (("friction", [20, 0, 1]), ("cached", cached),
                                    ("mood", moods), ("patience", patience),
                                    ("reverse_patience", [500, 500, 500])):
                self.assertEqual([step[field] for step in steps], expected, (pair, field))

    def test_mood_and_treaty_boundaries(self):
        samples = {-1: 0, 0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 8: 3, 9: 4, 12: 4,
                   13: 5, 15: 5, 16: 6, 17: 6, 18: 7, 19: 7, 20: 8}
        for cached, mood in samples.items():
            step, = self.outputs[f"status-0-cached-{cached}"]["checkpoints"]
            self.assertEqual(step["mood"], mood)
        for mask, expected in ((0, 3), (1, 6), (2, 4), (4, 1), (8, 3), (9, 500), (15, 1)):
            step, = self.outputs[f"status-{mask}-cached-0"]["checkpoints"]
            self.assertEqual(step["patience"], expected, mask)
        for row in self.suite["cases"]:
            steps = self.outputs[row["id"]]["checkpoints"]
            self.assertEqual(len(steps), len(row["input"]["deltas"]))
            self.assertTrue(all(0 <= step["friction"] <= 20 for step in steps))

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        for field, value in (("owner", 0), ("partner", 1), ("friction", 21), ("status", -1),
                             ("reverse_status", 2**32), ("cache_partner", 8), ("cached", False),
                             ("cache_owner", -2), ("extra", 3), ("deltas", []), ("deltas", [0] * 5),
                             ("deltas", [True]), ("deltas", [-129]), ("deltas", 2)):
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                self.adapter.validate_case(dict(case, input=case["input"] | {field: value}))
        for invalid in (dict(case, input={}), dict(case, algorithm="other")):
            with self.assertRaises(ProtocolError):
                self.adapter.validate_case(invalid)
