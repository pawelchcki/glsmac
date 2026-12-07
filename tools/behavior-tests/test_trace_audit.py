"""Asset-free integrity, coverage and discovery tests for the original trace inventory."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from protocol import ProtocolError, fingerprint, probe_request
import trace_audit
from trace_catalog import catalog_entries, validated_pair


SMAX = next(key for key, edition in trace_audit.EXECUTABLE_EDITIONS.items() if edition == "alien-crossfire")
SMAC = next(key for key, edition in trace_audit.EXECUTABLE_EDITIONS.items() if edition == "classic")


def suite(case_id="move", algorithm="map.distance.v1", inputs=None):
    return {"version": 1, "name": "Documentation", "cases": [
        {"id": case_id, "algorithm": algorithm, "input": inputs or {}, "description": "human description"}
    ]}


def record(inputs, output=None, digest=SMAX):
    request = probe_request(inputs)
    return {
        "version": 1, "captured_at": "2026-01-01", "suite_sha256": fingerprint(request),
        "repeat": 2, "reference": {"name": "original", "kind": "original-executable",
                                   "executable_sha256": digest, "adapter_version": 1},
        "observations": [{"id": c["id"], "case_sha256": fingerprint(c), "output": output or {}}
                         for c in request["cases"]],
    }


def catalog(directory=None, case_file="cases/simple.json", record_file="observations/result.json"):
    value = {"version": 1, "references": [
        {"id": "test", "cases": case_file, "observations": record_file}]}
    if directory is not None:
        value["directory"] = directory
    return value


class TraceAuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")

    def test_replay_catalog_discovery_requires_a_populated_root(self):
        for root, message in [(self.root / "absent", "missing behavior-tests directory"),
                              (self.root, "no reference catalogs")]:
            with self.subTest(root=root), self.assertRaisesRegex(ProtocolError, message):
                catalog_entries(root)
        self.put("ui/pending-catalog.json", {"version": 1, "references": []})
        self.assertEqual(catalog_entries(self.root), [])

    def test_failed_reference_status_cannot_be_credited_by_any_report(self):
        sample = suite()
        self.put("cases/simple.json", sample)
        self.put("catalog.json", catalog())
        entry, = catalog_entries(self.root)
        for status in ("unsupported", "error", "errors"):
            self.put("observations/result.json", record(sample, {"status": status}))
            with self.subTest(status=status):
                with self.assertRaisesRegex(ProtocolError, "move: failed reference status"):
                    validated_pair(self.root, entry)
                with self.assertRaisesRegex(ProtocolError, "move: failed reference status"):
                    trace_audit.audit(self.root)

    def test_scans_flat_and_nested_suites_pending_and_historical_catalogs(self):
        sample = suite()
        self.put("ui/cases/simple.json", sample)
        self.put("ui/observations/result.json", record(sample))
        self.put("ui/pending-catalog.json", catalog())
        self.put("pilots-catalog.json", catalog("ui"))
        self.put("ui/cases/unobserved.json", suite("unfinished"))
        self.put("diplomacy/contacts-cases.json", sample)
        self.put("diplomacy/smac-gog-classic-contacts.json", record(sample, digest=SMAC))
        # An archived copy and a draft still require exact case bindings.
        for directory in ("ui/reference-archives/pilot", "ui/reference-drafts"):
            self.put(f"{directory}/cases.json", sample)
            self.put(f"{directory}/observations.json", record(sample))
        self.put("ui/reference-archives/pilot/run-a.json", {
            "kind": "actual-original-context-archive", "version": 1, "source_artifact_directory": "private",
            "executable_sha256": SMAX, "adapter_sha256": "a" * 64, "observations": []})
        self.put("ui/reference-drafts/visual-observations-v1.json", {"scope": "partial", "runs": []})
        self.put(".build/replay/observations/bad.json", {})
        result = trace_audit.audit(self.root)
        self.assertEqual(result["case_suites"], 5)
        self.assertEqual(result["observation_files_by_edition"], {"classic": 1, "alien-crossfire": 3})
        self.assertEqual(result["algorithm_families"]["map"], {"observed": 2, "unobserved": 1, "excluded": 2})
        self.assertEqual(result["unbound_archived_runs"], ["ui/reference-archives/pilot/run-a.json"])
        self.assertEqual(result["unbound_case_suites"][0]["suite"], "ui/cases/unobserved.json")
        self.assertEqual(result["unbound_diagnostics"], ["ui/reference-drafts/visual-observations-v1.json"])
        self.assertFalse(result["candidate_executed"])

    def test_root_relative_reference_catalog_precedence_and_case_inventory(self):
        sample = suite()
        self.put("cases/simple.json", sample)
        self.put("observations/result.json", record(sample))
        self.put("future/nested/reference-catalog.json", catalog())
        # A local copy with the same relative name is independent evidence.
        local = suite("local")
        self.put("future/nested/cases/simple.json", local)
        self.put("future/nested/observations/result.json", record(local, digest=SMAC))
        active = []
        report = trace_audit.audit(self.root, on_record=lambda row, req, data, outputs:
                                  active.append((row["suite"], list(outputs), data["repeat"])))
        self.assertEqual(report["records"][1]["catalogs"], ["future/nested/reference-catalog.json"])
        self.assertEqual(report["uncataloged_records"], ["future/nested/observations/result.json"])
        self.assertEqual(active, [("future/nested/cases/simple.json", ["local"], 2),
                                  ("cases/simple.json", ["move"], 2)])
        self.assertEqual(report["case_suite_inventory"][0], {
            "suite": "cases/simple.json", "status": "observed", "algorithms": {"map.distance.v1": 1}})
        (self.root / "cases/simple.json").unlink()
        with self.assertRaisesRegex(ProtocolError, "missing case suite"):
            trace_audit.audit(self.root)

    def test_duplicate_inputs_catalog_memberships_and_repeat_counts(self):
        sample = suite()
        self.put("cases/simple.json", sample)
        self.put("cases/unlisted.json", dict(sample, name="Same normalized inputs"))
        self.put("observations/result.json", dict(record(sample), repeat=5))
        self.put("future/reference-catalog.json", catalog())
        self.put("historical-catalog.json", catalog())
        self.put("lanes.json", {"archived": [{"catalog": "historical-catalog.json"}]})
        report = trace_audit.audit(self.root)
        digest = fingerprint(probe_request(sample))
        self.assertEqual(report["duplicate_suite_files"], {digest: ["cases/simple.json", "cases/unlisted.json"]})
        self.assertEqual(report["duplicate_catalog_suite_ids"], {"test": [
            "future/reference-catalog.json", "historical-catalog.json"]})
        self.assertEqual(report["unbound_case_suites"], [
            {"suite": "cases/unlisted.json", "cases": 1, "status": "unobserved"}])
        self.assertEqual(report["files_by_verified_repeat_count"], {"5": 1})
        self.assertEqual(report["executables"][SMAX], {"edition": "alien-crossfire", "executable": "terranx.exe",
                                                       "files": 1, "excluded_cases": 0, "active_cases": 1})

    def test_other_executable_requires_an_independent_pin(self):
        sample = suite(inputs={"executable": "other.exe"})
        self.put("cases/simple.json", sample)
        digest = "d" * 64
        self.put("observations/result.json", record(sample, digest=digest))
        with self.assertRaisesRegex(ProtocolError, "unrecognized executable"):
            trace_audit.audit(self.root)
        with self.assertRaisesRegex(ProtocolError, "invalid executable pin"):
            trace_audit.audit(self.root, additional_pins=["d"])
        result = trace_audit.audit(self.root, additional_pins=[digest])
        self.assertEqual(result["executables"], {digest: {"edition": "other", "executable": None,
                                                          "files": 1, "active_cases": 1, "excluded_cases": 0}})

    def test_catalog_requires_its_exact_bound_pair(self):
        original = suite()
        other = suite("other")
        self.put("ui/cases/simple.json", original)
        self.put("ui/cases/other.json", other)
        self.put("ui/catalog.json", catalog())
        with self.assertRaisesRegex(ProtocolError, "missing case suite|missing.*observation"):
            trace_audit.audit(self.root)
        self.put("ui/observations/result.json", record(other))
        with self.assertRaisesRegex(ProtocolError, "suite_sha256 conflicts"):
            trace_audit.audit(self.root)
        self.put("ui/catalog.json", catalog(directory="../.."))
        with self.assertRaisesRegex(ProtocolError, "invalid catalog directory"):
            trace_audit.audit(self.root)
        self.put("ui/catalog.json", catalog(record_file="../observations/result.json"))
        with self.assertRaisesRegex(ProtocolError, "invalid or reused"):
            trace_audit.audit(self.root)

    def test_flat_record_cannot_change_its_role_by_replacing_the_envelope(self):
        sample = suite()
        # A new collection uses the same conventions without registration.
        self.put("orbital/distance-cases.json", sample)
        for value in (sample, catalog(), {}):
            with self.subTest(value=value):
                self.put("orbital/smacx-gog-2.0-distance.json", value)
                with self.assertRaisesRegex(ProtocolError, "missing or invalid suite_sha256"):
                    trace_audit.audit(self.root)

    def test_rejects_stale_unknown_or_partial_records(self):
        sample = suite()
        self.put("cases/simple.json", sample)
        rows = [
            ("suite_sha256", "0" * 64, "missing or ambiguous"),
            ("repeat", 1, "at least two"), ("repeat", True, "at least two"),
            ("observations", [], "missing observations"),
            ("observations", [dict(record(sample)["observations"][0], case_sha256="b" * 64)], "inputs changed"),
            ("reference", dict(record(sample)["reference"], executable_sha256="a" * 64), "unrecognized executable"),
            ("reference", dict(record(sample)["reference"], edition="classic"), "edition conflicts"),
            ("reference", dict(record(sample)["reference"], executable="terran.exe"), "executable conflicts"),
            ("reference", dict(record(sample)["reference"], kind="candidate"), "original-executable"),
        ]
        for key, value, reason in rows:
            with self.subTest(key=key, reason=reason):
                self.put("observations/result.json", dict(record(sample), **{key: value}))
                with self.assertRaisesRegex(ProtocolError, reason):
                    trace_audit.audit(self.root)
        # Entirely replacing an observation with a case file must also fail.
        self.put("observations/result.json", sample)
        with self.assertRaisesRegex(ProtocolError, "suite_sha256"):
            trace_audit.audit(self.root)

    def test_orphan_or_swapped_loose_observations(self):
        sample = suite()
        self.put("combat/examples-cases.json", sample)
        self.put("diplomacy/smacx-gog-2.0-example.json", record(sample))
        with self.assertRaisesRegex(ProtocolError, "missing or ambiguous"):
            trace_audit.audit(self.root)
        (self.root / "diplomacy/smacx-gog-2.0-example.json").unlink()
        self.put("ui/cases/first.json", sample)
        self.put("ui/cases/second.json", suite("different"))
        self.put("ui/observations/smacx-gog-2.0-second.json", record(sample))
        with self.assertRaisesRegex(ProtocolError, "conflicts with named case file"):
            trace_audit.audit(self.root)

    def test_flat_folder_records_must_match_their_named_suites(self):
        first, second = suite("alpha"), suite("beta")
        self.put("combat/alpha-cases.json", first)
        self.put("combat/beta-cases.json", second)
        for name in ("smacx-gog-2.0-alpha.json", "alpha-observations.json"):
            with self.subTest(name=name):
                self.put("combat/" + name, record(second))
                with self.assertRaisesRegex(ProtocolError, "conflicts with named case file"):
                    trace_audit.audit(self.root)
                (self.root / "combat" / name).unlink()

    def test_all_pending_suites_may_be_promoted(self):
        self.put("ui/cases/test.json", suite())
        self.put("ui/pending-catalog.json", {"version": 1, "references": []})
        self.assertEqual(trace_audit.audit(self.root)["catalogs"], {"ui/pending-catalog.json": 0})

    def test_rejects_conflicting_pinned_editions(self):
        for inputs, adapter, filename in [
            ({"executable": "terran.exe"}, "original", "result.json"),
            ({"fixture": {"edition": "classic"}}, "original", "result.json"),
            ({}, "smac-classic-original-ui", "result.json"),
            ({}, "original", "smac-gog-classic-test.json"),
        ]:
            with self.subTest(inputs=inputs, adapter=adapter, filename=filename):
                sample = suite(inputs=inputs)
                self.put("cases/simple.json", sample)
                data = record(sample)
                data["reference"]["name"] = adapter
                self.put("observations/" + filename, data)
                with self.assertRaisesRegex(ProtocolError, "conflicts with"):
                    trace_audit.audit(self.root)
                (self.root / "observations" / filename).unlink()

    def test_state_domain_coverage_counts_payloads_and_excludes_rejected_evidence(self):
        inputs = suite(algorithm="game.state_trace.v1", inputs={
            "fixture": {"seed": 1}, "actions": [{"id": "wait", "kind": "wait"}]})
        state = {"players": [{"id": "p1"}], "bases": [], "units": [], "turn": 1,
                 "map": {"width": 4, "height": 2}, "combat_event": {"schema": "combat_event.v1", "events": []}}
        point = {"id": "done", "after_action": "wait", "state": state}
        data = record(inputs, {"checkpoints": [point]})
        self.put("state_trace/cases/simple.json", inputs)
        self.put("state_trace/observations/result.json", data)
        self.put("state_trace/rejected/test/results.json", data)
        result = trace_audit.audit(self.root)
        self.assertEqual(result["state_trace_checkpoints"], 1)
        self.assertEqual(result["domains"]["combat_event"], {
            "observed_checkpoints": 1, "v1_profile_checkpoints": 1, "unobserved_checkpoints": 0})
        self.assertEqual(result["domains"]["research"]["unobserved_checkpoints"], 1)
        point["coverage"] = {"combat_event": False}
        self.put("state_trace/observations/result.json", data)
        with self.assertRaisesRegex(ProtocolError, "unobserved"):
            trace_audit.audit(self.root)

    def test_frozen_json_bytes_and_missing_record(self):
        sample = suite()
        inputs = Path("state_trace/cases/simple.json")
        observed = Path("state_trace/observations/result.json")
        manifest = Path("state_trace/demo-reference-manifest.json")
        self.put(inputs, sample)
        self.put(observed, record(sample))
        files = {path.relative_to(manifest.parent).as_posix(): hashlib.sha256((self.root / path).read_bytes()).hexdigest()
                 for path in (inputs, observed)}
        self.put(manifest, {"version": 1, "files": files})
        self.assertEqual(trace_audit.audit(self.root)["reference_manifest_json_bindings"][str(manifest)], 2)
        (self.root / observed).write_bytes((self.root / observed).read_bytes() + b"\n")
        with self.assertRaisesRegex(ProtocolError, "frozen JSON SHA-256 mismatch"):
            trace_audit.audit(self.root)
        (self.root / observed).unlink()
        with self.assertRaisesRegex(ProtocolError, "missing or external frozen JSON file"):
            trace_audit.audit(self.root)
        self.put(manifest, {"version": 1, "files": {"../outside.json": "0" * 64}})
        with self.assertRaisesRegex(ProtocolError, "invalid frozen file binding"):
            trace_audit.audit(self.root)

    def test_historical_catalog_records_stay_out_of_coverage(self):
        sample = suite()
        self.put("cases/simple.json", sample)
        self.put("observations/result.json", record(sample))
        self.put("old-catalog.json", catalog())
        self.put("lanes.json", {"archived": [{"catalog": "old-catalog.json"}]})
        self.assertEqual(trace_audit.audit(self.root)["algorithm_families"]["map"]["excluded"], 1)

    def test_raw_archives_cannot_hide_damaged_records_or_unknown_executables(self):
        sample = suite()
        self.put("ui/reference-archives/test/cases.json", sample)
        path = "ui/reference-archives/test/observations.json"
        value = dict(record(sample), kind="actual-original-context-archive", repeat=1)
        self.put(path, value)
        with self.assertRaisesRegex(ProtocolError, "record fields"):
            trace_audit.audit(self.root)
        del value["suite_sha256"]
        self.put(path, value)
        with self.assertRaisesRegex(ProtocolError, "unbound archive fields"):
            trace_audit.audit(self.root)
        self.put(path, {"kind": "actual-original-context-archive", "version": 1,
                        "source_artifact_directory": "private", "observations": [],
                        "executable_sha256": "c" * 64, "adapter_sha256": "b" * 64})
        with self.assertRaisesRegex(ProtocolError, "unrecognized archived executable"):
            trace_audit.audit(self.root)

    def test_corrupted_archive_catalog_declarations(self):
        self.put("cases/test.json", suite())
        for data in ({}, {"archived": [False]}, {"archived": [{"catalog": "missing.json"}]}):
            with self.subTest(data=data):
                self.put("lanes.json", data)
                with self.assertRaisesRegex(ProtocolError, "lanes.json"):
                    trace_audit.audit(self.root)

    def test_cli_json_markdown_and_error_status(self):
        self.put("cases/example.json", suite())
        for fmt in ("json", "markdown"):
            with self.subTest(fmt=fmt), redirect_stdout(StringIO()) as out:
                self.assertEqual(trace_audit.main(["--root", str(self.root), "--format", fmt]), 0)
                if fmt == "json":
                    self.assertEqual(json.loads(out.getvalue())["observation_files"], 0)
                else:
                    self.assertIn("| State domain |", out.getvalue())
                    self.assertIn("cases/example.json", out.getvalue())
        (self.root / "cases/example.json").write_text('{"cases":[],"cases":[]}', encoding="utf-8")
        with redirect_stderr(StringIO()) as err:
            self.assertNotEqual(trace_audit.main(["--root", str(self.root)]), 0)
            self.assertIn("duplicate JSON field", err.getvalue())


if __name__ == "__main__":
    unittest.main()
