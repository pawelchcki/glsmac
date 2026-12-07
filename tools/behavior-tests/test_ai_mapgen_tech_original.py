"""Asset-free valuation, technology profile and seeded selection witnesses."""

from itertools import product
from pathlib import Path
import unittest

from ai_mapgen import tech_original
from compare import read_json, validate_observations
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from generate_ai_mapgen_tech import generate
from protocol import ProtocolError


class TechnologyTests(RecordedSuiteChecks, unittest.TestCase):
    adapter = tech_original
    generate = staticmethod(generate)
    count = 2196
    input_hash = "80d4df65a03d7155a9f15facca0c2e0fe9fd4469ceaeb32bd0b893499cc82cf4"
    output_hash = "5ae23c749a9f0b6c96d379ee914c002c4c1fcd4f136016fb565482149c0a180b"
    file_hash = "1df071f6b93e3ee6938346085679876dd352d1d5f0ec49eb729fc0288750072e"

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).parent
        cls.inputs = root / "cases/ai-mapgen-tech.json"
        cls.evidence = root / "observations/smacx-gog-2.0-ai-mapgen-tech.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_complete_matrix_and_component_order(self):
        matrix = set()
        for case in self.suite["cases"]:
            values = case["input"]
            if values["mode"] == "value":
                self.assertEqual(self.outputs[case["id"]]["components"], values["weights"])
            if "-priority-" in case["id"]:
                matrix.add((values["tech"], tuple(values["priorities"])))
        self.assertEqual(matrix, set(product(range(89), product(range(2), repeat=4))))
        for mask, research, trade in ((0, 18, 18), (1, 22, 20), (2, 28, 23),
                                      (4, 34, 26), (8, 24, 21), (15, 54, 36)):
            row = self.outputs[f"tech-01-priority-{mask:02d}"]
            self.assertEqual((row["research_value"], row["trade_value"]), (research, trade))

    def test_diffusion_and_faction_rule_boundaries(self):
        for case_id, research, trade in (
            ("trade-10-0-0-0", 32, 23), ("trade-10-0-0-1", 50, 23),
            ("trade-10-252-0-0", 32, 13), ("trade-10-254-0-0", 32, 23),
            ("trade-10-252-1-0", 32, 23),
            ("tech-32-psi-0-population-0", 14, 14), ("tech-32-psi-25-population-0", 28, 14),
            ("tech-63-psi-0-population--3", 14, 14), ("tech-63-psi-0-population-3", 28, 14),
            ("turn-250-flags-0-vendettas-0-bases-3", 14, 14),
            ("turn-250-flags-0-vendettas-0-bases-4", 7, 7),
            ("turn-250-flags-0-vendettas-4-bases-4", 19, 14),
            ("turn-250-flags-1-vendettas-0-bases-0", 84, 14),
        ):
            row = self.outputs[case_id]
            self.assertEqual((row["research_value"], row["trade_value"]), (research, trade), case_id)

    def test_seeded_choices_and_post_call_state(self):
        for case_id, selected, final_seed in (
            ("choose-0-1-1--1-0", 87, 3519870697),
            ("choose-0-1-1-79-0", 79, 1013904223),
            ("choose-0-1-1-79-1", 79, 0), ("choose-0-1-1-79-7", -1, 0),
            ("single-faction-7-tech-88", 88, 1035543048),
        ):
            self.assertEqual(self.outputs[case_id], {"selected": selected, "final_seed": final_seed})
        for case in self.suite["cases"]:
            v = case["input"]
            if v["mode"] != "select":
                continue
            available = {row["id"] for row in v["choices"] if not row["owned"]}
            if not v["expansion"]:
                available.discard(79)
            chosen = self.outputs[case["id"]]
            if available:
                self.assertIn(chosen["selected"], available, case["id"])
            else:
                self.assertEqual(chosen, {"selected": -1, "final_seed": v["seed"]}, case["id"])

    def test_computer_factions_select_from_zero_value_ties(self):
        for slot in (1, 4, 7):
            for mask, blind, expansion in product(range(16), range(2), range(2)):
                row = self.outputs[f"computer-{slot}-{mask}-{blind}-{expansion}"]
                available = [tech for bit, tech in enumerate((0, 10, 79, 87))
                             if not mask & (1 << bit) and (expansion or tech != 79)]
                self.assertEqual(row, {"selected": available[0] if available else -1, "final_seed": 13})

    def test_invalid_fixtures(self):
        valuation = self.suite["cases"][0]
        selection = next(case for case in self.suite["cases"] if case["input"]["mode"] == "select")
        computer = self.suite["cases"][-1]
        bad = ((computer, {"former_tech": 1}),
               (computer, {"choices": [{"id": 0, "weights": [0, 0, 1, 0], "owned": False}]}),
               (computer, {"choices": [{"id": 8, "weights": [0] * 4, "owned": False}]}),
               (valuation, {"tech": 89}), (valuation, {"tech": -1}), (valuation, {"human": 1}),
               (valuation, {"owners": 1}), (valuation, {"vendettas": 255}),
               (valuation, {"priorities": [True, 1, 0, 0]}), (valuation, {"weights": [2]}),
               (valuation, {"regional_bases": -1}), (valuation, {"extra": 0}),
               (selection, {"faction": 0}), (selection, {"seed": 2**32}),
               (selection, {"blind": 1}), (selection, {"former_tech": 89}),
               (selection, {"expansion": 0}), (selection, {"choices": [{}]}),
               (selection, {"choices": selection["input"]["choices"] * 2}),
               (selection, {"choices": [{"id": 0, "weights": [0] * 4, "owned": 0}]}))
        for case, update in bad:
            with self.subTest(update=update), self.assertRaises(ProtocolError):
                self.adapter.validate_case(dict(case, input=case["input"] | update))
        with self.assertRaises(ProtocolError):
            self.adapter.validate_case(dict(valuation, algorithm="unknown"))
