"""Asset-free regression checks for the Classic defender selector."""
from collections import Counter
from pathlib import Path
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_combat import defender_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_ct_defender import suite
from protocol import ProtocolError

HERE = Path(__file__).resolve().parent


class ClassicDefenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/classic-smac-ct-defender.json")
        cls.record = read_json(HERE / "observations/smac-gog-classic-ct-defender.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_full_archive(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(len(self.outputs), 1345)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["functions"][0]["address"], hex(adapter.BEST[1]))
        self.assertEqual(ref["engine_version"], "2.1.4")

    def test_ordered_visits(self):
        visited = skipped = 0
        selected = Counter()
        for case in self.suite["cases"]:
            values = case["input"]
            adapter.validate(case["algorithm"], values)
            out = self.outputs[case["id"]]
            self.assertEqual([v["vehicle"] for v in out["visits"]], values["chain"])
            self.assertIn(out["selected"], values["chain"])
            selected[out["selected"]] += 1
            for visit in out["visits"]:
                visited += 1
                if visit["strengths"] is None:
                    self.assertIsNone(visit["leader"])
                    self.assertIsNone(visit["score"])
                    skipped += 1
                else:
                    self.assertIn(visit["leader"], values["chain"])
                    self.assertEqual(len(visit["strengths"]), 2)
                    self.assertIs(type(visit["score"]), int)
        self.assertEqual((visited, skipped), (2856, 94))
        self.assertEqual(selected, {1: 649, 2: 626, 3: 70})

    def test_health_and_stack_order_witnesses(self):
        for case, leaders in (("ties-0002", [1, 2]), ("damage-0086", [1, 1])):
            visits = self.outputs[case]["visits"]
            self.assertEqual([v["strengths"] for v in visits], [[1024, 1024], [1024, 1024]])
            self.assertEqual([v["leader"] for v in visits], leaders)
        skipped = self.outputs["mixed-0949"]["visits"][0]
        self.assertEqual(skipped, dict(vehicle=2, strengths=None, score=None, leader=None))

    def test_reject_disconnected_chains(self):
        case = self.suite["cases"][0]
        for chain in ([], [False], [1, 1], [2]):
            with self.subTest(chain=chain), self.assertRaises(ProtocolError):
                adapter.validate(case["algorithm"], case["input"] | {"chain": chain})
