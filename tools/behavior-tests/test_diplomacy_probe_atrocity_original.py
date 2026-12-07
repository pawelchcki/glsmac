"""Asset-free witnesses for charter gates, escalation, sanctions and reputation."""

import unittest

from diplomacy_probe import atrocity_original
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from generate_diplomacy_probe_atrocity import generate
from protocol import ProtocolError


class AtrocityTests(RecordedSuiteChecks, unittest.TestCase):
    adapter = atrocity_original
    generate = staticmethod(generate)
    count = 842
    input_hash = "36a42b54907069ad12be3a66984247717faf8457185261ab74e98c568ae95a24"
    output_hash = "aff6dbcc371e3e63df699c33ea085ecee8f7a94f74036276a5b1d963551797a7"
    file_hash = "6d685e93729c5e29439c04f8a2fbb3320b1a09fe6a48eca21e95e457a1be3a61"

    def test_ordinary_penalty_and_escalation(self):
        fields = ("atrocities", "major_atrocities", "sanctions", "notice_turns_slot",
                  "blemishes", "reputation", "victim_status", "victim_player_flags")
        for sample, expected in (
                ("d3-n19-force1-prior0", (20, 0, 231, 200, 1, 1, 0x40028, 0x1000000)),
                ("d3-n20-force1-prior0", (21, 1, 31, -1, 6, 6, 0xC0028, 0)),
                ("d3-n4-force0-prior0", (4, 0, 71, 40, 0, 0, 0x40028, 0))):
            state = self.outputs["escalation-" + sample]
            self.assertEqual(tuple(state[k] for k in fields), expected)

    def test_charter_sunspots_and_alien_exemption(self):
        applied = self.outputs["gates-ordinary-0-0-spots0-skip1-v16"]
        self.assertEqual((applied["sanctions"], applied["blemishes"], applied["reputation"]),
                         (90, 10, 10))
        for case in ("1-0-spots0-skip1", "0-0-spots4-skip1", "0-0-spots0-skip0"):
            state = self.outputs[f"gates-ordinary-{case}-v16"]
            self.assertEqual((state["sanctions"], state["atrocities"], state["major_atrocities"],
                              state["reputation"], state["notice_turns_slot"]), (40, 4, 1, 9, -1))
            self.assertEqual((state["victim_agenda"], state["victim_status"]), (5, 0x40030))
        self.assertEqual(applied, self.outputs["gates-ordinary-2-2-spots0-skip1-v16"])

    def test_reputation_and_direction(self):
        for blemishes, gifts, prior, expected in ((98, 5, 0, (99, 94)), (98, 5, 1, (98, 93)),
                                                 (0, 7, 0, (6, 0)), (101, 0, 1, (101, 99))):
            state = self.outputs[f"major-b{blemishes}-gift{gifts}-prior{prior}"]
            self.assertEqual((state["blemishes"], state["reputation"]), expected)
            self.assertEqual((state["victim_agenda"], state["victim_status"]),
                             (0x80000204, 0x800C0021))
        directed = [v for k, v in self.outputs.items() if k.startswith("distinct-")]
        self.assertEqual(len(directed), 42)
        self.assertTrue(all(row == directed[0] for row in directed))
        self.assertEqual(directed[0]["sanctions"], 50)

    def test_input_rejection(self):
        row = self.suite["cases"][0]
        for key, value in (("actor", 0), ("victim", 1), ("repeals", True), ("difficulty", 6),
                           ("event", []), ("actor_human", 0), ("skip_species_check", 1),
                           ("atrocities", -1), ("victim_status", 2**32), ("gifts", 111),
                           ("sanctions", -1), ("extra", 10)):
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                self.adapter.validate_case(dict(row, input=row["input"] | {key: value}))
        for invalid in (dict(row, algorithm="missing"), dict(row, input={})):
            with self.assertRaises(ProtocolError):
                self.adapter.validate_case(invalid)
