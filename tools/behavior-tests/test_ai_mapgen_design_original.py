"""Recorded selectors, ownership boundaries, component eligibility and tie witnesses."""

from copy import deepcopy
import unittest

from audit import load_references

from ai_mapgen import design_original as adapter
from ai_mapgen.checks import SuiteChecks
from generate_ai_mapgen_design import generate
from protocol import ProtocolError


class DesignTests(SuiteChecks, unittest.TestCase):
    topic = "design"
    adapter = adapter
    generate = staticmethod(generate)
    count = 1708
    input_hash = "af1637b2f14878e53a98a4d4ff274439e1b72fe64a7ba6096a6a17dbd303764b"
    output_hash = "84d492445f8c7955946e9ebc72c026281bc967253765c79fd1444ffb5e9e5f75"
    file_hash = "44d44b3088321572bd7ec9d60b5d774b8269d4e27fe6c67e373aac1aaba02030"

    def test_standalone_catalog_registers_every_ai_mapgen_file(self):
        root = self.inputs.parents[1]
        entries = load_references(root / "ai_mapgen/reference-catalog.json")
        self.assertEqual({row["id"] for row in entries},
                         {"ai-mapgen-" + topic for topic in ("tech", "map", "score", "design", "zoc")})
        for row in entries:
            suite_id = row["id"]
            self.assertEqual(row["cases"], f"cases/{suite_id}.json")
            self.assertEqual(row["observations"], f"observations/smacx-gog-2.0-{suite_id}.json")
        for field, pattern in (("cases", "cases/ai-mapgen-*.json"),
                               ("observations", "observations/smacx-gog-2.0-ai-mapgen-*.json")):
            self.assertEqual({root / row[field] for row in entries}, set(root.glob(pattern)))

    def test_selection_bounds_and_fallbacks(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                algorithm = case["algorithm"]
                output = self.outputs[case["id"]]
                if algorithm == adapter.REACTOR:
                    self.assertEqual(set(output), {"reactor_level"})
                    self.assertIs(type(output["reactor_level"]), int)
                    self.assertIn(output["reactor_level"], range(1, 5))
                else:
                    self.assertEqual(set(output), {"slot"})
                    self.assertIs(type(output["slot"]), int)
                    fallback = -1 if algorithm == adapter.CHASSIS else 0
                    self.assertIn(output["slot"], {r["slot"] for r in case["input"]["components"]} | {fallback})
        for case_id, expected in (("design_weapon_budget-empty", {"slot": 0}),
                                  ("design_armor_budget-empty", {"slot": 0}),
                                  ("design_pick_chassis-empty", {"slot": -1}),
                                  ("design_best_reactor-empty", {"reactor_level": 1})):
            self.assertEqual(self.outputs[case_id], expected)

    def test_budget_ties_mode_queries_and_eligibility_witnesses(self):
        for name, result in (
            ("weapon-mode2-atk98-r0-b5", 12), ("weapon-mode2-atk99-r0-b5", 15),
            ("weapon-mode1-atk99-r1-b-1", 12), ("weapon-mode0-atk5-r0-b5", 15),
            ("weapon-elig-22-tech-1-b5-r0", 22), ("weapon-elig-23-tech-1-b5-r0", 0),
            ("weapon-elig-22-tech87-b4-r0", 0), ("weapon-elig-22-tech87-b5-r0", 22),
            ("weapon-elig-22-tech88-b5-r0", 0),
            ("armor-13-def6-x0-b5-k1", 0), ("armor-13-def6-x1-b5-k1", 13),
            ("armor-9-def2-x0-b5-k1", 9), ("armor-9-def2-x0-b5-k0", 0),
            ("chassis-t2-q-1-s3-m0-r1-k1", -1), ("chassis-t2-q-1-s3-m1-r1-k1", 8),
            ("chassis-t2-q-2-s3-m0-r1-k1", 8),
            ("chassis-t2-q4-s4-m0-r0-k1", 4),
        ):
            with self.subTest(case=name):
                self.assertEqual(self.outputs[name], {"slot": result})
        for name, result in (("reactor-pr0-end87-mask15-f4", 4),
                             ("reactor-pr0-end87-mask0-f4", 1),
                             ("reactor-pr-1-end88-mask14-f4", 3)):
            self.assertEqual(self.outputs[name], {"reactor_level": result})

    def test_rejects_malformed_inputs(self):
        examples = {key: next(c for c in self.suite["cases"] if c["algorithm"] == key)
                    for key in adapter.FUNCTIONS}
        for algorithm, area, field, invalid in (
            (adapter.REACTOR, "query", "known_techs", [True]),
            (adapter.REACTOR, "query", "known_techs", [0, 0]),
            (adapter.WEAPON, "row", "offense", 128), (adapter.WEAPON, "row", "mode", -1),
            (adapter.WEAPON, "row", "slot", 26), (adapter.WEAPON, "query", "restrict_modes", 1),
            (adapter.ARMOR, "query", "budget", -1), (adapter.ARMOR, "query", "expansion", 0),
            (adapter.CHASSIS, "row", "missile", 1), (adapter.CHASSIS, "query", "triad", 3),
            (adapter.CHASSIS, "query", "speed_request", -3), (adapter.REACTOR, "row", "tech", 89),
            (adapter.REACTOR, "query", "faction", 0), (adapter.REACTOR, "query", "other", None),
        ):
            with self.subTest(algorithm=algorithm, area=area, field=field):
                case = deepcopy(examples[algorithm])
                target = case["input"] if area == "query" else case["input"]["components"][0]
                target[field] = invalid
                with self.assertRaises(ProtocolError):
                    adapter.validate_case(case)
        case = deepcopy(examples[adapter.WEAPON])
        case["input"]["components"].append(case["input"]["components"][0])
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(case, algorithm="unrelated"))
