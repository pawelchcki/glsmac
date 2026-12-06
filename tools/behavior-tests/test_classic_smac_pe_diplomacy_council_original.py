"""Asset-free checks of the Classic Council's visible options, all seven ballots and purchase terms."""
from collections import Counter
import unittest

from classic_smac_events.edition_matrix import records
from generate_classic_smac_pe_diplomacy_council import generate


class ClassicCouncilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.outputs = records("diplomacy-council", "classic")

    def test_fixtures_and_all_voters(self):
        self.assertEqual(self.cases, generate()["cases"])
        self.assertEqual(Counter(c["input"]["mode"] for c in self.cases), {"agenda": 794, "vote": 572, "purchase": 1458})
        for case in self.cases:
            if case["input"]["mode"] == "vote":
                voters = self.outputs[case["id"]]["voters"]
                self.assertEqual([v["slot"] for v in voters], list(range(1, 8)))
                allowed = {*range(1, 8), -3} if case["input"]["proposal"] == 0 else {-1, -2, -3}
                self.assertTrue(all(v["ballot"] in allowed for v in voters), case["id"])

    def test_agenda_with_cooldowns_and_absent_progenitor_objection(self):
        for identity, result in (("interval-2--1-19-20-0", "caller_cooldown"),
                                 ("interval-2--1-20-19-0", "proposal_cooldown"),
                                 ("leadership-1-8-1-4-0", "may_proceed")):
            self.assertEqual(self.outputs[identity], {"listed": [0, 1, 2, 3, 5, 7, 8], "selection_result": result})
        self.assertEqual(self.outputs["all-proposals-disabled"], {"listed": [], "selection_result": "empty_agenda"})

    def test_energy_and_retained_technology_slots(self):
        self.assertEqual(self.outputs["purchase-2-vendetta--1-4"]["decision"], "hostile_relations")
        for credits, price, slots in ((75, 14, [10, 11, 12, -1]), (100, 18, [10, 11, 12, 13])):
            offer = self.outputs[f"purchase-tech-bundle-{credits}-1"]
            self.assertEqual((offer["decision"], offer["energy_quote"], offer["offered_techs"]), ("terms", price, slots))
