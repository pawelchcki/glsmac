"""Asset-free tests for contract discovery, observation denominators and wire layouts."""

import json
from pathlib import Path
import tempfile
import unittest

import contract_registry as registry
from protocol import ProtocolError
from test_trace_audit import SMAC, SMAX, catalog, record, suite


def write_json(root, relative, value):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


class ContractRegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def bind(self, location, name, request, evidence):
        cases = f"cases/{name}.json"
        observations = f"observations/{name}.json"
        write_json(self.root, cases, request)
        write_json(self.root, observations, evidence)
        write_json(self.root, location, catalog(case_file=cases, record_file=observations))

    def test_registration_counts_each_case_hash_and_record_at_its_own_scope(self):
        algorithm = "map.vector_distance.v1"
        request = suite("east", algorithm, {"x": 2})
        self.bind("catalog.json", "sample", request, dict(record(request, {"tiles": 2}), repeat=5))
        write_json(self.root, "future/reference-catalog.json",
                   catalog(case_file="cases/sample.json", record_file="observations/sample.json"))
        self.bind("classic/reference-catalog.json", "classic", request, record(request, {"tiles": 2}, SMAC))
        self.bind("old-catalog.json", "old", request, record(request, {"retired_projection": True}))
        write_json(self.root, "lanes.json", {"archived": [{"catalog": "old-catalog.json"}]})
        write_json(self.root, "ui/cases/pending.json", suite("unfinished", "ui.pending.v1"))

        result = registry.build_registry(self.root)
        self.assertEqual(set(result["contracts"]), {algorithm})
        row = result["contracts"][algorithm]
        self.assertEqual(set(row["catalogs"]), {"catalog.json", "classic/reference-catalog.json",
                                                "future/reference-catalog.json", "old-catalog.json"})
        self.assertEqual((row["case_count"], row["observation_count"], row["excluded_observation_count"]), (1, 2, 1))
        self.assertEqual((row["domain"], row["status"], row["candidate_adapter"]), ("map", "implemented", "glsmac.py"))
        self.assertEqual(set(row["editions"]), {"alien-crossfire", "classic"})
        self.assertTrue(row["paired"])
        self.assertEqual(row["shared_inputs"], 1)
        self.assertEqual(row["output_variants"], [{"fields": {"tiles": "int"}, "observations": 2}])
        self.assertFalse(row["heldout"])

    def test_shared_input_pairing_uses_typed_payload_independently_of_case_ids(self):
        algo = "future.movement.v2"
        for name, edition, case_id, value in (("smax", SMAX, "first", 1), ("classic", SMAC, "first", True)):
            request = suite(case_id, algo, {"angle": value})
            self.bind(f"{name}/reference-catalog.json", name, request, record(request, digest=edition))
        result = registry.build_registry(self.root)
        row = result["contracts"][algo]
        self.assertFalse(row["paired"])
        self.assertEqual(row["shared_inputs"], 0)
        self.assertEqual(row["input_fields"], {"angle": ["bool", "int"]})
        self.assertEqual(registry.query(result, edition="paired")["contracts"], {})

        request = suite("another-id", algo, {"angle": 1})
        self.bind("classic/reference-catalog.json", "classic", request, record(request, digest=SMAC))
        row = registry.build_registry(self.root)["contracts"][algo]
        self.assertEqual((row["case_count"], row["shared_inputs"], row["paired"]), (2, 1, True))

    def test_only_matched_complete_layouts_validate_including_exact_python_types(self):
        algo = "ui.sample.v1"
        request = suite("waiting", algo, {"action": "open"})
        request["cases"].append({"id": "confirmed", "algorithm": algo, "input": {"action": "finish"}})
        evidence = record(request)
        evidence["observations"][0]["output"] = {"items": None, "count": 0}
        evidence["observations"][1]["output"] = {"items": ["yes"], "code": 1}
        self.bind("catalog.json", "variants", request, evidence)
        result = registry.build_registry(self.root)
        variants = result["contracts"][algo]["output_variants"]
        self.assertEqual(len(variants), 2)
        self.assertEqual(sum(v["observations"] for v in variants), 2)
        for valid in ({"items": None, "count": 5}, {"items": [], "code": 9}):
            self.assertIsNone(registry.validate_candidate_response(algo, valid, registry=result))
        bad_outputs = [
            {}, [], {"items": None}, {"items": None, "count": True}, {"items": None, "count": 0.0},
            {"items": None, "code": 2}, {"items": [], "count": 0}, {"items": [], "count": 0, "code": 1},
            {"items": ("yes",), "code": 1}, {"items": [float("nan")], "code": 1},
        ]
        for output in bad_outputs:
            with self.subTest(output=output), self.assertRaises(ProtocolError):
                registry.validate_candidate_response(algo, output, registry=result)
        with self.assertRaises(ProtocolError):
            registry.validate_candidate_response("ui.missing.v1", {}, registry=result)

    def test_heldout_and_edition_filters_intersect_without_confusing_blind_research(self):
        for name, algorithm, edition in (("research-final-blind-validation", "future.cost.v1", SMAC),
                                         ("initial-blind-priorities", "ui.initial_blind_priorities.v1", SMAX),
                                         ("heldout-stress-combat", "combat.sample.v2", SMAX)):
            request = suite(name, algorithm, {"x": 1})
            self.bind(f"{name}/reference-catalog.json", name, request, record(request, digest=edition))
        result = registry.build_registry(self.root)
        self.assertEqual(result["contracts"]["future.cost.v1"]["status"], "original-only")
        self.assertEqual(result["contracts"]["future.cost.v1"]["heldout_suites"],
                         ["cases/research-final-blind-validation.json"])
        self.assertFalse(result["contracts"]["ui.initial_blind_priorities.v1"]["heldout"])
        filtered = registry.query(result, domain="future", edition="terran.exe",
                                  only_unimplemented=True, only_with_heldout=True)
        self.assertEqual(set(filtered["contracts"]), {"future.cost.v1"})
        filtered = registry.query(result, edition="smax", only_unimplemented=True, only_with_heldout=True)
        self.assertEqual(set(filtered["contracts"]), {"combat.sample.v2"})
        self.assertEqual(json.loads(registry.render(filtered, "json")), filtered)
        for fmt in ("markdown", "text"):
            self.assertIn("combat.sample.v2", registry.render(filtered, fmt))
            self.assertNotIn("future.cost.v1", registry.render(filtered, fmt))
        self.assertEqual(len(result["contracts"]), 3)

    def test_excluded_only_record_never_supplies_an_active_candidate_layout(self):
        algorithm = "future.retired.v1"
        request = suite("old", algorithm)
        self.bind("old-catalog.json", "old-held-out", request, record(request, {"value": 4}))
        write_json(self.root, "lanes.json", {"archived": [{"catalog": "old-catalog.json"}]})
        result = registry.build_registry(self.root)
        row = result["contracts"][algorithm]
        self.assertEqual((row["case_count"], row["observation_count"], row["excluded_observation_count"]), (0, 0, 1))
        self.assertEqual(row["excluded_output_variants"], [{"fields": {"value": "int"}, "observations": 1}])
        self.assertEqual((row["editions"], row["output_variants"], row["heldout"]), ([], [], False))
        with self.assertRaises(ProtocolError):
            registry.validate_candidate_response(algorithm, {"value": 4}, registry=result)

    def test_per_case_holdouts_and_failed_candidate_status(self):
        request = suite("ordinary", "ui.regular.v1")
        request["cases"].append({"id": "sample", "algorithm": "ui.sample.v1", "input": {},
                                 "description": "Held-out test for the alternate layout."})
        self.bind("catalog.json", "mixed", request, record(request, {"status": "ok", "payload": []}))
        result = registry.build_registry(self.root)
        self.assertEqual(set(registry.query(result, only_with_heldout=True)["contracts"]), {"ui.sample.v1"})
        for value in ({"status": "unsupported", "payload": []}, {"status": "error", "payload": []},
                      {"status": "ok", "payload": [{4: "value"}]}):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                registry.validate_candidate_response("ui.sample.v1", value, registry=result)

    def test_provenance_failure_does_not_leave_a_queryable_contract(self):
        request = suite()
        self.bind("catalog.json", "broken", request, dict(record(request), repeat=1))
        with self.assertRaisesRegex(ProtocolError, "at least two"):
            registry.build_registry(self.root)

    def test_small_published_ui_suites_with_metadata_only_holdouts(self):
        root = Path(__file__).resolve().parent
        ui_catalog = json.loads((root / "ui/catalog.json").read_bytes())
        names = {"former-work-basic", "colony-join-mixed", "unit-selection-held-turn"}
        refs = [row for row in ui_catalog["references"] if row["id"] in names]
        self.assertEqual({row["id"] for row in refs}, names)
        write_json(self.root, "ui/catalog.json", {"version": 1, "references": refs})
        for row in refs:
            for field in ("cases", "observations"):
                path = Path("ui") / row[field]
                write_json(self.root, path, json.loads((root / path).read_bytes()))
        result = registry.build_registry(self.root)
        heldout = registry.query(result, only_with_heldout=True)["contracts"]
        self.assertEqual(set(heldout), {"game.former_work.v1", "game.colony_join_base.v1"})
        self.assertIn("ui/cases/former-work-basic.json", heldout["game.former_work.v1"]["heldout_suites"])
        self.assertIn("ui/cases/colony-join-mixed.json", heldout["game.colony_join_base.v1"]["heldout_suites"])


if __name__ == "__main__":
    unittest.main()
