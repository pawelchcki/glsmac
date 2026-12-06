"""Asset-free tests for denominators, adapter attribution, scopes and report formats."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from test_trace_audit import SMAC, SMAX, catalog, record, suite
from trace_catalog import catalog_entries
import trace_coverage_report as report


class CoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def put(self, path, data):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_hashes_records_editions_and_catalog_aliases_have_distinct_denominators(self):
        inputs = suite(algorithm="map.vector_distance.v1")
        self.put("cases/simple.json", inputs)
        self.put("observations/result.json", record(inputs))
        self.put("observations/classic.json", dict(record(inputs, digest=SMAC), repeat=5))
        self.put("catalog.json", catalog())
        self.put("combat/reference-catalog.json", catalog())
        self.put("superseded-catalog.json", catalog())
        self.put("lanes.json", {"archived": [{"catalog": "superseded-catalog.json"}]})
        # The same case reappears in another physical suite, with different documentation.
        self.put("loose/cases.json", dict(inputs, name="Second description"))
        self.put("loose/observations.json", record(inputs))
        self.put("ui/reference-drafts/cases.json", inputs)
        self.put("ui/reference-drafts/observations.json", record(inputs))
        result = report.coverage(self.root)
        totals = result["summary"]
        self.assertEqual(totals["total_contracts"], 1)
        self.assertEqual(totals["repeat_verified_cases"], 1)
        self.assertEqual(totals["repeat_verified_observations"], 3)
        self.assertEqual(totals["observed_suite_cases"], 2)
        self.assertEqual(totals["excluded_observations"], 1)
        self.assertEqual(totals["candidate_implemented_contracts"], 1)
        self.assertEqual(result["domains"]["map"], totals)
        self.assertFalse(result["candidate_executed"])
        self.assertEqual(result["executables"][SMAC]["active_cases"], 1)
        self.assertEqual(result["executables"][SMAX]["excluded_cases"], 1)
        self.assertEqual(result["catalogs"]["catalog.json"], result["catalogs"]["combat/reference-catalog.json"])
        self.assertEqual(result["catalogs"]["superseded-catalog.json"]["excluded_observations"], 1)
        self.assertEqual(result["catalogs"]["superseded-catalog.json"]["repeat_verified_observations"], 0)
        self.assertEqual(result["uncataloged"]["repeat_verified_observations"], 2)
        self.assertEqual(result["contracts"]["map.vector_distance.v1"]["candidate_adapter"], "glsmac.py")
        self.assertEqual(result["contracts"]["map.vector_distance.v1"]["case_suites"], 3)

    def test_original_only_case_gaps_archives_and_candidate_regressions(self):
        inputs = suite(algorithm="ui.new_modal.v1")
        self.put("ui/cases/simple.json", inputs)
        self.put("ui/observations/result.json", record(inputs))
        script = {"id": "browser-test", "script": "GLSMAC_data/tests/browser_test.gls.js",
                  "domains": ["ui", "ux"], "evidence": "glsmac-regression"}
        self.put("ui/catalog.json", dict(catalog(), suites=[script]))
        self.put("state_trace/cases/open.json", suite("unfinished", "ui.pending.v1"))
        old = suite("old", "economy.old.v1")
        self.put("cases/simple.json", old)
        self.put("observations/result.json", record(old))
        self.put("old-catalog.json", catalog())
        self.put("lanes.json", {"archived": [{"catalog": "old-catalog.json"}]})
        result = report.coverage(self.root)
        counts = result["summary"]
        self.assertEqual(counts["total_contracts"], 3)
        self.assertEqual(counts["candidate_implemented_contracts"], 0)
        self.assertEqual(counts["original_only_contracts"], 1)
        self.assertEqual(counts["unobserved_contracts"], 1)
        self.assertEqual(counts["excluded_only_contracts"], 1)
        self.assertEqual(result["catalogs"]["old-catalog.json"]["repeat_verified_observations"], 0)
        self.assertEqual(result["contracts"]["ui.new_modal.v1"]["status"], "original_only")
        self.assertEqual(result["regression_suites"]["ui/catalog.json"][0]["id"], "browser-test")
        self.assertEqual(result["domains"]["economy"]["repeat_verified_cases"], 0)

    def test_profile_adoption_accounts_for_v1_legacy_absent_and_rejected(self):
        base = dict(turn=1, map=dict(width=4, height=2), players=[{"id": "p1"}], bases=[], units=[])
        legacy = {"p1": {"science": 1}}
        tagged = {"schema": "research.v1", "players": {"p1": {"target_id": -1, "accumulated": 0,
                  "owned_tech_ids": [], "mode": "blind", "available_tech_ids": []}}}
        for name, research in [("typed", tagged), ("earlier", legacy), ("absent", None)]:
            inputs = suite(name, "game.state_trace.v1", {"fixture": {"seed": 1}, "actions": [{"id": "wait", "kind": "wait"}]})
            state = dict(base, research=research) if research is not None else base
            state = dict(state, combat_event={"schema": "combat_event.v1", "events": []})
            evidence = record(inputs, {"checkpoints": [{"id": "done", "after_action": "wait", "state": state}]})
            self.put(f"state_trace/cases/{name}.json", inputs)
            self.put(f"state_trace/observations/{name}.json", evidence)
            if name == "typed":
                self.put("state_trace/rejected/test/results.json", evidence)
        result = report.coverage(self.root)
        self.assertEqual(result["state_trace_checkpoints"], 3)
        profiles = result["state_trace_domain_profiles"]
        self.assertEqual(profiles["research"], dict(adoption="mixed", legacy_checkpoints=1,
            v1_profile_checkpoints=1, observed_checkpoints=2, unobserved_checkpoints=1))
        self.assertEqual(profiles["combat_event"]["adoption"], "v1_only")
        self.assertEqual(profiles["social_engineering"]["adoption"], "unobserved")

    def test_cli_is_deterministic_and_rejects_broken_provenance(self):
        inputs = suite()
        self.put("cases/simple.json", inputs)
        self.put("observations/result.json", record(inputs))
        for fmt in ("json", "markdown"):
            rendered = []
            for _ in range(2):
                with redirect_stdout(StringIO()) as out:
                    self.assertEqual(report.main(["--root", str(self.root), "--format", fmt]), 0)
                rendered.append(out.getvalue())
            self.assertEqual(*rendered)
            if fmt == "json":
                self.assertEqual(json.loads(rendered[0])["summary"]["repeat_verified_cases"], 1)
            else:
                self.assertIn("map.distance.v1", rendered[0])
                self.assertIn("terranx.exe", rendered[0])
        self.put("observations/result.json", dict(record(inputs), repeat=1))
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertNotEqual(report.main(["--root", str(self.root)]), 0)
        self.assertFalse(out.getvalue())
        self.assertIn("at least two", err.getvalue())

    def test_all_release_algorithms_identify_an_existing_candidate_adapter(self):
        for name in ("catalog.json", "ui/catalog.json", "economy/catalog.json"):
            for entry in catalog_entries(report.ROOT, [name]):
                inputs = json.loads((report.ROOT / entry.cases).read_bytes())
                for algorithm in {case["algorithm"] for case in inputs["cases"]}:
                    with self.subTest(algorithm=algorithm):
                        self.assertTrue((report.ROOT / report.ADAPTERS[algorithm]).is_file())
        self.assertNotIn("game.natural_first_city_source_controls.v1", report.ADAPTERS)
        self.assertNotIn("presentation.trace.v1", report.ADAPTERS)

    def test_domain_adapters_are_registered_in_coverage_and_replay_routing(self):
        import domain_adapters
        import replay_diff

        self.assertIs(replay_diff.DOMAIN_ADAPTERS, domain_adapters.DOMAIN_ADAPTERS)
        self.assertEqual(len(domain_adapters.DOMAIN_ADAPTERS), 82)
        for algorithm, adapter in domain_adapters.DOMAIN_ADAPTERS.items():
            with self.subTest(algorithm=algorithm):
                self.assertEqual(report.ADAPTERS.get(algorithm), adapter)
                self.assertTrue((report.ROOT / adapter).is_file())
        self.assertEqual(report.ADAPTERS["combat.tactical_strength.v1"], "candidate_tactical_combat.py")


if __name__ == "__main__":
    unittest.main()
