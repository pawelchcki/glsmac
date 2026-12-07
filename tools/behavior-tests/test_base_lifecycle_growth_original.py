"""Asset-free witnesses for growth, riot, Golden Age, pod and Stockpile Energy branches."""

from collections import Counter
import unittest

from base_lifecycle import growth_original as adapter
from generate_base_lifecycle_growth import suite
from protocol import ProtocolError
from test_base_lifecycle_catalog_original import check_matrix, load_evidence


class GrowthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.record, cls.out = load_evidence("growth")

    def test_inputs_provenance_and_full_record(self):
        check_matrix(self, "growth", adapter, suite,
                     "45c92f3a7ce0c69a7520482ff1f16b3566ac85f5cc2498ab71aa708adebb455e",
                     "2b271a4a90b82a599f275d47ed11edb34d829a1e1dfb9e61dfb7adae671b640e")
        self.assertEqual(Counter(c["input"]["operation"] for c in self.suite["cases"]),
                         dict(growth=1690, happiness=856, stockpile=300, colony=384))
        self.assertEqual(set(e["event"] for o in self.out.values() for e in o.get("events", [])),
                         set(adapter.GROWTH_EVENTS.values()))

    def test_paid_growth_observes_recalculation_and_rollover(self):
        before, at, above = (self.out[f"storage-3-0-2-{stock}"] for stock in (39, 40, 41))
        self.assertEqual((before["population"], before["storage"], before["threshold"]), (3, 41, 40))
        for output in (at, above):
            self.assertEqual(output["events"], [dict(event="growth_recalculation", population=4, storage=0)])
            self.assertEqual((output["population"], output["final_surplus"], output["storage"]), (4, -6, -7))
        limited = self.out["hab-7-0-0-0-1024"]
        self.assertEqual(limited["events"], [dict(event="hab_limit_notice", population=7, storage=40)])
        self.assertEqual((limited["storage"], limited["popup_requests"]), (42, ["POPULATIONLIMIT"]))

    def test_boom_nutrients_rating_and_project_host(self):
        for label in ("boom-6-0-0-unbuilt-2", "boom-2-1-1-unbuilt-2", "boom--3-0-0-own-2"):
            output = self.out[label]
            self.assertEqual(output["events"], [dict(event="boom_recalculation", population=5, storage=7)])
            self.assertEqual(output["storage"], 7)
        for label in ("boom-6-0-0-unbuilt-1", "boom-5-0-0-unbuilt-2", "boom--3-0-0-rival-2"):
            self.assertEqual((self.out[label]["population"], self.out[label]["events"]), (4, []))

    def test_starvation_and_objective_survival(self):
        ordinary, objective = (self.out[f"food-1--1-{flag}-0"] for flag in (0, 1))
        self.assertEqual((ordinary["population"], ordinary["threshold"], ordinary["checkpoint"]),
                         (0, None, "base_removal"))
        self.assertEqual((objective["population"], objective["storage"], objective["checkpoint"]),
                         (1, -2, "returned"))
        self.assertEqual(ordinary["popup_requests"], ["STARVE"])
        self.assertEqual(ordinary["popup_requests"], objective["popup_requests"])

    def test_age_riot_ties_and_suppression(self):
        for case, age, popup in (("mood-2-2-0-0", False, []), ("mood-3-2-0-0", True, ["GOLDENAGE"]),
                                 ("mood-3-2-0-1", True, []), ("mood-3-1-0-1", False, ["GOLDENAGEOVER"])):
            self.assertEqual((self.out[case]["golden_age"], self.out[case]["popup_requests"]), (age, popup))
        for label, riot in (("2-0-0-unbuilt", False), ("3-0-0-unbuilt", True),
                            ("3-0-0-rival", True), ("3-0-0-own", False), ("3-0-1-unbuilt", False)):
            self.assertEqual(self.out["pacify-" + label]["riot_handler_entered"], riot)
            self.assertEqual(self.out["pacify-" + label]["drone_riot"], riot)

    def test_stockpile_checks_prior_item_and_ownership(self):
        for label, total in (("3-1-1-unbuilt", 19), ("3-1-1-own", 20), ("3-1-1-rival", 19),
                             ("3-0-1-own", 17), ("3-1-0-own", 17), ("0-1-1-own", 17),
                             ("-2-1-1-own", 17), ("4-1-1-unbuilt", 19)):
            self.assertEqual(self.out["stockpile-" + label], {"economy": total})

    def test_pod_debit_last_citizen_difficulty_and_objectives(self):
        for label, population, storage, removal in (("1-1--1-0-1", 1, 0, False),
                ("1-2--1-0-1", 0, 0, True), ("1-5--1-1-1", 1, 0, False),
                ("2-0-57-1-1", 1, 57, False), ("2-0--1-0-0", 2, -1, False)):
            self.assertEqual(self.out["pod-" + label], dict(population=population, storage=storage,
                                                           base_removal_requested=removal))

    def test_contract_rejects_malformed_or_ambiguous_inputs(self):
        checks = {"growth": [{"creche": 1}, {"cloning_vats": None}, {"nutrient_storage": 2.5}],
                  "happiness": [{"talents": 127}, {"staple_turns": True}, {"extra_field": 0}],
                  "stockpile": [{"prior_economy": -1}, {"queued": 0}, {"energy_grid": 1}],
                  "colony": [{"difficulty": 6}, {"population": 0}, {"operation": "other"}]}
        for op, changes in checks.items():
            case = next(c for c in self.suite["cases"] if c["input"]["operation"] == op)
            for fields in changes:
                with self.subTest(op=op, fields=fields), self.assertRaises(ProtocolError):
                    adapter.validate_case(case | {"input": case["input"] | fields})
            self.assertRaises(ProtocolError, adapter.validate_case, case | {"algorithm": "other.v1"})
