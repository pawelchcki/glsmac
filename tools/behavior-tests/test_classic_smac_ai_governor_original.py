"""Check the frozen governor assignments and seven-way specialist competitions."""

from copy import deepcopy
from pathlib import Path
import unittest

from classic_smac_ai import governor_original as gov
from compare import read_json, validate_observations
from generate_classic_smac_ai_governor import generate
from protocol import ProtocolError, fingerprint

ROOT = Path(__file__).resolve().parent


class GovernorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ai-governor.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ai-governor.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_published_grid_and_observations(self):
        self.assertEqual(self.suite, generate())
        for case in self.suite["cases"]:
            gov.validate_case(case)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "cd35e4374e5d632bf9cb73d4c112ec8d137d06b9b72ec665b72f8ea782e807ba")
        self.assertEqual(self.record["reference"]["entries"], {k: hex(v) for k, v in gov.ENTRIES.items()})

    def test_specialist_threshold_tie_and_tech_ownership(self):
        for suffix, slot in (("4-1-3", 1), ("5-1-3", 2), ("5-0-3", 1),
                             ("5-1-1", 1), ("5-1-2", 2), ("5-1-0", 0)):
            self.assertEqual(self.outputs["specialist-1-2-" + suffix], {"slot": slot})

    def test_worker_allocations_balance_and_priorities_select_different_tiles(self):
        for case in self.suite["cases"]:
            if case["algorithm"] == gov.WORKERS:
                out = self.outputs[case["id"]]
                tiles = list(map(tuple, out["worked_tiles"]))
                self.assertIn((12, 8), tiles)
                self.assertEqual(out["worked_mask"].bit_count(), len(set(tiles)))
                self.assertEqual(out["specialist_count"], len(out["specialist_slots"]))
                self.assertEqual(len(tiles) + out["specialist_count"], 1 + case["input"]["population"])
        for mode, tile, intake in (("discover", [14, 8], [3, 2, 4]), ("conquer", [12, 6], [3, 3, 2])):
            out = self.outputs[f"workers-control-{mode}-1-2-0-0"]
            self.assertEqual(out["worked_tiles"], [[12, 8], tile])
            self.assertEqual(out["intake"], intake)
        self.assertEqual(self.outputs["workers-explore-0-3-5"]["specialist_slots"], [0, 0])

    def test_rejects_bad_rosters_and_unavailable_workers(self):
        for algo, patch in ((gov.SPECIALIST, {"known_mask": True}), (gov.SPECIALIST, {"specialists": []}),
                            (gov.WORKERS, {"population": 1, "doctors": 2}), (gov.WORKERS, {"mode": "unknown"})):
            case = deepcopy(next(c for c in self.suite["cases"] if c["algorithm"] == algo))
            case["input"].update(patch)
            with self.assertRaises(ProtocolError):
                gov.validate_case(case)
