"""Asset-free integrity, boundary and invalid-input checks for the Council suite."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import runtime
from compare import read_json, validate_observations
from diplomacy_deep import council_original as council
from generate_diplomacy_deep_council import build_suite
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, canonical, fingerprint
import unicorn_runtime

ROOT = Path(__file__).resolve().parent


class CouncilOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases_path = ROOT / "cases/diplomacy-deep-council.json"
        cls.suite = read_json(cls.cases_path)
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-diplomacy-deep-council.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_reproducible_inputs_and_reference_binding(self):
        generated = json.dumps(build_suite(), separators=(",", ":"), sort_keys=True) + "\n"
        self.assertEqual(self.cases_path.read_bytes(), generated.encode())
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["input"]["mode"] for c in cases),
                         {"agenda": 794, "vote": 572, "purchase": 1458})
        self.assertEqual(len({canonical(council.validate_case(c)) for c in cases}), len(cases))
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["contract"]), (EXECUTABLE_SHA256, council.ALGORITHM))
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, module in (("adapter", council), ("runner", runtime), ("runtime", unicorn_runtime)):
            self.assertEqual(ref[key + "_sha256"], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
        self.assertEqual(self.record["suite_sha256"], "be878b06f0e595835efd6865b64e0e11e1953caadfb2a143cf317806debd5f9c")
        self.assertEqual(fingerprint(self.record["observations"]), "361bef824a4b8da2d527753885d7b1d99f17337205247eeb5d5ef50fc02e2647")

    def test_agenda_membership_and_dispatch(self):
        states = {output["selection_result"] for output in self.outputs.values() if "listed" in output}
        self.assertEqual(states, {"may_proceed", "caller_cooldown", "proposal_cooldown",
                                  "alien_objection", "no_selection", "empty_agenda"})
        self.assertEqual(self.outputs["all-proposals-disabled"], {"listed": [], "selection_result": "empty_agenda"})
        for case, reason in (("interval-2--1-19-20-0", "caller_cooldown"),
                             ("interval-2--1-20-19-0", "proposal_cooldown"),
                             ("interval-2--1-20-20-0", "may_proceed"),
                             ("interval-2-2-10-20-0", "may_proceed"),
                             ("leadership-1-9-1-4-0", "alien_objection")):
            with self.subTest(case=case):
                self.assertEqual(self.outputs[case], {"listed": [0, 1, 2, 3, 5, 7, 8], "selection_result": reason})
        self.assertEqual(self.outputs["agenda-p6-history2-tech3"]["listed"], [0, 1, 2, 3, 6, 7, 8])
        self.assertEqual(self.outputs["agenda-p6-history0-tech3"]["selection_result"], "no_selection")

    def test_all_voters_and_pledges(self):
        for case in self.suite["cases"]:
            if case["input"]["mode"] != "vote":
                continue
            voters = self.outputs[case["id"]]["voters"]
            self.assertEqual([v["slot"] for v in voters], list(range(1, 8)))
            allowed = {-3, *range(1, 8)} if case["input"]["proposal"] == 0 else {-1, -2, -3}
            self.assertTrue(all(v["ballot"] in allowed for v in voters))
        open_vote = self.outputs["ballot-8-2-0-99"]["voters"]
        pledged = self.outputs["ballot-8-2-1-99"]["voters"]
        self.assertEqual([r["preference"] for r in open_vote], [r["preference"] for r in pledged])
        self.assertEqual([(open_vote[i]["ballot"], pledged[i]["ballot"]) for i in (0, 6)], [(-2, -1), (-2, -3)])

    def test_charter_tech_ownership_and_election_purchases(self):
        for first, second, score in ((0, 0, 0), (0, 4, -3), (4, 0, -3), (4, 4, 0)):
            case = self.outputs[f"charter-weapons-8-{first}-{second}"]
            self.assertEqual(case["voters"][1]["preference"], score)
        self.assertEqual(self.outputs["purchase-election-2--1-7-neutral"], {
            "decision": "terms", "energy_quote": 46, "offered_techs": [10, -1, -1, -1], "vote_requested_in_terms": 2})
        self.assertEqual(self.outputs["purchase-election-7--1-7-neutral"]["decision"], "vote_for_seller")
        self.assertEqual(self.outputs["purchase-election-2-2-9-pact"]["decision"], "refused")

    def test_purchase_refusals_prices_and_retained_slots(self):
        self.assertEqual(self.outputs["purchase-2-vendetta--1-4"],
                         {"decision": "hostile_relations", "energy_quote": None,
                          "offered_techs": [], "vote_requested_in_terms": None})
        for case, price, slots in (("purchase-2-neutral--1-4", 25, [10, -1, -1, -1]),
                                   ("purchase-2-neutral--2-4", 46, [10, 11, -1, -1]),
                                   ("purchase-tech-bundle-75-1", 14, [10, 11, 12, -1]),
                                   ("purchase-tech-bundle-100-1", 18, [10, 11, 12, 13])):
            self.assertEqual((self.outputs[case]["energy_quote"], self.outputs[case]["offered_techs"]),
                             (price, slots))
        counts = {sum(t >= 0 for t in o["offered_techs"]) for o in self.outputs.values() if o.get("decision") == "terms"}
        self.assertEqual(counts, {0, 1, 2, 3, 4})

    def test_invalid_fixtures(self):
        for mode, changes in {
            "agenda": ({"caller": 0}, {"known_mask": -1}, {"prerequisites": [1]}, {"alien_mask": 4},
                       {"last_call": 101}, {"override": 1}),
            "vote": ({"commitments": [8]*7}, {"relations": [{}]*7}, {"commerce": [True]*7},
                     {"weapon_tech_owners": [0, 1]}),
            "purchase": ({"seller": 2}, {"fear": True}, {"requested_vote": 1}, {"offer_weights": [[1]]},
                         {"proposal": 0}, {"finance": [1, 2]}),
        }.items():
            c = next(c for c in self.suite["cases"] if c["input"]["mode"] == mode)
            for change in (*changes, {"extra": 0}, {"mode": []}):
                with self.subTest(mode=mode, change=change), self.assertRaises(ProtocolError):
                    council.validate_case(c | {"input": c["input"] | change})

    def test_wrong_executable_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "other.exe").write_bytes(b"synthetic fixture")
            for module in ("pefile", "unicorn"):
                (tmp / f"{module}.py").write_text("raise AssertionError('optional import before digest')\n")
            case = self.suite["cases"][0]
            result = subprocess.run([sys.executable, "-S", "-m", council.__name__, "--exe", "other.exe"],
                                    input=canonical({"version": 1, "cases": [case]}), cwd=tmp,
                                    text=True, capture_output=True, timeout=30,
                                    env={**os.environ, "PYTHONPATH": os.pathsep.join((str(tmp), str(ROOT)))})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256:", result.stderr)
