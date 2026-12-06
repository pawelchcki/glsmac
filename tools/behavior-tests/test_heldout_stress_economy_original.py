"""Asset-free checks on the economy input boundaries and observed ledgers."""

from collections import defaultdict
import unittest

from compare import read_json, validate_observations
from generate_heldout_stress_economy import ecology, energy, garrison, hurry, social
from heldout_stress.common import HARNESS, case_path


class EconomyCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("economy"))
        record = read_json(HARNESS / "observations/smacx-gog-2.0-heldout-stress-economy.json")
        outputs = validate_observations(record, suite)
        cls.rows = defaultdict(list)
        for case in suite["cases"]:
            cls.rows[case["algorithm"]].append((case["input"], outputs[case["id"]]))

    def test_adapter_inputs_and_balanced_coverage(self):
        validators = {hurry.ALGORITHM: hurry.validate, energy.ALGORITHM: energy.validate_input,
                      ecology.ALGORITHM: ecology.validate_input, garrison.ALGORITHM: garrison.validate_input}
        for algo in (*validators, social.ALGORITHM):
            rows = self.rows[algo]
            self.assertEqual(len(rows), 320)
            for data, _ in rows:
                if algo == social.ALGORITHM:
                    social.validate({"algorithm": algo, "input": data})
                else:
                    validators[algo](data)

    def test_hurry_and_upheaval_edges(self):
        rows = self.rows[hurry.ALGORITHM]
        expected = {"item": hurry.ITEMS, "industry": range(-8, 9), "map_size_level": range(5),
                    "difficulty": range(6), "payment": (None, 0, 1, "full")}
        for field, values in expected.items():
            self.assertEqual({s[field] for s, _ in rows}, set(values))
        for field, lo, hi in (("cost_rows", 1, 32), ("faction_hurry_percent", 10, 300),
                              ("credits", 0, 1000000), ("early_threshold", 0, 40)):
            self.assertTrue({lo, hi} <= {s[field] for s, _ in rows})
        self.assertTrue(any(o["target_minerals"] == s["minerals"] for s, o in rows))
        self.assertTrue(any(o["partial_hurry_flag"] for _, o in rows))
        proposals = self.rows[social.ALGORITHM]
        self.assertEqual({s["faction"] for s, _ in proposals}, set(sum(social.ROSTERS, ())))
        self.assertEqual({sum(a != b for a, b in zip(s["current"], s["proposed"]))
                          for s, _ in proposals}, set(range(5)))
        self.assertEqual({(s["difficulty"], s["human"]) for s, _ in proposals},
                         {(d, human) for d in range(6) for human in (False, True)})

    def test_energy_and_ecology_boundaries(self):
        rows = self.rows[energy.ALGORITHM]
        for field, low, high in (("width", 16, 256), ("efficiency", -6, 8),
                                 ("intake", 0, 12000), ("convoy_in", 0, 128),
                                 ("convoy_out", 0, 128), ("psych_tenths", 0, 10),
                                 ("labs_tenths", 0, 10)):
            self.assertTrue({low, high} <= {s[field] for s, _ in rows}, field)
        self.assertTrue(any(o["surplus"] < 0 for _, o in rows))
        self.assertTrue(any(o["with_facilities"] != o["allocation"] for _, o in rows))
        self.assertTrue(any(o["final"] != o["with_facilities"] for _, o in rows))
        rows = self.rows[ecology.ALGORITHM]
        for field, bounds in ecology.LIMITS.items():
            self.assertTrue(set(bounds) <= {s[field] for s, _ in rows}, field)
        self.assertTrue({0, 1, 21} <= {len(s["tiles"]) for s, _ in rows})
        self.assertTrue(any(o["final_mineral_surplus"] < 0 for _, o in rows))
        self.assertTrue(any(o["eco_damage"] > 0 for _, o in rows))

    def test_garrison_lengths_and_psych_state(self):
        rows = self.rows[garrison.ALGORITHM]
        self.assertEqual({len(s["units"]) for s, _ in rows}, set(range(17)))
        for key, bounds in garrison.LIMITS.items():
            self.assertTrue(set(bounds) <= {s[key] for s, _ in rows}, key)
        for s, out in rows:
            self.assertEqual(len(s["units"]), len(out["vehicle_state_flags"]))
            self.assertEqual(len(out["psych_rows"]), 5)
            self.assertEqual(out["psych_rows"][-1], out["final"])
        self.assertTrue(any(o["charged_units"] and o["upkeep_minerals"] for _, o in rows))
