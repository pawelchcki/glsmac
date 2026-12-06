"""Asset-free checks on combat corners and the state the original returned."""

import unittest
from collections import defaultdict

from compare import read_json, validate_observations
from generate_heldout_stress_combat import artillery, intercept, morale, psi, terrain
from heldout_stress.common import HARNESS, case_path


class CombatCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("combat"))
        record = read_json(HARNESS / "observations/smacx-gog-2.0-heldout-stress-combat.json")
        outputs = validate_observations(record, suite)
        cls.rows = defaultdict(list)
        for case in suite["cases"]:
            cls.rows[case["algorithm"]].append((case, outputs[case["id"]]))

    def inputs(self, adapter):
        return [case["input"] for case, _ in self.rows[adapter.ALGORITHM]]

    def test_adapter_inputs_and_balanced_coverage(self):
        for adapter in (artillery, intercept, morale, psi, terrain):
            cases = self.rows[adapter.ALGORITHM]
            self.assertEqual(len(cases), 320)
            for case, _ in cases:
                adapter.validate_case(case)

    def test_artillery_terrain_and_strengths(self):
        shots = self.inputs(artillery)
        self.assertEqual({s["mode"] for s in shots}, {"duel", "bombardment"})
        self.assertEqual({s["sensor"] for s in shots}, {"none", "target", "distant", "near"})
        for field in ("altitude_percent", "land_guns_percent", "sensor_percent"):
            self.assertTrue({0, 1, 99, 100} <= {s[field] for s in shots})
        for role in ("attacker", "defender"):
            self.assertEqual({s[role]["altitude"] for s in shots}, set(range(8)))
            self.assertTrue({1, 24} <= {s[role]["weapon"] for s in shots})
        rows = self.rows[terrain.ALGORITHM]
        self.assertEqual({c["input"]["attacker"] for c, _ in rows},
                         {*terrain.PROFILES, "none", "wild_worms"})
        self.assertEqual({out["factor_half_units"] for _, out in rows}, {2, 3, 4})
        self.assertEqual({out["terrain_label"] for _, out in rows},
                         {"unchanged", "rocky", "forest", "fungus"})

    def test_dispatch_and_lifecycle_boundaries(self):
        rows = self.rows[intercept.ALGORITHM]
        self.assertEqual({out["dispatched"] for _, out in rows}, {0, 1})
        units = [u for c, _ in rows for u in c["input"]["units"]]
        for reactor in range(1, 5):
            self.assertTrue({0, 10 * reactor - 1} <= {u["damage"] for u in units
                                                      if u["reactor"] == reactor})
        self.assertTrue({0, intercept.STATE_MASK} <= {u["state"] for u in units})
        for case, out in rows:
            self.assertEqual(len(case["input"]["units"]), len(out["units"]))
        bases = self.inputs(morale)
        self.assertEqual({s["pending_morale"] for s in bases}, set(range(-4, 5)))
        self.assertTrue({-50, 50} <= {s["faction_psi"] for s in bases})
        for project in morale.PROJECT_SLOTS:
            self.assertEqual({s["projects"].get(project) for s in bases}, {None, "own", "rival"})
        scores = self.inputs(psi)
        self.assertTrue({-100, -99, 99, 100} <= {s["faction_psi_percent"] for s in scores})
        for key in ("enemy_best_weapon", "enemy_best_armor"):
            self.assertTrue({0, 1, 98, 99} <= {s[key] for s in scores})
        self.assertTrue({(1, 8), (8, 1)} <= {(s["land_psi_offense"], s["land_psi_defense"])
                                              for s in scores})
