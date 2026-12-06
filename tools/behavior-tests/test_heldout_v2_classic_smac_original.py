"""Verify the paired inputs and original checkpoint observations across Classic adapters."""

from collections import defaultdict
from importlib import import_module
import unittest

from compare import iter_differences, read_json, validate_observations
from generate_heldout_v2_classic_smac import FAMILIES
from heldout_stress_v2.common import HARNESS, case_path
from heldout_stress_v2.original import ROUTES


class ClassicPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("classic-smac"))
        record = read_json(HARNESS / "observations/smac-gog-classic-heldout-v2-classic.json")
        outputs = validate_observations(record, suite)
        cls.by_algorithm = defaultdict(list)
        for case in suite["cases"]:
            cls.by_algorithm[case["algorithm"]].append((case["input"], outputs[case["id"]]))

    def test_fixture_validity_and_controlled_contrasts(self):
        self.assertEqual(len(self.by_algorithm), 14)
        modules = set()
        for family, algorithm, _, knob in FAMILIES:
            rows = self.by_algorithm[algorithm]
            with self.subTest(family=family):
                self.assertEqual(len(rows), 120)
                module = import_module(ROUTES["classic-smac"][algorithm])
                modules.add(module.__name__)
                for data, _ in rows:
                    module.validate(algorithm, data)
                observed_change = False
                for (left, before), (right, after) in zip(rows[::2], rows[1::2]):
                    paths = [d["path"] for d in iter_differences(left, right)]
                    expected = "$" + "".join(f"[{k}]" if k.isdigit() else f'["{k}"]' for k in knob.split("."))
                    self.assertEqual(paths, [expected])
                    observed_change |= before != after
                self.assertTrue(observed_change)
        self.assertEqual(len(modules), 14)

    def test_hurry_payment_and_defense_endpoints(self):
        for data, output in self.by_algorithm["economy.base_hurry.v1"]:
            self.assertEqual(output["target_minerals"], output["accumulated_minerals"])
            self.assertEqual(data["credits"] - output["full_cost_energy"], output["energy_credits"])
        rows = self.by_algorithm["combat.tactical_planetary.v1"]
        self.assertTrue(all(v["flechette"] == "absent" for v, _ in rows))
        for (one_left, first), (spent, second) in zip(rows[::2], rows[1::2]):
            self.assertEqual(one_left["used"] + 1, spent["pods"])
            self.assertEqual(spent["used"], spent["pods"])
            self.assertEqual(first["attempts"][0]["source"], "orbital")
            self.assertEqual(second["attempts"][0]["source"], "orbital_sacrifice")
