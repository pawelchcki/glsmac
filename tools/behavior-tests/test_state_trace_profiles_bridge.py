"""Asset-free checks on standalone evidence attribution and world checkpoint counts."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from compare import read_json
from protocol import ProtocolError
from state_trace.domain_schemas import DOMAIN_NAMES
from state_trace.profiles import coverage_bridge as bridge
from state_trace.schema import ALGORITHM, REQUIRED_STATE_FIELDS
from test_trace_audit import catalog, record, suite
from trace_catalog import catalog_entries


class CoverageBridgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")

    def test_scopes_and_record_eligibility_follow_bound_algorithms(self):
        case = suite(algorithm="ui.live_scout_combat.v1")
        self.put("cases/simple.json", case)
        self.put("observations/result.json", dict(record(case), repeat=5))
        self.put("active-catalog.json", catalog())
        self.put("old-catalog.json", catalog())
        self.put("lanes.json", {"archived": [{"catalog": "old-catalog.json"}]})
        self.put("rejected/attempt.json", record(case))
        self.put("cases/unknown.json", suite("future", "ui.live_scout_combat.v2"))
        self.put("cases/extension.json", suite("fee", "world.elevation_fee.v1"))
        self.put("observations/fee.json", record(suite("fee", "world.elevation_fee.v1")))
        self.put("cases/no-record.json", suite("unfinished", "combat.basic_strengths.v1"))

        result = bridge.build_report(self.root)
        self.assertEqual(result["standalone_totals"], {"standalone_rows": 2, "helper_catalog_rows": 0, "excluded_rows": 1,
                                                       "unbound_input_cases": 2})
        self.assertEqual(result["state_trace_checkpoints"], 0)
        self.assertEqual(result["unmapped_algorithms"], ["ui.live_scout_combat.v2"])
        self.assertEqual(result["algorithms"]["ui.live_scout_combat.v2"]["scopes"], [])
        self.assertEqual(result["algorithms"]["world.elevation_fee.v1"]["scopes"], ["extension.terrain"])
        for domain in ("presentation", "combat_event"):
            self.assertEqual(result["domains"][domain]["standalone_rows"], 1)
            self.assertEqual(result["domains"][domain]["excluded_rows"], 1)
            self.assertEqual(result["domains"][domain]["v1_profile_checkpoints"], 0)
        self.assertEqual(result["domains"]["combat_event"]["unbound_input_cases"], 1)
        self.assertEqual(result["domains"]["presentation"]["unbound_input_cases"], 0)
        active = next(row for row in result["records"] if row["record"] == "observations/result.json")
        self.assertEqual(active["catalogs"], ["active-catalog.json", "old-catalog.json"])
        self.assertEqual(active["archived_catalogs"], ["old-catalog.json"])
        self.assertFalse(result["candidate_executed"])

        (self.root / "active-catalog.json").unlink()
        archived = bridge.build_report(self.root)
        self.assertEqual(archived["domains"]["combat_event"]["standalone_rows"], 0)
        self.assertEqual(archived["domains"]["combat_event"]["excluded_rows"], 2)

    def test_helper_catalog_subset_uses_active_bindings_and_deduplicates_aliases(self):
        helper = suite("formula", "combat.tactical_strength.v1")
        self.put("cases/simple.json", helper)
        self.put("observations/result.json", record(helper))
        self.put("catalog.json", catalog())
        self.put("combat/reference-catalog.json", catalog())
        self.put("ui/catalog.json", catalog())
        ui = suite("ui", "ui.live_scout_combat.v1")
        self.put("ui/cases/simple.json", ui)
        self.put("ui/observations/result.json", record(ui))
        self.put("loose/cases.json", helper)
        self.put("loose/observations.json", record(helper))

        report = bridge.build_report(self.root)
        row = report["domains"]["combat_event"]
        self.assertEqual((row["helper_catalog_rows"], row["standalone_rows"]), (1, 3))
        self.assertEqual(report["algorithms"]["ui.live_scout_combat.v1"]["helper_catalog_rows"], 0)
        self.assertEqual(report["standalone_totals"]["helper_catalog_rows"], 1)
        self.put("lanes.json", {"archived": [{"catalog": "combat/reference-catalog.json"}]})
        self.assertEqual(bridge.build_report(self.root)["standalone_totals"]["helper_catalog_rows"], 1)
        # A non-helper catalog can keep a record active after its helper alias is archived.
        self.put("another-catalog.json", catalog())
        (self.root / "catalog.json").unlink()
        row = bridge.build_report(self.root)["domains"]["combat_event"]
        self.assertEqual((row["helper_catalog_rows"], row["standalone_rows"]), (0, 3))

    def test_only_validated_world_records_count_typed_legacy_and_absence(self):
        case = suite(algorithm=ALGORITHM, inputs={"fixture": {"test": True}, "actions": [
            {"id": "turn", "kind": "end-turn"}, {"id": "hold", "kind": "hold"}]})
        state = {"players": [{"id": "p1"}], "bases": [], "units": [], "turn": 2,
                 "map": {"width": 4, "height": 2}}
        output = {"checkpoints": [
            {"id": "r1", "after_action": "turn", "state": dict(state, research={"p1": {"science": 1}},
                                                               combat_event={"schema": "combat_event.v1", "events": []})},
            {"id": "r2", "after_action": "hold", "state": state}]}
        evidence = record(case, output)
        self.put("cases/world.json", case)
        self.put("observations/world.json", evidence)
        self.put("rejected/extra.json", evidence)
        # A standalone contract can include identically shaped payloads.
        standalone = suite("standalone", "combat.tactical_strength.v1")
        self.put("cases/strength.json", standalone)
        self.put("observations/strength.json", record(standalone, output))

        result = bridge.build_report(self.root)
        self.assertNotIn(ALGORITHM, result["algorithms"])
        self.assertEqual(result["state_trace_checkpoints"], 2)
        self.assertEqual(result["domains"]["combat_event"], {
            "standalone_rows": 1, "helper_catalog_rows": 0, "excluded_rows": 0, "unbound_input_cases": 0,
            "observed_checkpoints": 1, "v1_profile_checkpoints": 1, "legacy_checkpoints": 0,
            "unobserved_checkpoints": 1,
        })
        research = result["domains"]["research"]
        self.assertEqual((research["legacy_checkpoints"], research["v1_profile_checkpoints"]), (1, 0))
        self.assertEqual(result["domains"]["workshop"]["unobserved_checkpoints"], 2)

        output["checkpoints"][0]["state"]["combat_event"]["events"] = None
        self.put("observations/world.json", record(case, output))
        with self.assertRaisesRegex(ProtocolError, "combat_event"):
            bridge.build_report(self.root)

    def test_chained_scenarios_and_reused_classic_contracts_have_distinct_catalog_scopes(self):
        helper = suite("classic", "technology.acquisition_and_research.v1")
        chain = suite("chain", "chained_scenarios.diplomacy_council.v1")
        for directory, case in (("classic_smac_events", helper), ("chained_scenarios", chain)):
            name = case["cases"][0]["id"]
            cases, observations = f"cases/{name}.json", f"observations/{name}.json"
            self.put(cases, case)
            self.put(observations, record(case))
            self.put(f"{directory}/reference-catalog.json", catalog(case_file=cases, record_file=observations))

        report = bridge.build_report(self.root)
        self.assertEqual(report["unmapped_algorithms"], [])
        self.assertEqual(report["domains"]["research"]["helper_catalog_rows"], 1)
        for scope in ("diplomacy", "council", "probe_event"):
            self.assertEqual(report["domains"][scope]["standalone_rows"], 1)
            self.assertEqual(report["domains"][scope]["helper_catalog_rows"], 0)
        self.assertEqual(report["state_trace_checkpoints"], 0)

    def test_cli_reports_an_active_unmapped_algorithm_and_invalid_evidence(self):
        new = suite("future", "combat.unreviewed.v1")
        observation = record(new)
        self.put("cases/simple.json", new)
        self.put("observations/result.json", observation)
        self.put("catalog.json", catalog())
        args = ["--root", str(self.root)]
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(bridge.main(args), 0)
        self.assertIn("Unmapped contracts: combat.unreviewed.v1", out.getvalue())
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(bridge.main([*args, "--format", "json"]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["algorithms"]["combat.unreviewed.v1"]["standalone_rows"], 1)
        self.assertEqual(result["domains"]["combat_event"]["standalone_rows"], 0)
        self.put("observations/result.json", dict(observation, repeat=1))
        err = StringIO()
        with redirect_stderr(err):
            self.assertEqual(bridge.main(args), 2)
        self.assertIn("at least two", err.getvalue())

    def test_current_catalogs_and_uncataloged_records_have_reviewed_scopes(self):
        # Resolve the current catalogs independently of the bridge's mappings.
        # New contract IDs require an explicit classification even if a related
        # wire version is already present.
        paths = {entry.cases for entry in catalog_entries(bridge.ROOT)}
        catalog_ids = {row["algorithm"] for path in paths for row in read_json(bridge.ROOT / path)["cases"]}
        catalog_ids.discard(ALGORITHM)
        result = bridge.build_report()
        self.assertTrue(catalog_ids)
        self.assertTrue(catalog_ids <= result["algorithms"].keys())
        self.assertEqual(result["unmapped_algorithms"], [])
        known = {
            "diplomacy.council_votes_and_eligibility.v1": ["council"],
            "world.base_mind_control_cost.v1": ["probe_event"],
            "base_lifecycle.ranked_commerce.v1": ["diplomacy"],
            "smax.manifold_nexus_roster.v1": ["social_engineering"],
            "ai.strategy_base_yield.v1": ["ecology", "extension.base_economy"],
            "technology.ai_valuation_and_selection.v1": ["research"],
            "reference.workshop_nerve_gas.v1": ["workshop"],
            "combat_tactical.best_defender.v1": ["combat_event"],
            "map.minimap_pick_locations.v1": ["presentation"],
            "map.custom_grid_dimensions.v1": ["core.map"],
            "score.scenario_objective_count.v1": ["extension.scoring"],
            "planet_events.climate.v1": ["ecology", "council", "extension.terrain"],
            "planet_events.game_rules.v1": ["council", "extension.scoring", "extension.game_rules"],
            "diplomacy.bilateral_treaty_transitions.v1": ["diplomacy"],
            "diplomacy.negotiated_trade.v1": ["diplomacy", "research", "core.map"],
            "probe.field_quote_base_actions_and_theft_scan.v1": ["probe_event", "research"],
            "combat.classic_planetary_atrocity.v1": ["combat_event", "diplomacy"],
            "chained_scenarios.economy.v1": ["social_engineering", "ecology", "extension.base_economy"],
        }
        for algorithm, scopes in known.items():
            self.assertEqual(result["algorithms"][algorithm]["scopes"], scopes, algorithm)
        for algorithm, row in result["algorithms"].items():
            with self.subTest(algorithm=algorithm):
                self.assertTrue(row["scopes"])
                for scope in row["scopes"]:
                    self.assertTrue(scope in DOMAIN_NAMES or scope in {"core." + k for k in REQUIRED_STATE_FIELDS}
                                    or scope.startswith("extension."), scope)
        self.assertEqual(set(result["domains"]), set(DOMAIN_NAMES))
        for domain, row in result["domains"].items():
            with self.subTest(domain=domain):
                self.assertGreater(row["standalone_rows"], 0)
                self.assertLessEqual(row["helper_catalog_rows"], row["standalone_rows"])
                self.assertEqual(row["v1_profile_checkpoints"] + row["legacy_checkpoints"] +
                                 row["unobserved_checkpoints"], result["state_trace_checkpoints"])
        self.assertGreater(result["state_trace_checkpoints"], 0)
        self.assertGreater(result["standalone_totals"]["excluded_rows"], 0)


if __name__ == "__main__":
    unittest.main()
