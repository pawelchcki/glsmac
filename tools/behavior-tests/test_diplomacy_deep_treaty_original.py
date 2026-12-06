"""Asset-free checks for bilateral transitions, surrender evaluations and commlink notices."""

from collections import Counter
import unittest

from diplomacy_deep import treaty_original
from diplomacy_deep.record_checks import RecordChecks
from generate_diplomacy_deep_treaty import build_suite


class TreatyTests(RecordChecks, unittest.TestCase):
    adapter = treaty_original
    generate = staticmethod(build_suite)
    input_hash = "6a87cb8f3a5f3be11cd5e600ef0e59eb32bcd341ecd5c08a9377cfbc29a38d64"
    output_hash = "d4c78c863a84e26e621890221930da6edb00593becd04425baeabfdfe2595a1a"

    def test_matrix_shape_and_truce_sequence(self):
        self.assertEqual(Counter(c["input"].get("mode") for c in self.suite["cases"]),
                         {None: 1104, "surrender": 362, "unmet_commlink": 84, "escalation": 108,
                          "intervention": 648, "contact": 320})
        for case in self.suite["cases"]:
            if "steps" in case["input"]:
                self.assertEqual(len(case["input"]["steps"]), len(self.outputs[case["id"]]["checkpoints"]))
        steps = self.outputs["truce-1-7-player-1"]["checkpoints"]
        self.assertEqual([x["spoke"] for x in steps], [[1000, 1], [1000, 1], [1000, 1], [1000, 1000]])
        self.assertEqual([x["reputation"] for x in steps], [[4, -1], [4, -1], [4, -1], [5, 0]])
        self.assertEqual([x["combat"] for x in steps], [[11, -7], [11, -7], [0, 0], [0, 0]])
        self.assertEqual([x["ambience"] for x in steps], [32, 32, 33, 32])
        outsider = self.outputs["truce-1-7-player-2"]["checkpoints"]
        self.assertEqual([x["ambience"] for x in outsider], [33] * 4)

    def test_bilateral_enabling_and_collateral_clearing(self):
        steps = self.outputs["treaty_on-0-0-1"]["checkpoints"]
        self.assertEqual(steps[0]["status"], [3, 3])
        self.assertEqual(steps[0], steps[1])
        clearing = self.outputs["treaty_off-7-7-32"]["checkpoints"][0]
        self.assertEqual(clearing["agenda"], [64, 608])
        self.assertEqual(clearing["status"], [4294967263, 4294967263])
        mixed = self.outputs["mixed-3104-0"]["checkpoints"]
        self.assertEqual([x["agenda"] for x in mixed], [[3104, 3616], [32, 544], [32, 544], [0, 512]])

    def test_surrender_evaluation_thresholds(self):
        for suffix, eligible, count, score in (
            ("59-5-11-0", 0, 0, 0), ("60-5-11-0", 1, 0, 0),
            ("64-5-11-1", 0, 1, 5), ("65-5-11-1", 1, 1, 5),
            ("75-5-11-2", 0, 2, 10), ("60-6-11-0", 0, 0, 0), ("60-5-10-0", 0, 0, 0),
        ):
            out = self.outputs[f"surrender-strength-{suffix}"]
            self.assertEqual((out["can_surrender"], out["rival_pacts"], out["rival_pact_score"]),
                             (eligible, count, score), suffix)
        for suffix, eligible in (("100-8-16-0", 0), ("101-4-16-0", 0), ("101-5-16-0", 1)):
            self.assertEqual(self.outputs["surrender-context-" + suffix]["can_surrender"], eligible)

    def test_unmet_contact_messages_and_duration(self):
        for case in self.suite["cases"]:
            v = case["input"]
            if v.get("mode") == "unmet_commlink":
                self.assertEqual(self.outputs[case["id"]], {
                    "selected_target_word": 16 + v["second"], "returned": 1,
                    "notices": [{"duration_ms": 5000, "key": "NOTMETYET" if v["alive"] else "ERADICATED"}],
                })

    def test_pact_intervention_and_observer_side(self):
        human_attacker = self.outputs["defend-1-2-3-0-2-2-1"]
        self.assertEqual(human_attacker["dialogs"], [{"ally": f"Faction{i}", "key": "AIDSTHEM"}
                                                     for i in (3, 4, 5, 6)])
        self.assertEqual(human_attacker["changes"][:4], [{"from": 2, "to": i, "spoke": 137, "status": 2147483928}
                                                       for i in (3, 4, 5, 6)])
        self.assertEqual(human_attacker["changes"][4:], [{"from": i, "to": 2, "counter": 50, "status": 2147483992}
                                                       for i in (3, 4, 5, 6)])
        human_defender = self.outputs["defend-1-2-3-0-1-1-0"]
        self.assertEqual(human_defender["dialogs"], [{"ally": f"Faction{i}", "key": "AIDSUS"} for i in (4, 5, 6)])
        self.assertTrue(all("spoke" not in row for row in human_defender["changes"]))
        self.assertEqual(self.outputs["defend-1-2-2-2-0-4-1"], {"changes": [], "dialogs": []})

    def test_refused_demand_escalation(self):
        for suffix, branch, status in (
            ("1-1-0-12-8", "vendetta_set", [0x80000118] * 2),
            ("1-1-1-8-8", "vendetta_set", [0x80000118] * 2),
            ("1-1-0-8-8", "continue_at_spoke_check", [8, 8]),
            ("1-1-1-8-8200", "continue", [8, 8200]),
            ("1-0-0-12-8", "continue", [12, 8]),
        ):
            out = self.outputs["escalate-" + suffix]
            self.assertEqual((out["branch"], out["status"]), (branch, status))

    def test_speaking_invitation_language_gate_and_button(self):
        for suffix, checkpoint, result, mode, buttons in (
                ("2-0-0-1-1-1", "language_refusal", 0, 0, []),
                ("2-2-0-1-1-1", "cached_return", 1, 1, []),
                ("2-4-0-1-1-1", "language_refusal", 0, 0, []),
                ("2-0-4-1-1-1", "cached_return", 1, 1, []),
                ("4-4-0-1-1-1", "cached_return", 1, 1, []),
                ("6-0-0-1-0-1", "cached_return", 0, 0, []),
                ("0-0-0-0-0-0", "invitation_dispatch", None, 1, [0]),
                ("0-0-0-0-0-1", "invitation_dispatch", None, 0, [1]),
                ("0-0-0-0-1-1", "invitation_dispatch", None, 1, [])):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.outputs["contact-" + suffix], {
                    "checkpoint": checkpoint, "return_value": result, "caption_mode": mode,
                    "buttons_used": buttons, "contact_target": 2, "caption_off": 1})
        self.reject_changes("contact", (("first", 2), ("caption_off", 1), ("initial_mode", -1),
                                        ("button", 2), ("social_psych_owners", 1),
                                        ("progenitor_psych_owners", 256), ("alien_mask", True)))

    def test_schema_boundaries(self):
        self.reject_changes("intervention", (("alive", 1), ("to_defender", []), ("humans", True)))
        self.reject_changes("escalation", (("refused", 1), ("last_spoke", -2), ("rival_status", 2**32)))
        self.reject_changes(None, (("first", 7), ("ambience", -1), ("initial", []), ("current", True),
                                   ("steps", []), ("steps", [{"operation": {}, "reverse": False}]),
                                   ("steps", [{"operation": "treaty_on", "reverse": True}]),
                                   ("steps", [{"operation": "pledge_truce", "reverse": True, "mask": 0}]),
                                   ("steps", [{"operation": "agenda_on", "reverse": True, "mask": 2**32}])))
        self.reject_changes("surrender", (("allies", 3), ("military", [0]), ("might", [False, 1]),
                                          ("turn", 0), ("rival_rank", 8)))
        self.reject_changes("unmet_commlink", (("alive", 1), ("second", 0), ("first", 2)))
