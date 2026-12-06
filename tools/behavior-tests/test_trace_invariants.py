"""Asset-free provenance, schema and metamorphic regression tests."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest

from protocol import ProtocolError
from test_trace_audit import SMAC, SMAX, record
import trace_invariants as inv


def observation(case_id, data, output, algorithm="map.distance.v1"):
    return {"id": case_id, "input": data, "algorithm": algorithm}, output


class InvariantTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")

    def suite(self, name, edition, rows, directory=""):
        suite = {"version": 1, "cases": [case for case, _ in rows]}
        evidence = record(suite, digest=edition)
        for row, (_, output) in zip(evidence["observations"], rows):
            row["output"] = output
        base = Path(directory)
        self.put(base / "cases" / f"{name}.json", suite)
        path = base / "observations" / f"{name}.json"
        self.put(path, evidence)
        return path, evidence

    def test_pairs_by_contract_and_complete_typed_input_across_suites(self):
        inputs = {"y": 2, "x": True}
        result = {"locations": [{"id": 0, "observed": True}]}
        self.suite("classic", SMAC, [
            observation("classic-a", inputs, result),
            observation("again", dict(reversed(list(inputs.items()))), result),
            observation("different-algorithm", inputs, result, "different"),
            observation("different-type", {"y": 2, "x": 1}, result)])
        self.suite("expansion", SMAX, [
            observation("other-id", inputs, result),
            observation("classic-a", {"x": 1.0, "y": 2}, result)], "loose")
        report = inv.verify(self.root)
        self.assertTrue(report["passed"], report["examples"])
        self.assertEqual(report["cross_edition"]["summary"], {
            "shared_inputs": 1, "paired_classic_cases": 2, "equal": 2, "documented_differences": 0,
            "unexpected_differences": 0, "ambiguous": 0, "classic_unpaired": 2, "smax_unpaired": 1})
        self.assertEqual(report["record_files_checked"], 2)
        self.assertFalse(report["candidate_executed"])

    def test_compares_nested_types_and_catches_ambiguous_pairs(self):
        self.suite("classic", SMAC, [observation("id", {}, {"v": [True]})])
        self.suite("expansion", SMAX, [observation("other-id", {}, {"v": [1]})])
        report = inv.verify(self.root)
        self.assertEqual(report["violations"], {"edition_pair": 1})
        self.assertEqual(report["cross_edition"]["summary"]["unexpected_differences"], 1)
        self.suite("extra", SMAX, [observation("alias", {}, {"v": [True]})], "loose")
        report = inv.verify(self.root)
        self.assertEqual(report["cross_edition"]["summary"]["ambiguous"], 1)
        self.assertEqual(report["cross_edition"]["summary"]["equal"], 0)

    def test_schema_keys_and_types_are_checked_across_files_including_excluded(self):
        self.suite("alpha", SMAX, [observation("c", {"x": 0}, {"x": 1})])
        self.suite("beta", SMAC, [observation("c", {"x": 1}, {"x": True}),
                                  observation("d", {"x": 2}, {"y": 1})], "collection/rejected/attempt")
        report = inv.verify(self.root)
        self.assertFalse(report["passed"])
        self.assertFalse(report["literal_schema_uniformity"])
        self.assertEqual(len(report["schema_variants"]["map.distance.v1"]["shapes"]), 3)
        self.assertEqual(report["excluded_cases_checked"], 2)
        self.assertEqual(report["cross_edition"]["summary"]["paired_classic_cases"], 0)

    def test_declared_variants_reported_and_bound_to_their_conditions(self):
        algorithm = "ui.classic_dogpile_home_slots.v1"
        path, evidence = self.suite("dogpile", SMAC, [
            observation("plain", {}, {"checkpoints": []}, algorithm),
            observation("seeded", {"seed": 1}, {"checkpoints": [], "seed_readback": {}}, algorithm)])
        report = inv.verify(self.root)
        self.assertTrue(report["passed"])
        self.assertFalse(report["literal_schema_uniformity"])
        self.assertFalse(inv.verify(self.root, strict_uniform=True)["passed"])
        self.assertIn("ui/classic-dogpile-home-slots.md", inv.markdown(report))
        evidence["observations"][0]["output"]["seed_readback"] = {}
        self.put(path, evidence)
        self.assertEqual(inv.verify(self.root)["violations"], {"schema": 1})

    def test_nullability_does_not_allow_missing_keys_or_arbitrary_types(self):
        algorithm = "combat.artillery_strengths.v1"
        path, evidence = self.suite("artillery", SMAX, [
            observation("a", {}, {"battle_state": [], "terrain_label": None}, algorithm),
            observation("b", {}, {"battle_state": [], "terrain_label": "rocky"}, algorithm)])
        self.assertTrue(inv.verify(self.root)["passed"])
        for bad in ({"battle_state": []}, {"battle_state": [], "terrain_label": 0}):
            with self.subTest(bad=bad):
                evidence["observations"][0]["output"] = bad
                self.put(path, evidence)
                self.assertIn("schema", inv.verify(self.root)["violations"])

    def test_published_conditional_fields_validate_each_branch(self):
        # Opaque nested contents have separate contract validators. These cases
        # isolate the top-level wire type and presence rules in this verifier.
        def shape(algorithm, inputs, output):
            fields = ((key, inv.WIRE_TYPE[type(value)]) for key, value in output.items())
            return inv.contract_shape(algorithm, inputs, output, fields, "alien-crossfire")

        transport = {"editor_warnings": [], "navigation": [], "placements": {}, "trace": []}
        branches = [
            ("game.state_trace.v1", {}, {"diagnostics": {}}, {}, {"diagnostics": 1}),
            ("game.setup_roster_resolution.v1", {}, {"leader_prompt_confirmed": False, "leader_prompt": None,
             "leader_initial_value": None}, {"leader_prompt_confirmed": True, "leader_prompt": {},
             "leader_initial_value": "text"}, {"leader_prompt_confirmed": False, "leader_prompt": {},
             "leader_initial_value": None}),
            ("ui.custom_planet.v1", {}, {"status": "confirmed", "parameters": []},
             {"status": "canceled", "parameters": None}, {"status": "confirmed", "parameters": None}),
        ]
        for algorithm, inputs, first, second, invalid in branches:
            with self.subTest(algorithm=algorithm):
                self.assertEqual(shape(algorithm, inputs, first), shape(algorithm, inputs, second))
                with self.assertRaises(ProtocolError):
                    shape(algorithm, inputs, invalid)

        for algorithm, ordinary, selected, first, second in (
                ("ui.planetary_council_locations.v1", {"actions": []}, {"actions": ["open-ballot"]},
                 {"ballot_state": None}, {"ballot_state": {}}),
                ("reference.workshop_heavy_transport.v1", {"ship_prototype": None}, {"ship_prototype": 3},
                 {}, transport)):
            with self.subTest(algorithm=algorithm):
                self.assertEqual(shape(algorithm, ordinary, first), shape(algorithm, selected, second))
                with self.assertRaises(ProtocolError):
                    shape(algorithm, ordinary, second)
                with self.assertRaises(ProtocolError):
                    shape(algorithm, selected, first)

    def test_each_mode_schema_has_a_public_contract(self):
        for algorithm in inv.MODE_LAYOUTS:
            with self.subTest(algorithm=algorithm):
                self.assertTrue((inv.trace_audit.ROOT / inv.SCHEMA_SOURCES[algorithm]).is_file())

    def test_mode_schema_rejects_wrong_mode_extra_keys_and_wrong_types(self):
        # Even the first and only row in a partial evidence root must use the
        # complete layout for its own mode.
        algorithm = "unit.mobility_capacity_range.v1"
        for query, output, valid in (
                ("drop", {"drop_range": 2}, True),
                ("transport", {"design_capacity": 1}, True),
                ("cargo", {"design_capacity": 1}, False),
                ("transport", {"design_capacity": True}, False),
                ("transport", {"design_capacity": 1, "drop_range": 2}, False),
                ("speed", {}, False), ("unknown", {}, False), ([], {}, False)):
            with self.subTest(query=query, output=output):
                self.suite("single", SMAX, [observation("id", {"query": query}, output, algorithm)])
                report = inv.verify(self.root)
                self.assertEqual(report["passed"], valid, report["examples"])
                self.assertEqual(report["violations"], {} if valid else {"schema": 1})

    def test_edition_specific_strength_fields(self):
        for algorithm in ("combat.artillery_strengths.v1", "combat.tactical_strength.v1"):
            for edition, battle_state, valid in (
                    (SMAX, {"battle_state": [0, 0]}, True), (SMAX, {}, False),
                    (SMAC, {}, True), (SMAC, {"battle_state": [0, 0]}, False),
                    (SMAX, {"battle_state": {}}, False)):
                with self.subTest(algorithm=algorithm, edition=edition, battle_state=battle_state):
                    output = {"terrain_label": None, "modifiers": {}, "strengths": [1, 1],
                              "morale": [0, 0], **battle_state}
                    self.suite("strength", edition, [observation("id", {}, output, algorithm)])
                    report = inv.verify(self.root)
                    self.assertEqual(report["passed"], valid, report["examples"])

    def test_nested_modes_and_checkpoint_conditioned_fields(self):
        probe = "probe.field_quote_base_actions_and_theft_scan.v1"
        placements = "planet_events.stack_and_sensor.v1"
        pods = "planet_events.pods.v1"
        spawning = {"route": "spawn_call", "pod_awards_after": 1, "spawn_arguments": [7, 1, 4, 2]}
        capture = "base_lifecycle.capture.v1"
        for algorithm, inputs, output, valid in (
                (probe, {"mode": "field"}, {"closed_before_offer": True}, True),
                (probe, {"mode": "field"}, {"notice": "IMMUNITY"}, True),
                (probe, {"mode": "field"}, {"closed_before_offer": True, "notice": "IMMUNITY"}, False),
                (probe, {"mode": "base_menu"}, {"notice": "IMMUNITY"}, False),
                (placements, {"operation": "placement", "mode": "site"},
                 {"former_choice_code": 0, "good_sensor": True}, True),
                (placements, {"operation": "placement", "mode": "availability"},
                 {"former_choice_code": 0, "good_sensor": True}, False),
                (pods, {"query": "artifact_pod"}, spawning, True),
                (pods, {"query": "artifact_pod"}, dict(spawning, route="reroll"), False),
                (pods, {"query": "artifact_pod"}, dict(spawning, route="reroll", spawn_arguments=None), True),
                (capture, {"follow_acquisition": True}, {"tech_picker": {}, "acquisition": {}}, True),
                (capture, {"follow_acquisition": True}, {"tech_picker": None, "acquisition": {}}, False),
                (capture, {"follow_acquisition": False}, {"tech_picker": {}, "acquisition": {}}, False)):
            with self.subTest(algorithm=algorithm, inputs=inputs, output=output):
                self.suite("variant", SMAX, [observation("id", inputs, output, algorithm)])
                report = inv.verify(self.root)
                self.assertEqual(report["passed"], valid, report["examples"])

    def test_failures_preserve_the_offending_record_and_incomplete_scan(self):
        path, evidence = self.suite("simple", SMAX, [observation("a", {}, {"value": 2})])
        corrupt = [dict(evidence, repeat=True), dict(evidence, repeat=1),
                   dict(evidence, suite_sha256="b" * 64),
                   dict(evidence, reference=dict(evidence["reference"], executable_sha256="")),
                   dict(evidence, observations=[dict(evidence["observations"][0], case_sha256="0" * 64)]),
                   dict(evidence, observations=[{"id": "a", "status": "unsupported", "reason": "gap"}])]
        for value in corrupt:
            with self.subTest(value=value):
                self.put(path, value)
                report = inv.verify(self.root)
                self.assertFalse(report["scan_complete"])
                self.assertIsNone(report["cross_edition"])
                self.assertIn(str(path), report["examples"][0]["reason"])

    def test_statuses_and_a_genuine_game_status(self):
        for status in ("unsupported", "error", "waiting"):
            with self.subTest(status=status):
                self.suite("status", SMAX, [observation("a", {}, {"status": status})])
                report = inv.verify(self.root)
                self.assertEqual(report["passed"], status == "waiting")
                if status != "waiting":
                    self.assertFalse(report["scan_complete"])
                    self.assertIn(status, report["examples"][0]["reason"])
                    self.assertIn("observations/status.json", report["examples"][0]["reason"])

    def test_unbound_archive_has_no_repeat_credit_and_other_pin_has_no_edition_pairs(self):
        self.suite("future", "f" * 64, [observation("a", {}, {"x": 1})])
        self.put("ui/reference-archives/test/run.json", {
            "kind": "actual-original-context-archive", "version": 1, "source_artifact_directory": "archive",
            "executable_sha256": SMAX, "adapter_sha256": "a" * 64, "observations": [{"id": "a", "output": {}}]})
        report = inv.verify(self.root, additional_pins=["f" * 64])
        self.assertTrue(report["passed"], report["examples"])
        self.assertEqual(report["unbound_archived_runs"], ["ui/reference-archives/test/run.json"])
        self.assertEqual(report["active_cases_checked"], 1)
        self.assertEqual(sum(report["cross_edition"]["summary"].values()), 0)

    def test_unbound_archive_cannot_hide_a_reference_error(self):
        self.suite("simple", SMAX, [observation("a", {}, {"x": 1})])
        self.put("ui/reference-archives/test/run.json", {
            "kind": "actual-original-context-archive", "version": 1, "source_artifact_directory": "archive",
            "executable_sha256": SMAX, "adapter_sha256": "a" * 64,
            "observations": [{"id": "a", "output": {"status": "unsupported"}}]})
        report = inv.verify(self.root)
        self.assertFalse(report["scan_complete"])
        self.assertIn("ui/reference-archives/test/run.json", report["examples"][0]["reason"])

    def test_a_hurry_difference_requires_the_exact_published_baseline(self):
        for edition, cost, label in ((SMAC, 1, "classic"), (SMAX, 2, "alien-crossfire")):
            name = Path(inv.HURRY_RECORDS[label]).stem
            self.suite(name, edition, [observation(label, {"item": -68}, {"cost": cost}, inv.HURRY)])
        report = inv.verify(self.root)
        self.assertFalse(report["passed"])
        self.assertEqual(report["violations"], {"edition_baseline": 1, "edition_pair": 1})
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 0)

    def test_published_hurry_baseline_and_mutation(self):
        for rs in inv.HURRY_RECORDS.values():
            source = inv.trace_audit.ROOT
            name = "classic-smac-economy" if "smac-gog-classic" in rs else "economy-hurry"
            case_path = "cases/" + name + ".json"
            self.put(case_path, json.loads((source / case_path).read_bytes()))
            self.put(rs, json.loads((source / rs).read_bytes()))
        report = inv.verify(self.root)
        self.assertTrue(report["passed"], report["examples"])
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 102)
        path = inv.HURRY_RECORDS["classic"]
        changed = json.loads((self.root / path).read_bytes())
        row = next(r for r in changed["observations"] if r["id"] == "pay.-68.10.full")
        row["output"]["full_cost_energy"] += 1
        self.put(path, changed)
        report = inv.verify(self.root)
        self.assertIn("edition_baseline", report["violations"])
        self.assertFalse(report["cross_edition"]["hurry_baseline_verified"])

    def test_colony_baseline_requires_published_archives_and_complete_witnesses(self):
        source = inv.trace_audit.ROOT
        smax_path = Path("observations/smacx-gog-2.0-ai-strategy-colony.json")
        # Both recordings bind the same case-suite fingerprint.
        for path in ("cases/classic-smac-ai-colony.json",
                     "observations/smac-gog-classic-ai-colony.json", smax_path):
            self.put(path, json.loads((source / path).read_bytes()))

        report = inv.verify(self.root)
        self.assertTrue(report["passed"], report["examples"])
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 61)
        baseline, = report["cross_edition"]["baselines"]
        self.assertEqual(baseline["source"], "classic_smac_ai/edition-diff-ai.md")
        self.assertTrue(baseline["verified"])

        path = self.root / smax_path
        alias = path.with_name("another-record.json")
        path.rename(alias)
        report = inv.verify(self.root)
        self.assertEqual(report["cross_edition"]["summary"]["unexpected_differences"], 61)
        self.assertEqual(report["cross_edition"]["baselines"], [])

        changed = json.loads(alias.read_bytes())
        alias.unlink()
        row = next(r for r in changed["observations"] if r["id"] == "site-deposits-shelf-shelf-none")
        self.assertEqual(row["output"]["site_value"], 7)
        row["output"]["site_value"] = 1  # Erasing a documented difference is also a failure.
        self.put(smax_path, changed)
        report = inv.verify(self.root)
        self.assertEqual(report["violations"]["edition_baseline"], 1)
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 0)
        self.assertEqual(report["cross_edition"]["summary"]["unexpected_differences"], 60)

    def test_published_chained_diplomacy_differences(self):
        # Both recordings bind the same case-suite fingerprint.
        for path in ("cases/classic-smac-chain-diplomacy.json",
                     "observations/smac-gog-classic-chain-diplomacy.json",
                     "observations/smacx-gog-2.0-chained-scenarios-diplomacy-council.json"):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(inv.trace_audit.ROOT / path, target)
        report = inv.verify(self.root)
        self.assertTrue(report["passed"], report["examples"])
        baseline, = report["cross_edition"]["baselines"]
        self.assertEqual(baseline["source"], "classic_smac_chained/edition-diff-chained.md#diplomacy")
        self.assertTrue(baseline["verified"])
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 576)

    def test_chained_diplomacy_pin_rejects_an_unpublished_vote_difference(self):
        for name, edition, votes in (("smac-gog-classic-chain-diplomacy", SMAC, 7),
                                     ("smacx-gog-2.0-chained-scenarios-diplomacy-council", SMAX, 0)):
            output = {"checkpoints": [{"step": "vote_weight", "votes": votes}]}
            self.suite(name, edition, [observation(name, {}, output, "chained_scenarios.diplomacy_council.v1")])
        report = inv.verify(self.root)
        self.assertEqual(report["violations"], {"edition_baseline": 1, "edition_pair": 1})
        self.assertEqual(report["cross_edition"]["summary"]["documented_differences"], 0)

    def test_cli_reports_are_deterministic_and_invalid_inputs_return_failure(self):
        self.suite("simple", SMAX, [observation("a", {}, {"x": 3})])
        for fmt in ("markdown", "json"):
            renders = []
            for _ in range(2):
                with redirect_stdout(StringIO()) as out:
                    self.assertEqual(inv.main(["--root", str(self.root), "--format", fmt]), 0)
                    renders.append(out.getvalue())
            self.assertEqual(*renders)
        self.suite("simple", SMAX, [observation("a", {}, {"status": "error"})])
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(inv.main(["--root", str(self.root), "--format", "json"]), 1)
            self.assertFalse(json.loads(out.getvalue())["passed"])


if __name__ == "__main__":
    unittest.main()
