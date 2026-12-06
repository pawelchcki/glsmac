"""Asset-free integration tests for the unified tracing command and its diagnostics."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_contract_registry import write_json
from test_trace_audit import SMAC, catalog, record, suite


ROOT = Path(__file__).resolve().parent


class TraceCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.algorithm = "map.vector_distance.v1"
        self.request = suite("east", self.algorithm, {"x": 2})
        self.evidence = record(self.request, {"tiles": 2})
        write_json(self.root, "cases/simple.json", self.request)
        write_json(self.root, "observations/result.json", self.evidence)
        write_json(self.root, "catalog.json", catalog())

    def cli(self, *args, status=0):
        result = subprocess.run([sys.executable, str(ROOT / "trace_cli.py"), *args],
                                cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_help_unknown_command_and_subcommand_options(self):
        help_text = self.cli("--help").stdout
        for cmd in ("audit", "coverage", "invariants", "replay-diff", "state-diff", "registry", "doctor"):
            self.assertIn(cmd, help_text)
        self.cli("made-up-command", status=2)
        self.assertIn("--catalog", self.cli("replay-diff", "--help").stdout)
        self.assertIn("--case-input", self.cli("state-diff", "--help").stdout)
        self.cli("registry", "--format", "csv", status=2)

    def test_audit_coverage_and_invariants_receive_child_flags(self):
        args = ["--root", str(self.root), "--format", "json"]
        audit = json.loads(self.cli("audit", *args).stdout)
        self.assertEqual(audit["catalogs"], {"catalog.json": 1})
        self.assertFalse(audit["candidate_executed"])
        coverage = json.loads(self.cli("coverage", *args).stdout)
        self.assertEqual(coverage["contracts"][self.algorithm]["candidate_adapter"], "glsmac.py")
        invariants = json.loads(self.cli("invariants", *args, "--strict-uniform").stdout)
        self.assertTrue(invariants["passed"])
        self.assertEqual(invariants["active_cases_checked"], 1)

        write_json(self.root, "observations/result.json", dict(self.evidence, repeat=1))
        self.assertIn("at least two", self.cli("audit", *args, status=1).stderr)
        self.assertIn("at least two", self.cli("coverage", *args, status=2).stderr)
        self.assertFalse(json.loads(self.cli("invariants", *args, status=1).stdout)["passed"])

    def test_replay_preserves_report_destination_and_data_error_exit(self):
        args = ["replay-diff", "--root", str(self.root), "--catalog", "catalog.json",
                "--domain", "map", "--suite", "test", "--validate-only", "--target", "wasm"]
        report_file = self.root / "reports" / "triage.json"
        result = self.cli(*args, "--report", str(report_file))
        self.assertEqual(result.stdout, "")
        report = json.loads(report_file.read_bytes())
        self.assertEqual((report["target"], report["mode"]), ("wasm", "validate-only"))
        self.assertEqual(report["summary"]["uncompared"], 1)
        self.assertFalse(report["candidate_executed"])
        self.assertIn("unknown reference suites", self.cli(*args, "--suite", "missing", status=2).stderr)

    def test_state_diff_preserves_agreement_mismatch_and_input_error_exits(self):
        fixtures = ROOT / "state_trace/profiles/fixtures"
        base = ["state-diff", "--case-input", str(fixtures / "case-input.json"),
                "--reference", str(fixtures / "trace.json"), "--format", "json"]
        clean = json.loads(self.cli(*base, "--candidate", str(fixtures / "trace.json")).stdout)
        self.assertEqual(clean["status"], "matched")
        sample = json.loads((fixtures / "trace.json").read_bytes())
        works = next(point for point in sample["checkpoints"] if point["id"] == "works")
        works["state"]["social_engineering"]["players"]["amber"]["credits"] -= 1
        candidate = write_json(self.root, "candidate.json", sample)
        diff = json.loads(self.cli(*base, "--candidate", str(candidate), status=1).stdout)
        self.assertEqual(diff["status"], "mismatched")
        self.assertIn("works", json.dumps(diff["first_divergence"]))
        candidate.unlink()
        self.assertIn("candidate.json", self.cli(*base, "--candidate", str(candidate), status=2).stderr)

    def test_registry_prints_selected_contracts_in_each_format(self):
        row = suite("example", "future.aid.v1", {"count": 3})
        write_json(self.root, "cases/future-held-out.json", row)
        write_json(self.root, "observations/future-held-out.json", record(row, {"result": True}, SMAC))
        write_json(self.root, "future/reference-catalog.json",
                   catalog(case_file="cases/future-held-out.json", record_file="observations/future-held-out.json"))
        args = ["registry", "--root", str(self.root), "--only-with-heldout", "--edition", "classic",
                "--domain", "future", "--only-unimplemented"]
        report = json.loads(self.cli(*args, "--format", "json").stdout)
        self.assertEqual(set(report["contracts"]), {"future.aid.v1"})
        self.assertEqual(report["summary"]["contract_count"], 1)
        for fmt in ("markdown", "text"):
            out = self.cli(*args, "--format", fmt).stdout
            self.assertIn("future.aid.v1", out)
            self.assertNotIn(self.algorithm, out)
        empty = self.cli("registry", "--root", str(self.root), "--edition", "paired", "--format", "json")
        self.assertEqual(json.loads(empty.stdout)["contracts"], {})

    def doctor(self, status=0):
        result = self.cli("doctor", "--root", str(self.root), status=status)
        return result.stdout + result.stderr

    def test_doctor_checks_integrity_registration_and_unmapped_contracts(self):
        self.assertTrue(self.doctor().strip())
        write_json(self.root, "observations/result.json", dict(self.evidence, repeat=1))
        self.assertIn("at least two", self.doctor(status=1))
        new = suite("undiscovered", "future.unmapped.v1")
        write_json(self.root, "cases/simple.json", new)
        write_json(self.root, "observations/result.json", record(new))
        self.assertIn("future.unmapped.v1", self.doctor(status=1))

        write_json(self.root, "cases/simple.json", self.request)
        write_json(self.root, "observations/result.json", self.evidence)
        write_json(self.root, "cases/missing-registration.json", suite("unfinished", self.algorithm))
        self.assertIn("missing-registration", self.doctor(status=1))

    def test_doctor_rejects_an_undeclared_layout_but_accepts_contract_variants(self):
        self.request["cases"].append({"id": "west", "algorithm": self.algorithm, "input": {"x": 3}})
        evidence = record(self.request, {"tiles": 2})
        evidence["observations"][1]["output"] = {"tiles": True}
        write_json(self.root, "cases/simple.json", self.request)
        write_json(self.root, "observations/result.json", evidence)
        self.assertIn(self.algorithm, self.doctor(status=1))
        for case in self.request["cases"]:
            case["algorithm"] = "ui.custom_planet.v1"
        evidence = record(self.request, {"status": "waiting", "parameters": None})
        evidence["observations"][1]["output"] = {"status": "confirmed", "parameters": []}
        write_json(self.root, "cases/simple.json", self.request)
        write_json(self.root, "observations/result.json", evidence)
        self.doctor()


if __name__ == "__main__":
    unittest.main()
