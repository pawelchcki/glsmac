"""Asset-free catalog, runner isolation, parity intake, and differential triage tests."""

import contextlib
import copy
from io import StringIO
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import compare
from protocol import ProtocolError
import replay_diff as replay
from test_trace_audit import record


class ReplayDiffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.catalog = Path("orbital/reference-catalog.json")
        self.request, self.evidence = self.add_suite("mixed", [
            ("matched", "map.test", {}), ("zz", "map.test", {}),
            ("large", "map.test", {"size": "xxxxxxxxxx"}),
            ("missing", "map.test", {}), ("failed", "unit.test", {}),
        ])

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def add_suite(self, name, entries):
        path = self.root / self.catalog
        value = json.loads(path.read_text()) if path.exists() else {"version": 1, "references": []}
        pair = {"id": name, "cases": f"cases/{name}.json", "observations": f"observations/{name}.json"}
        value["references"].append(pair)
        self.write(self.catalog, value)
        suite = {"version": 1, "cases": [dict(id=i, algorithm=a, input=x) for i, a, x in entries]}
        evidence = record(suite, {"value": 2})
        self.write(pair["cases"], suite)
        self.write(pair["observations"], evidence)
        return suite, evidence

    def cli(self, *args):
        with contextlib.redirect_stdout(StringIO()) as out, contextlib.redirect_stderr(StringIO()) as err:
            code = replay.main(["--root", str(self.root), *args])
        return code, out.getvalue(), err.getvalue()

    def response(self, request, target="native"):
        results = []
        for case in request["cases"]:
            ident = case["id"]
            if ident == "missing":
                row = dict(id=ident, status="unsupported", reason="unknown map command")
            elif ident == "failed":
                row = dict(id=ident, status="error", reason="candidate error")
            else:
                row = dict(id=ident, status="ok", output={"value": 2 if ident == "matched" else 3})
            results.append(row)
        return dict(version=1, implementation=dict(name="synthetic", kind="candidate", target=target), results=results)

    def comparison(self, target="native"):
        return compare.compare(self.request, self.evidence, self.response(self.request, target))

    def test_inventory_and_validation_scan_every_case_without_candidate_credit(self):
        with patch.object(compare, "run_probe", side_effect=AssertionError):
            for flag in ("--dry-run-inventory", "--validate-only"):
                with self.subTest(flag=flag):
                    code, text, err = self.cli(flag)
                    self.assertEqual((code, err), (0, ""))
                    data = json.loads(text)
                    self.assertFalse(data["candidate_executed"])
                    self.assertEqual(data["summary"], dict(archived_cases=0, reference_cases=5, uncompared=5, **replay.counts()))
                    self.assertEqual([(g["domain"], g["reference_cases"]) for g in data["groups"]],
                                     [("map", 4), ("unit", 1)])
            damaged = dict(self.evidence, repeat=True)
            self.write("observations/mixed.json", damaged)
            code, _, err = self.cli("--validate-only")
            self.assertEqual(code, 2)
            self.assertIn("two", err)

    def test_statuses_and_minimal_witnesses_across_suites_and_worker_counts(self):
        self.add_suite("aaa", [("a", "map.test", {})])
        with patch.object(compare, "run_probe", side_effect=lambda cmd, req, timeout: self.response(req)):
            one = replay.triage(self.root, jobs=1, witness_limit=1)
            two = replay.triage(self.root, jobs=2, witness_limit=1)
        self.assertEqual(one, two)
        self.assertEqual(one["summary"], dict(archived_cases=0, reference_cases=6, uncompared=0, matched=1,
                                              mismatched=3, unsupported=1, errors=1))
        self.assertTrue(one["candidate_executed"])
        sample, = one["witnesses"]["map.test"]
        self.assertEqual((sample["suite"], sample["id"]), ("aaa", "a"))
        self.assertEqual(sample["first_difference"], {"path": '$["value"]', "expected": 2, "actual": 3})
        self.assertIn("candidate error", replay.markdown(one))
        self.assertEqual(len(one["groups"]), 3)

    def test_worker_limit_caps_concurrent_candidate_probes(self):
        for name in ("first", "second", "third"):
            self.add_suite(name, [(name, "map.test", {})])
        barrier, lock = threading.Barrier(2, timeout=5), threading.Lock()
        active = peak = 0

        def run(command, request, timeout):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(active, peak)
            try:
                barrier.wait()
                return self.response(request)
            finally:
                with lock:
                    active -= 1

        with patch.object(compare, "run_probe", side_effect=run):
            report = replay.triage(self.root, jobs=2)
        self.assertEqual(peak, 2)
        self.assertEqual(report["summary"]["uncompared"], 0)

    def test_filters_project_actual_request_and_errors_become_failed_cases(self):
        calls = []
        def check(command, request, timeout):
            self.assertIn("--target wasm", command)
            self.assertTrue(all(c["algorithm"] == "map.test" for c in request["cases"]))
            calls.append(request)
            raise ProtocolError("synthetic transport failed")
        with patch.object(compare, "run_probe", side_effect=check):
            code, output, err = self.cli("--catalog", str(self.root / self.catalog), "--suite", "mixed",
                                         "--domain", "map", "--target", "wasm", "--witness-limit", "1")
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(len(calls), 1)
        data = json.loads(output)
        self.assertEqual((data["summary"]["errors"], data["summary"]["uncompared"]), (4, 0))
        self.assertFalse(data["candidate_executed"])
        self.assertTrue(data["replay_attempted"])
        self.assertEqual(data["witnesses"]["map.test"][0]["reason"], "synthetic transport failed")
        for flags in [("--domain", "absent"), ("--suite", "absent"), ("--jobs", "5"), ("--timeout", "nan"),
                      ("--witness-limit", "-1")]:
            with self.subTest(flags=flags):
                self.assertEqual(self.cli("--validate-only", *flags)[0], 2)

    def test_live_native_unknown_contract_real_adapter_no_build(self):
        code, text, err = self.cli("--domain", "unit")
        self.assertEqual((code, err), (1, ""))
        data = json.loads(text)
        self.assertEqual(data["summary"]["unsupported"], 1)
        self.assertEqual(data["summary"]["matched"], 0)
        self.assertFalse(data["candidate_executed"])
        self.assertIn("unit.test", data["witnesses"]["unit.test"][0]["reason"])

    def test_report_inspection_rebinds_full_suite_then_projects(self):
        report = self.comparison("wasm-gse")
        path = self.write("saved.json", dict(version=1, results=[dict(candidate_executed=True, comparison=report)]))
        with patch.object(compare, "run_probe", side_effect=AssertionError):
            code, text, err = self.cli("--parity-report", str(path), "--domain", "map", "--target", "wasm")
            self.assertEqual((code, err), (1, ""))
            data = json.loads(text)
            self.assertFalse(data["candidate_executed"])
            self.assertEqual(data["summary"], dict(archived_cases=0, reference_cases=4, uncompared=0, errors=0, unsupported=1,
                                                   matched=1, mismatched=2))
            self.assertEqual(data["candidates"][0]["implementation"]["target"], "wasm-gse")
            self.assertEqual(self.cli("--parity-report", str(path), "--target", "native")[0], 2)
        md = self.root / "output" / "report.md"
        self.assertEqual(self.cli("--format", "markdown", "--report", str(md), "--validate-only")[:2], (0, ""))
        self.assertIn("5 uncompared", md.read_text())

    def test_unreported_suite_stays_uncompared_and_inspection_is_incomplete(self):
        self.add_suite("new", [("matched", "unit.test", {})])
        report = self.comparison()
        path = self.write("saved.json", report)
        data = replay.triage(self.root, mode="inspect", parity_reports=[path])
        self.assertEqual(data["summary"]["uncompared"], 1)
        self.assertFalse(data["candidate_executed"])
        # A report can contain a valid additional suite outside an explicit suite filter.
        suite = compare.read_json(self.root / "cases/new.json")
        evidence = compare.read_json(self.root / "observations/new.json")
        second = compare.compare(suite, evidence, self.response(suite))
        path2 = self.write("second.json", second)
        data = replay.triage(self.root, mode="inspect", parity_reports=[path, path2], suites=["new"])
        self.assertEqual(data["summary"]["matched"], 1)
        self.assertEqual(data["summary"]["uncompared"], 0)
        second["suite_sha256"] = "0" * 64
        self.write("second.json", second)
        self.assertIn("unbound suite", self.cli("--parity-report", str(path), "--parity-report", str(path2))[2])

    def test_rejects_stale_incomplete_ambiguous_and_non_parity_reports(self):
        good = self.comparison()
        invalid = []
        for field, value in (("suite_sha256", {}), ("suite_sha256", "9" * 64),
                             ("reference", dict(good["reference"], executable_sha256="b" * 64)),
                             ("summary", dict(good["summary"], matched=True)), ("results", [])):
            invalid.append(dict(good, **{field: value}))
        for index, key, value in ((0, "differences", [{}]), (0, "id", "new"), (1, "id", "matched"),
                                  (1, "differences", []), (1, "differences", [{"path": "$"}]),
                                  (1, "status", "ok"), (3, "reason", "")):
            report = copy.deepcopy(good)
            report["results"][index][key] = value
            invalid.append(report)
        invalid.extend([dict(version=1, results=[dict(candidate_executed=True, comparison=good, cases=True)]),
                        dict(version=1, summary=dict(reference_cases=5, matched=5, candidate_executed=True),
                             results=[dict(candidate_executed=True, comparison=good)]),
                        dict(version=1, results=[dict(candidate_executed=True, comparison=good, selected_case_ids=[])]),
                        dict(version=1, results=[dict(candidate_executed=False, comparison=good)]),
                        dict(version=1, results=[dict(candidate_executed=True, comparison=good)] * 2)])
        for index, report in enumerate(invalid):
            with self.subTest(index=index):
                path = self.write("bad.json", report)
                code, _, err = self.cli("--parity-report", str(path))
                self.assertEqual(code, 2)
                self.assertIn("failed", err)

    def test_wasm_campaign_and_explicit_native_gap(self):
        entry = replay.catalog_entries(self.root)[0]
        from dataclasses import replace
        ui = replace(entry, catalog=Path("ui/pending-catalog.json"))
        results, candidate = replay.run_candidate(self.root, ui, self.request, self.evidence, "native", 20)
        self.assertEqual(candidate, [])
        self.assertEqual({row["status"] for row in results.values()}, {"unsupported"})
        with patch.object(replay.subprocess, "run", side_effect=AssertionError):
            with self.assertRaisesRegex(ProtocolError, "repository catalog"):
                replay.run_candidate(self.root, ui, self.request, self.evidence, "wasm", 20)

        def campaign(args, **kwargs):
            self.assertIn("--pending", args)
            self.assertIn("--case", args)
            self.assertEqual(args[1], str(replay.ROOT / "ui/run.py"))
            report = compare.compare(selected, projected, self.response(selected, "wasm-gse"))
            path = Path(args[args.index("--report") + 1])
            path.write_text(json.dumps(dict(version=1, results=[dict(candidate_executed=True, comparison=report)])))
            return replay.subprocess.CompletedProcess(args, 1)
        selected, projected = compare.select_cases(self.request, self.evidence, ["large"])
        with patch.object(replay, "ROOT", self.root), patch.object(replay.subprocess, "run", side_effect=campaign):
            rows, metadata = replay.run_candidate(self.root, ui, selected, projected, "wasm", 20)
        self.assertEqual(rows["large"]["status"], "mismatched")
        self.assertEqual(metadata[0]["target"], "wasm-gse")

    def test_classic_mixed_suite_uses_both_economy_adapters_and_retains_independent_results(self):
        self.catalog = Path("classic_smac/reference-catalog.json")
        self.add_suite("classic-mixed", [("matched", replay.BASE_SQUARE, {}),
                                         ("failed", replay.LAND_WORKER, {}),
                                         ("missing", "classic.unknown.v1", {})])
        routes = []
        def run(command, request, timeout):
            ident = request["cases"][0]["id"]
            self.assertEqual(len(request["cases"]), 1)
            routes.append(command)
            if ident == "failed":
                raise ProtocolError("missing WASM runtime")
            return self.response(request, "wasm")
        with patch.object(compare, "run_probe", side_effect=run):
            data = replay.triage(self.root, suites=["classic-mixed"], target="wasm")
        self.assertEqual(data["summary"], dict(archived_cases=0, reference_cases=3, matched=1, mismatched=0,
                                              errors=1, unsupported=1, uncompared=0))
        self.assertTrue(any("economy/headless.py --jobs 1" in r for r in routes))
        self.assertTrue(any("economy/worker_resources_headless.py --jobs 1" in r for r in routes))
        self.assertTrue(any("glsmac.py --target wasm" in r for r in routes))

    def test_inspection_rejects_conflicting_outputs_for_identical_input_and_producer(self):
        self.catalog = Path("future/reference-catalog.json")
        _, evidence = self.add_suite("same-inputs", [(c["id"], c["algorithm"], c["input"])
                                                          for c in self.request["cases"]])
        self.assertEqual(evidence["suite_sha256"], self.evidence["suite_sha256"])
        path = self.write("saved.json", self.comparison())
        code, output, err = self.cli("--suite", "mixed", "--parity-report", str(path))
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(json.loads(output)["summary"]["errors"], 1)
        evidence["observations"][0]["output"] = {"value": "changed"}
        self.write("observations/same-inputs.json", evidence)
        for args in ([], ["--suite", "mixed"], ["--catalog", str(self.catalog)]):
            code, _, err = self.cli("--parity-report", str(path), *args)
            self.assertEqual(code, 2)
            self.assertIn("conflicting original outputs", err)

    def test_report_destinations_preserve_evidence_and_unrelated_files(self):
        other = self.write("other.json", {"values": [2, 5]})
        saved = self.write("saved.json", self.comparison())
        for path, args in [(self.root / "cases/mixed.json", []), (self.root / "observations/mixed.json", []),
                           (other, []), (saved, ["--parity-report", str(saved)])]:
            with self.subTest(path=path):
                before = path.read_bytes()
                code, _, err = self.cli("--report", str(path), *(args or ["--validate-only"]))
                self.assertEqual(code, 2)
                self.assertIn("destination", err)
                self.assertEqual(path.read_bytes(), before)
        output = self.root / "valid-report"
        for fmt in ("markdown", "json", "markdown"):
            self.assertEqual(self.cli("--report", str(output), "--format", fmt, "--validate-only")[0], 0)
        alias = self.root / "symlink"
        alias.symlink_to(output)
        self.assertIn("destination", self.cli("--report", str(alias), "--validate-only")[2])

    def test_additional_executable_must_be_explicitly_pinned(self):
        self.evidence["reference"]["executable_sha256"] = "b" * 64
        self.write("observations/mixed.json", self.evidence)
        self.assertEqual(self.cli("--validate-only")[0], 2)
        code, stdout, err = self.cli("--validate-only", "--pin-executable", "b" * 64)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(stdout)["summary"]["reference_cases"], 5)

    def test_archived_catalog_reports_integrity_without_entering_parity_totals(self):
        self.write("lanes.json", {"archived": [{"catalog": str(self.catalog)}]})
        saved = self.write("previous.json", self.comparison())
        with patch.object(replay, "run_candidate", side_effect=AssertionError):
            for args in ([], ["--parity-report", str(saved)], ["--validate-only"]):
                with self.subTest(args=args):
                    code, text, err = self.cli(*args)
                    self.assertEqual((code, err), (0, ""))
                    data = json.loads(text)
                    self.assertFalse(data["candidate_executed"])
                    self.assertEqual(data["summary"], dict(archived_cases=5, reference_cases=5,
                                                           uncompared=5, **replay.counts()))
                    self.assertTrue(all(g["archived_cases"] == g["reference_cases"] for g in data["groups"]))
                    self.assertIn("5 archived", replay.markdown(data))

    def test_unsupported_live_dispatch_may_skip_runtime(self):
        report = self.comparison()
        report.update(candidate=dict(kind="candidate", name="synthetic-ui", candidate_executed=False),
                      summary=dict(replay.counts(), unsupported=1),
                      results=[dict(id="skipped", status="unsupported", reason="no implemented operation")])
        self.assertEqual(replay.checked_results(report, "wasm", live_dispatch=True)["skipped"]["status"], "unsupported")
        with self.assertRaisesRegex(ProtocolError, "target"):
            replay.checked_results(report, "wasm")
        report.update(summary=dict(replay.counts(), matched=1), results=[dict(id="skipped", status="matched")])
        with self.assertRaisesRegex(ProtocolError, "without candidate execution"):
            replay.checked_results(report, "wasm", live_dispatch=True)

    def test_domain_candidate_adapters_route_and_isolate_mixed_suites(self):
        self.add_suite("domain-mixed", [
            ("combat", "combat.strategic_psi.v1", {}),
            ("smax", "smax.manifold_nexus_roster.v1", {}),
            ("legacy", "map.raw_vector_distance.v1", {}),
            ("unknown", "future.unimplemented.v1", {}),
        ])
        routes = []

        def run(command, request, timeout):
            routes.append((command, [c["id"] for c in request["cases"]]))
            return self.response(request, "native")

        with patch.object(compare, "run_probe", side_effect=run):
            data = replay.triage(self.root, suites=["domain-mixed"], target="native")
        self.assertEqual(data["summary"]["reference_cases"], 4)
        self.assertTrue(any("candidate_combat.py --target native" in cmd and ids == ["combat"] for cmd, ids in routes))
        self.assertTrue(any("candidate_smax_ai.py --target native" in cmd and ids == ["smax"] for cmd, ids in routes))
        self.assertTrue(any("glsmac.py --target native" in cmd and ids == ["legacy"] for cmd, ids in routes))
        self.assertTrue(any("glsmac.py --target native" in cmd and ids == ["unknown"] for cmd, ids in routes))


if __name__ == "__main__":
    unittest.main()
