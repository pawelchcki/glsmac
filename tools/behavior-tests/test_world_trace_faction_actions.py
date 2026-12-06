from collections import Counter
import unittest

from generate_world_faction_actions import suite
from protocol import ProtocolError
from world_rules import world_faction_actions_original as adapter
from world_rules.reference_checks import check_cli_rejection, check_record, load_suite


class FactionActionsTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.record, cls.outputs = load_suite("faction-actions")
        cls.samples = {case["algorithm"]: case for case in cls.suite["cases"]}

    def test_pinned_inputs_and_outputs(self):
        check_record(self, self.suite, self.record, suite, adapter,
                     "9d7e3a4c0065580f9a0d886a7661550aa4a1a4da77f5d6994136017dc5d1b221")

    def test_schemas(self):
        self.assertEqual(Counter(c["algorithm"] for c in self.suite["cases"]),
                         {adapter.ODDS: 2520, adapter.COST: 822, adapter.VOTES: 1087,
                          adapter.SCORE_RATING: 288, adapter.SCENARIO_OBJECTIVES: 336})
        keys = {adapter.COST: "energy_quote", adapter.VOTES: "votes",
                adapter.SCORE_RATING: "rating_percent", adapter.SCENARIO_OBJECTIVES: "objective_count"}
        for case in self.suite["cases"]:
            algorithm, output = case["algorithm"], self.outputs[case["id"]]
            if algorithm == adapter.ODDS:
                self.assertEqual(set(output), {"returned", "dialog_odds", "parse_gender", "parse_plural"})
                self.assertRegex(output["dialog_odds"], r"^-?\d+%(, -?\d+%)?$")
                self.assertIs(type(output["returned"]), int)
                self.assertEqual((output["parse_gender"], output["parse_plural"]), (0, 0))
            else:
                key = keys[algorithm]
                self.assertEqual(set(output), {key})
                self.assertIs(type(output[key]), int)
                self.assertGreaterEqual(output[key], -1 if algorithm == adapter.COST else 0)

    def test_observed_probe_and_score_boundaries(self):
        self.assertEqual(self.outputs["odds-0155"], {"returned": 16, "dialog_odds": "33%, 34%",
                                                     "parse_gender": 0, "parse_plural": 0})
        self.assertEqual(self.outputs["odds-0000"]["returned"], -1)
        self.assertEqual(self.outputs["odds-0000"]["dialog_odds"], "100%")
        self.assertEqual(self.outputs["odds-0300"]["dialog_odds"], "0%, -33%")
        for key, prefix, quotes in (
                ("energy_quote", "quote-", (("2520", 225), ("2532", 300), ("2544", 375), ("2580", -1))),
                ("votes", "", (("no-bases-3342", 0), ("ballot-3349", 3), ("ballot-3377", 6))),
                ("rating_percent", "score-", (("d0-r0-p26", 0), ("d0-r0-p27", 1),
                                               ("d5-r0-p160", 15), ("d5-r1-p160", 16))),
                ("objective_count", "objective-mixed-p127-e37-", (("a1-b0-p0-e0", 2),
                                                                 ("a1-b1-p1-e1", 171), ("a0-b1-p1-e1", 0)))):
            for suffix, value in quotes:
                self.assertEqual(self.outputs[prefix + suffix], {key: value})

    def test_rejects_bad_inputs(self):
        for algorithm, key, value in (
                (adapter.ODDS, "target_faction", 0), (adapter.ODDS, "morale", True),
                (adapter.ODDS, "base", []), (adapter.ODDS, "enhanced", 1),
                (adapter.COST, "facilities", ["creche", "creche"]),
                (adapter.COST, "garrison", "rival_stack"), (adapter.COST, "energy", -1),
                (adapter.VOTES, "guild_base", 12), (adapter.VOTES, "bases", [dict(owner=8, population=1)]),
                (adapter.VOTES, "extra", None), (adapter.SCORE_RATING, "score_points", -1),
                (adapter.SCENARIO_OBJECTIVES, "vehicles", [dict(owner=1, objective=1)]),
                (adapter.SCENARIO_OBJECTIVES, "bases", [dict(owner=1, objective=False, population=128)])):
            sample = self.samples[algorithm]
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(sample, input=dict(sample["input"], **{key: value})))

    def test_executable_and_algorithm_rejection(self):
        check_cli_rejection(self, adapter.__name__, self.samples[adapter.ODDS])
