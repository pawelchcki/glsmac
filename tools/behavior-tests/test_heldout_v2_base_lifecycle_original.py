"""Asset-free checks on the held-out city, trade and upkeep state changes."""

from collections import defaultdict
import unittest

from base_lifecycle import capture_original as capture, commerce_original as commerce
from base_lifecycle import growth_original as growth, satellites_original as satellites
from base_lifecycle import specialists_original as specialists
from compare import read_json, validate_observations
from heldout_stress_v2.common import HARNESS, case_path


class HeldoutBaseLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("base-lifecycle"))
        record = read_json(HARNESS / "observations/smacx-gog-2.0-heldout-v2-base-lifecycle.json")
        outputs = validate_observations(record, suite)
        cls.groups = defaultdict(list)
        for case in suite["cases"]:
            key = case["algorithm"], case["input"].get("operation")
            cls.groups[key].append((case, outputs[case["id"]]))

    def test_input_strata_and_adapter_validation(self):
        validators = {satellites.ALGORITHM: satellites.validate_case, commerce.ALGORITHM: commerce.validate_case,
                      capture.ALGORITHM: capture.validate_case, growth.ALGORITHM: growth.validate_case,
                      specialists.ALGORITHM: lambda case: specialists.validate_input(case["input"])}
        expected = {(algorithm, None): 240 for algorithm in validators if algorithm != growth.ALGORITHM}
        expected.update({(growth.ALGORITHM, operation): 160 for operation in ("growth", "colony", "stockpile", "happiness")})
        self.assertEqual({key: len(rows) for key, rows in self.groups.items()}, expected)
        for (algorithm, _), pairs in self.groups.items():
            for case, _ in pairs:
                validators[algorithm](case)

    def test_orbital_resource_caps_and_specialist_slots(self):
        orbits = self.groups[satellites.ALGORITHM, None]
        self.assertTrue(any(len({o["energy"], o["mineral"], o["nutrient"]}) == 3 for _, o in orbits))
        for case, out in orbits:
            self.assertEqual(out["fourth_intake_row"], 0)
            for resource in ("nutrient", "mineral", "energy"):
                self.assertLessEqual(out[resource], case["input"]["population"])
        assignments = self.groups[specialists.ALGORITHM, None]
        self.assertTrue(any(c["input"]["overflow"] > 0 for c, _ in assignments))
        self.assertTrue(any(c["input"]["jobs"] != o["assigned_jobs"] for c, o in assignments))
        for case, out in assignments:
            self.assertEqual(len(out["assigned_jobs"]), len(case["input"]["jobs"]))
            self.assertEqual(len(out["psych_rows"]), 5)

    def test_ranked_peers_and_post_capture_roster(self):
        trade = self.groups[commerce.ALGORITHM, None]
        self.assertEqual({o["current_rank"] for _, o in trade}, {0, 1, 2})
        self.assertTrue(any(o["export_energy"] != o["import_energy"] for _, o in trade))
        self.assertTrue(any(row["base"] == -1 for _, o in trade for row in o["partner_lookups"]))
        for case, out in trade:
            for row in out["partner_lookups"]:
                if row["base"] >= 0:
                    self.assertEqual(case["input"]["bases"][row["base"]][0], row["faction"])
        captures = self.groups[capture.ALGORITHM, None]
        self.assertEqual({o["acquisition"]["selected"] for _, o in captures if o["acquisition"]}, {77, 9999})
        self.assertEqual({o["genome_project_base"] for _, o in captures}, {-2, -1, 0})
        for _, out in captures:
            for owner, field in ((1, "captor_bases"), (2, "defender_bases")):
                self.assertEqual(sum(b["owner"] == owner for b in out["bases"]), out[field])

    def test_upkeep_transition_witnesses(self):
        growths = self.groups[growth.ALGORITHM, "growth"]
        events = {e["event"] for _, o in growths for e in o["events"]}
        self.assertTrue({"starvation_loss", "hab_limit_notice", "growth_recalculation", "boom_recalculation"} <= events)
        moods = self.groups[growth.ALGORITHM, "happiness"]
        self.assertTrue(any(o["riot_handler_entered"] for _, o in moods))
        messages = {message for _, o in moods for message in o["popup_requests"]}
        self.assertTrue({"GOLDENAGE", "GOLDENAGEOVER", "DRONERIOTSOVER"} <= messages)
        credits = self.groups[growth.ALGORITHM, "stockpile"]
        self.assertTrue(any(o["economy"] > c["input"]["prior_economy"] for c, o in credits))
        pods = self.groups[growth.ALGORITHM, "colony"]
        self.assertTrue(any(o["population"] < c["input"]["population"] for c, o in pods))
        self.assertTrue(any(o["population"] == c["input"]["population"] for c, o in pods))


if __name__ == "__main__":
    unittest.main()
