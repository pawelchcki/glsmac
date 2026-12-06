"""Input validation and native parity tests for candidate_world_unit.py."""

from copy import deepcopy
from pathlib import Path
import shlex
import sys
import unittest

import candidate_world_unit
import compare
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("cases/world-yields.json", "observations/smacx-gog-2.0-world-yields.json"),
    ("cases/world-terraform.json", "observations/smacx-gog-2.0-world-terraform.json"),
    ("cases/world-design-costs.json", "observations/smacx-gog-2.0-world-design-costs.json"),
    ("cases/world-movement.json", "observations/smacx-gog-2.0-world-movement.json"),
    ("cases/units-facilities-mobility.json", "observations/smacx-gog-2.0-units-facilities-mobility.json"),
    ("cases/units-facilities-repair.json", "observations/smacx-gog-2.0-units-facilities-repair.json"),
)


class WorldUnitCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.mobility_examples = {}
        cls.repair_examples = {}
        cls.sample_cases = []
        cls.sample_expected = {}
        for cases_rel, obs_rel in PRIMARY_SUITES:
            case_rows = compare.read_json(DIRECTORY / cases_rel)["cases"]
            obs_data = compare.read_json(DIRECTORY / obs_rel)
            obs_list = obs_data.get("observations") or obs_data.get("cases") or obs_data.get("results")
            obs_map = {row["id"]: row["output"] for row in obs_list}
            seen_per_alg = {}
            for case in case_rows:
                alg = case["algorithm"]
                cls.examples.setdefault(alg, case["input"])
                if alg == "unit.mobility_capacity_range.v1":
                    q = case["input"]["query"]
                    if q not in cls.mobility_examples:
                        cls.mobility_examples[q] = case["input"]
                        cls.sample_cases.append(case)
                        cls.sample_expected[case["id"]] = obs_map[case["id"]]
                elif alg == "units_facilities.repair.v1":
                    act = case["input"]["action"]
                    if act not in cls.repair_examples:
                        cls.repair_examples[act] = case["input"]
                        cls.sample_cases.append(case)
                        cls.sample_expected[case["id"]] = obs_map[case["id"]]
                else:
                    if seen_per_alg.get(alg, 0) < 3:
                        seen_per_alg[alg] = seen_per_alg.get(alg, 0) + 1
                        cls.sample_cases.append(case)
                        cls.sample_expected[case["id"]] = obs_map[case["id"]]

    def test_all_supported_contracts_present_and_strict_fields(self):
        self.assertEqual(set(self.examples), set(candidate_world_unit.ALGORITHMS))
        all_samples = list(self.examples.items())
        for query, data in self.mobility_examples.items():
            all_samples.append((f"unit.mobility_capacity_range.v1:{query}", data))
        for action, data in self.repair_examples.items():
            all_samples.append((f"units_facilities.repair.v1:{action}", data))

        for label, data in all_samples:
            algorithm = label.split(":", 1)[0]
            with self.subTest(label=label):
                op, values = candidate_world_unit.encode_input(algorithm, data)
                self.assertTrue(op)
                self.assertTrue(all(type(v) is int for v in values))

                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_world_unit.encode_input(algorithm, extra)

                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_world_unit.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, float(value), str(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement):
                            with self.assertRaises(ProtocolError):
                                candidate_world_unit.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true"):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement):
                            with self.assertRaises(ProtocolError):
                                candidate_world_unit.encode_input(algorithm, changed)

    def test_invalid_enums_bounds_parity_and_duplicates_rejected(self):
        invalid = [
            ("world.tile_yields.v1", self.examples["world.tile_yields.v1"], "altitude", 8),
            ("world.tile_yields.v1", self.examples["world.tile_yields.v1"], "surface", "volcano"),
            ("world.tile_yields.v1", self.examples["world.tile_yields.v1"], "bonus", "gold"),
            ("world.tile_yields.v1", self.examples["world.tile_yields.v1"], "landmark", "atlantis"),
            ("world.tile_yields.v1", self.examples["world.tile_yields.v1"], "techs", [6, 6]),
            ("world.former_work_estimate.v1", self.examples["world.former_work_estimate.v1"], "items", ["farm", "farm"]),
            ("world.former_work_estimate.v1", self.examples["world.former_work_estimate.v1"], "items", ["bunker"]),
            ("world.former_work_estimate.v1", self.examples["world.former_work_estimate.v1"], "rule_turns", 0),
            ("world.elevation_fee.v1", self.examples["world.elevation_fee.v1"], "bases", [{"x": 1, "y": 2, "owner": 1, "population": 1}]),
            ("unit.prototype_ability_cost.v1", self.examples["unit.prototype_ability_cost.v1"], "abilities", [
                {"slot": 1, "cost_code": 1, "land_surcharge": False},
                {"slot": 1, "cost_code": 2, "land_surcharge": False},
            ]),
            ("unit.upgrade_energy_quote.v1", self.examples["unit.upgrade_energy_quote.v1"], "faction_id", 0),
            ("unit.upgrade_energy_quote.v1", self.examples["unit.upgrade_energy_quote.v1"], "nano_factory", {"base_id": 0, "owner": 0}),
            ("world.movement_step_cost.v1", self.examples["world.movement_step_cost.v1"], "step", "south"),
            ("world.movement_step_cost.v1", self.examples["world.movement_step_cost.v1"], "road_rate", 0),
            ("unit.mobility_capacity_range.v1", self.mobility_examples["speed"], "abilities", ["slow", "antigrav"]),
            ("unit.mobility_capacity_range.v1", self.mobility_examples["drop"], "width", 5),
            ("unit.mobility_capacity_range.v1", self.mobility_examples["fuel"], "chassis", 4),
            ("unit.mobility_capacity_range.v1", self.mobility_examples["fuel"], "site", "bunker"),
            ("units_facilities.repair.v1", self.repair_examples["repair_phase"], "damage", 10),
            ("units_facilities.repair.v1", self.repair_examples["monolith"], "unit", "crawler"),
        ]
        for algorithm, base_input, key, bad_value in invalid:
            changed = deepcopy(base_input)
            changed[key] = bad_value
            with self.subTest(algorithm=algorithm, key=key, bad_value=bad_value):
                with self.assertRaises(ProtocolError):
                    candidate_world_unit.encode_input(algorithm, changed)

    def test_out_of_scope_contracts_report_unsupported(self):
        cases = [
            {"id": "oos-1", "algorithm": "world.probe_success.v1", "input": {}},
            {"id": "oos-2", "algorithm": "world.base_mind_control_cost.v1", "input": {}},
            {"id": "oos-3", "algorithm": "world.council_votes.v1", "input": {}},
            {"id": "oos-4", "algorithm": "score.endgame_rating.v1", "input": {}},
            {"id": "oos-5", "algorithm": "score.scenario_objective_count.v1", "input": {}},
        ]
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_world_unit.py"), "--target", "native"])
        response = compare.run_probe(command, {"version": 1, "cases": cases})
        self.assertEqual({row["status"] for row in response["results"]}, {"unsupported"})

    def test_native_parity_across_all_supported_contracts(self):
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_world_unit.py"), "--target", "native"])
        response = compare.run_probe(command, {"version": 1, "cases": self.sample_cases})
        by_id = {row["id"]: row for row in response["results"]}
        for case in self.sample_cases:
            row = by_id[case["id"]]
            with self.subTest(case_id=case["id"], algorithm=case["algorithm"]):
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["output"], self.sample_expected[case["id"]])


if __name__ == "__main__":
    unittest.main()
