"""Asset-free checks for the chained original diplomacy/Council recording."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import runtime
from chained_scenarios import diplomacy_council_original as adapter
from compare import read_json, validate_observations
from generate_chained_scenarios_diplomacy_council import generate
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, canonical
import unicorn_runtime


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/chained-scenarios-diplomacy-council.json"
RECORD = ROOT / "observations/smacx-gog-2.0-chained-scenarios-diplomacy-council.json"


class DiplomacyCouncilChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_inputs_and_repeat_two_reference(self):
        self.assertEqual(CASES.read_bytes(), (json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n").encode())
        cases = self.suite["cases"]
        self.assertEqual(len(cases), 576)
        self.assertEqual(len({canonical(adapter.validate_case(c)) for c in cases}), len(cases))
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, module in (("adapter", adapter), ("runner", runtime), ("runtime", unicorn_runtime)):
            self.assertEqual(ref[key + "_sha256"], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_order_and_persistence_across_all_cases(self):
        council_queries = ["vote_weight", "election_eligibility", "governor_preference"]
        order = ["opening_quote", "treaty", "treaty_quote", "atrocity", "friction", "mood",
                 "patience", "patience", *council_queries * 7, "proposal", "probe_morale", "mind_control"]
        for case_id, output in self.outputs.items():
            steps = output["checkpoints"]
            with self.subTest(case_id=case_id):
                self.assertEqual([s["step"] for s in steps], order)
                self.assertEqual([s["owner"] for s in steps[6:8]], [2, 1])
                self.assertEqual([s["faction"] for s in steps[8:-3]], [i for i in range(1, 8) for _ in range(3)])
                for field in ("status", "agenda", "spoke", "combat"):
                    self.assertEqual(steps[3][field], steps[-1][field])
                self.assertEqual(steps[3]["status_to_actor"][1], steps[3]["status"][1])

    def chain(self, treaty="add_pact", prior=19, repeals=0, delta=6, population=12, tech=True):
        case_id = f"{treaty}-ordinary-n{prior}-r{repeals}-d{delta}-p8-pop{population}-tech{int(tech)}"
        return self.outputs[case_id]["checkpoints"]

    def test_treaty_carries_into_patience_council_and_final_quote(self):
        pact, treaty = self.chain(), self.chain(treaty="add_treaty")
        self.assertEqual(pact[1]["status"], [11, 11])
        self.assertEqual(pact[3]["status"], [11, 262187])
        self.assertEqual(([s["credits"] for s in pact if "credits" in s],
                          [s["credits"] for s in treaty if "credits" in s]),
                         ([1404, 2808, 5616], [1404, 1404, 2808]))
        self.assertEqual((pact[6]["value"], treaty[6]["value"]), (6, 2))
        self.assertEqual((pact[10]["score"], treaty[10]["score"]), (0, -2))

    def test_escalation_and_charter_cross_system_effects(self):
        ordinary, escalated, repealed = self.chain(), self.chain(prior=20), self.chain(repeals=1)
        self.assertEqual((ordinary[3]["atrocities"], ordinary[3]["sanctions"]), (20, 231))
        self.assertEqual((escalated[3]["major_atrocities"], escalated[3]["sanctions"]), (1, 31))
        self.assertEqual(ordinary[3]["notices"], [])
        self.assertEqual(escalated[3]["notices"], ["MAJORATROCITY1"] * 5)
        self.assertEqual(ordinary[3]["status_to_actor"][2:], [0] * 5)
        self.assertEqual(escalated[3]["status_to_actor"][2:], [0x80000158] * 5)
        self.assertEqual((repealed[3]["atrocities"], repealed[3]["sanctions"]), (19, 31))
        self.assertEqual(ordinary[-3], {"step": "proposal", "decision": "may_proceed", "listed": [0, 1, 2, 3, 5, 7, 8]})
        self.assertEqual(repealed[-3], {"step": "proposal", "decision": "no_selection", "listed": [0, 1, 2, 3, 5, 7, 9]})

    def test_mood_population_and_probe_technology_controls(self):
        standard, lowered = self.chain(), self.chain(delta=-11)
        self.assertEqual(standard[4:6], [{"step": "friction", "stored": 14, "cached": 14}, {"step": "mood", "value": 5}])
        self.assertEqual(lowered[4:6], [{"step": "friction", "stored": 0, "cached": -3}, {"step": "mood", "value": 0}])
        small = self.chain(population=4)
        self.assertEqual((standard[11]["votes"], small[11]["votes"]), (12, 4))
        self.assertEqual((standard[12]["eligible"], small[12]["eligible"]), (1, 0))
        self.assertEqual((standard[-2]["effective"], self.chain(tech=False)[-2]["effective"]), (4, 3))

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        for changes in ({"treaty": []}, {"event": "unknown"}, {"probe_tech": 1},
                        {"proposal": 5}, {"prior_atrocities": True}, {"extra": 0}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(case | {"input": case["input"] | changes})
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case | {"algorithm": "other"})

    def test_executable_gate_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "other.exe").write_bytes(b"synthetic file")
            for name in ("unicorn", "pefile"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional import before digest')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", adapter.__name__, "--exe", "other.exe"],
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                cwd=directory, text=True, capture_output=True, timeout=30,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((str(directory), str(ROOT)))},
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("unsupported executable SHA-256", result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
