"""Asset-free regression checks for the Classic dispute, Council and probe cascade."""

from pathlib import Path
import unittest

from classic_smac_chained import diplomacy_original as adapter
from compare import read_json, validate_observations
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent


class DiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-chain-diplomacy.json")
        record = read_json(ROOT / "observations/smac-gog-classic-chain-diplomacy.json")
        cls.outputs = validate_observations(record, cls.suite)

    def test_order_and_bilateral_state_across_each_chain(self):
        order = ["opening_quote", "treaty", "treaty_quote", "atrocity", "friction", "mood",
                 "patience", "patience", *(["vote_weight", "election_eligibility",
                                            "governor_preference"] * 7),
                 "proposal", "probe_morale", "mind_control"]
        self.assertEqual(len(self.outputs), 576)
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                adapter.validate_case(case)
                steps = self.outputs[case["id"]]["checkpoints"]
                self.assertEqual([s["step"] for s in steps], order)
                self.assertEqual([s["owner"] for s in steps[6:8]], [2, 1])
                self.assertEqual([s["faction"] for s in steps[8:-3]],
                                 [slot for slot in range(1, 8) for _ in range(3)])
                for field in ("status", "agenda", "spoke", "combat"):
                    self.assertEqual(steps[3][field], steps[-1][field])
                self.assertEqual(steps[3]["status_to_actor"][1], steps[-1]["status"][1])

    def chain(self, treaty="add_pact", prior=19, repeals=0, population=12, tech=True):
        case_id = f"{treaty}-ordinary-n{prior}-r{repeals}-d6-p8-pop{population}-tech{int(tech)}"
        return self.outputs[case_id]["checkpoints"]

    def test_pact_and_sanctions_feed_later_quotes_and_patience(self):
        pact, treaty = self.chain(), self.chain(treaty="add_treaty")
        self.assertEqual([step["credits"] for step in pact if "credits" in step], [1404, 2808, 5616])
        self.assertEqual([step["credits"] for step in treaty if "credits" in step], [1404, 1404, 2808])
        self.assertEqual([pact[6]["value"], treaty[6]["value"]], [6, 2])
        self.assertEqual([pact[10]["score"], treaty[10]["score"]], [0, -2])

    def test_notice_keys_charter_and_later_menu(self):
        ordinary, escalated, repealed = self.chain(), self.chain(prior=20), self.chain(repeals=1)
        self.assertEqual([ordinary[3][k] for k in ("notice_turns", "sanctions", "notices")],
                         [200, 231, ["ATROCITY"]])
        self.assertEqual(escalated[3]["major_atrocities"], 1)
        self.assertEqual(escalated[3]["notices"], ["MAJORATROCITY1"] * 5)
        self.assertEqual(escalated[3]["status_to_actor"][2:], [0x80000158] * 5)
        self.assertEqual(repealed[3]["sanctions"], 31)
        self.assertEqual(ordinary[-3]["listed"], [0, 1, 2, 3, 5, 7, 8])
        self.assertEqual(repealed[-3]["listed"], [0, 1, 2, 3, 5, 7, 9])
        self.assertEqual((ordinary[-3]["decision"], repealed[-3]["decision"]),
                         ("may_proceed", "no_selection"))

    def test_classic_electorate_and_probe_technology(self):
        large, small = self.chain(), self.chain(population=4)
        self.assertEqual([s["faction"] for s in large if s.get("eligible")], [1, 2])
        self.assertEqual([s["faction"] for s in small if s.get("eligible")], [1, 4])
        self.assertEqual([s["votes"] for s in small if "votes" in s], [7, 4, 5, 6, 3, 4, 1])
        self.assertEqual((large[-2]["effective"], self.chain(tech=False)[-2]["effective"]), (4, 3))
        self.assertEqual(large[-2]["stored"], 2)

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        for changes in ({"event": None}, {"probe_tech": 1}, {"treaty": "unknown"}, {"proposal": 5}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(case | {"input": case["input"] | changes})
