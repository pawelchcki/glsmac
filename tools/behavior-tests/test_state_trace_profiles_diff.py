"""Semantic diffs of invented multi-turn v1 traces."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from protocol import ProtocolError
from state_trace.profiles.diff_explainer import explain_diff, render_markdown
from state_trace.profiles.golden_fixtures import load_fixture

CLI = Path(__file__).parent / "state_trace/profiles/diff_explainer.py"
SCIENCE = ["research", "players", "amber", "accumulated"]


class ProfileDiffTests(unittest.TestCase):
    def setUp(self):
        fixture = load_fixture()
        self.case = fixture["input"]
        self.reference = fixture["output"]
        self.actual = deepcopy(self.reference)
        self.states = {p["id"]: p["state"] for p in self.actual["checkpoints"]}

    def report(self, rules=()):
        return explain_diff(self.reference, self.actual, self.case, random_bounds=rules)

    def test_exact_agreement_unordered_core_and_diagnostic_noise(self):
        self.actual["diagnostics"] = {"renderer": "synthetic"}
        for s in self.states.values():
            for domain in ("units", "bases", "players"):
                s[domain].reverse()
        result = self.report()
        self.assertEqual(result["status"], "matched")
        self.assertIsNone(result["first_divergence"])
        self.assertEqual(result["exact_difference_count"], 0)

    def test_all_typed_domains_first_checkpoint_and_later(self):
        s = self.states["combat"]
        s["combat_event"]["events"][0]["odds"]["attacker"] += 1
        s["diplomacy"]["players"]["amber"]["relations"]["wild"]["commerce"] += 1
        s["ecology"]["cities"]["jetty"]["eco_damage"] += 1
        s["research"]["players"]["amber"]["accumulated"] += 1
        s["social_engineering"]["players"]["wild"]["credits"] -= 1
        s["workshop"]["players"]["amber"][0]["armor"] += 1
        self.states["ballot"]["council"]["phase"] = "resolved"
        self.states["accord"]["probe_event"]["events"][0]["caught"] = True
        self.states["accord"]["presentation"]["events"][0]["text"] += "?"
        result = self.report()
        first = result["first_divergence"]
        self.assertEqual(first["checkpoint"], "combat")
        self.assertEqual(first["turn"], 1)
        self.assertEqual(first["domains"], ["combat_event", "diplomacy", "ecology", "research",
                                            "social_engineering", "workshop"])
        self.assertEqual(first["path"], ["combat_event", "events", ["kite", "skiff", 0], "odds", "attacker"])
        self.assertEqual(result["later_cascade_candidates"],
                         [{"checkpoint": "ballot", "turn": 3, "domains": ["council"]},
                          {"checkpoint": "accord", "turn": 3, "domains": ["presentation", "probe_event"]}])
        self.assertEqual(result["exact_difference_count"], 9)
        report = render_markdown(result)
        for word in ("combat", "turn 1", "workshop", "ballot", "turn 3", "accord", "causality"):
            self.assertIn(word, report)

    def test_punctuation_and_type_sensitive_paths(self):
        odd = 'tile,"a.b"/[5]~'
        for trace in (self.actual, self.reference):
            trace["checkpoints"][0]["state"]["units"][0]["id"] = odd
            trace["checkpoints"][0]["state"]["units"][0][odd] = {"value": True}
        self.states["opening"]["units"][0][odd]["value"] = 1
        self.states["opening"]["tiles"]["0,0"]["fungus"] = True
        result = self.report()
        first = result["first_divergence"]
        self.assertEqual(first["path"], ["units", odd, odd, "value"])
        self.assertIs(first["expected"], True)
        self.assertIs(type(first["actual"]), int)
        self.assertEqual(first["domains"], ["tiles", "units"])
        self.assertEqual(result["checkpoints"][0]["changes"][1]["path"], ["tiles", "0,0", "fungus"])

    def test_slot_and_tile_keys_preserve_repeated_observations(self):
        state = self.states["bloom"]
        expected = self.reference["checkpoints"][5]["state"]
        for s in (state, expected):
            s["ecology"]["fungal_blooms"] = [{"x": 1, "y": 2}, {"x": 1, "y": 2}, {"x": 2, "y": 2}]
        state["ecology"]["fungal_blooms"].pop(1)
        state["workshop"]["players"]["amber"].insert(0, {**state["workshop"]["players"]["amber"][0], "slot": 88})
        result = self.report()
        changes = result["checkpoints"][5]["changes"]
        self.assertEqual([(c["path"], c["kind"]) for c in changes],
                         [(["ecology", "fungal_blooms", [1, 2, 1]], "removed"),
                          (["workshop", "players", "amber", 88], "added")])
        self.assertEqual(changes[0]["expected_index"], 1)
        self.assertEqual(changes[1]["actual_index"], 0)

    def test_order_and_equal_length_replacement_and_repeating_identity(self):
        expected = self.reference["checkpoints"][-1]["state"]["presentation"]["events"]
        events = self.states["screening"]["presentation"]["events"]
        for rows in (expected, events):
            rows.append({**rows[-1], "text": "repeated"})
        events[2], events[3] = events[3], events[2]
        del events[4]
        events.insert(1, {**events[0], "id": 'a,[]/"'})
        events[-1]["text"] = "different"
        changes = self.report()["checkpoints"][-1]["changes"]
        self.assertEqual(len(changes), 4)
        self.assertCountEqual([c["kind"] for c in changes], ["added", "removed", "reordered", "changed"])
        reorder = changes[0]
        self.assertEqual(reorder["expected"][2:4], [["audio", "bell", "request", 0],
                                                    ["music", "theme", "request", 0]])
        self.assertEqual(reorder["actual"][2:4], list(reversed(reorder["expected"][2:4])))
        by_kind = {d["kind"]: d for d in changes}
        self.assertEqual(by_kind["changed"]["path"], ["presentation", "events", ["window", "screen", "close", 1], "text"])
        self.assertEqual(by_kind["added"]["path"][-1], ["window", 'a,[]/"', "open", 0])

    def test_checkpoint_removal_insertion_and_reordering(self):
        points = self.actual["checkpoints"]
        gone = points.pop(1)
        extra = {**points[3], "id": "extra"}
        points.insert(3, extra)
        self.assertEqual([p["id"] for p in points][:4], ["opening", "works", "ballot", "extra"])
        report = self.report()
        self.assertEqual(report["exact_difference_count"], 2)
        self.assertEqual((report["first_divergence"]["checkpoint"], report["first_divergence"]["kind"]),
                         (gone["id"], "removed"))
        self.assertEqual(report["first_plan_deviation"]["actual"]["id"], "works")
        points[:] = deepcopy(self.reference["checkpoints"])
        points[1], points[3] = points[3], points[1]
        points.insert(1, extra)
        report = self.report()
        self.assertEqual(report["first_divergence"]["checkpoint"], "extra")
        self.assertEqual(report["first_plan_deviation"], {"index": 1,
            "expected": {"id": "combat", "turn": 1, "after_action": gone["after_action"]},
            "actual": {"id": "extra", "turn": 3, "after_action": extra["after_action"]}})
        self.assertEqual(report["exact_difference_count"], 3)
        markdown = render_markdown(report)
        self.assertIn("First plan deviation at position 2", markdown)
        self.assertIn("expected `combat`", markdown)
        self.assertIn("actual `extra`", markdown)
        self.assertTrue(all(c["domain"] == "checkpoints" for p in report["checkpoints"] for c in p["changes"]))

    def test_changed_action_is_unpaired_and_turn_recorded_on_both_sides(self):
        self.actual["checkpoints"][0]["after_action"] = self.actual["checkpoints"][1]["after_action"]
        self.states["opening"]["turn"] = 50
        result = self.report()
        self.assertEqual(result["exact_difference_count"], 1)
        self.assertEqual(result["first_divergence"]["path"], ["after_action"])
        self.assertEqual(result["checkpoints"][0]["candidate_turn"], 50)

    def test_bounds_and_later_unaccepted_divergence_with_all_domains(self):
        self.states["opening"]["research"]["players"]["amber"]["accumulated"] = 4
        self.states["ballot"]["map"]["width"] += 1
        self.states["ballot"]["turn"] += 1
        self.states["screening"]["turn"] += 1
        bound = {"checkpoint": "opening", "path": SCIENCE, "min": 0, "max": 4}
        report = self.report([bound])
        self.assertTrue(report["first_divergence"]["accepted"])
        self.assertEqual(report["first_unaccepted_divergence"]["checkpoint"], "ballot")
        self.assertEqual(report["first_unaccepted_divergence"]["domains"], ["map", "turn"])
        self.assertEqual(report["later_cascade_candidates"], [{"checkpoint": "screening", "turn": 4, "domains": ["turn"]}])
        self.assertEqual(report["unaccepted_difference_count"], 3)
        self.assertEqual(report["status"], "mismatched")
        markdown = render_markdown(report)
        self.assertIn("First failed assertion at **ballot**", markdown)
        self.assertIn('Path `["turn"]`', markdown)
        report = self.report([{**bound, "max": 3}])
        self.assertFalse(report["bounded_assertions"][0]["passed"])
        self.assertEqual(report["first_unaccepted_divergence"]["checkpoint"], "opening")

    def test_event_bounds_follow_identity_across_insertion(self):
        events = self.states["combat"]["combat_event"]["events"]
        events.insert(0, {**deepcopy(events[0]), "attacker": 'other,/"[]'})
        events[1]["odds"]["attacker"] += 2
        path = ["combat_event", "events", ["kite", "skiff", 0], "odds", "attacker"]
        rule = {"checkpoint": "combat", "path": path, "min": 0, "max": 8}
        report = self.report([rule])
        self.assertEqual(report["bounded_assertions"][0]["actual"], 5)
        self.assertEqual(report["exact_difference_count"], 2)
        self.assertEqual(report["unaccepted_difference_count"], 1)
        self.assertEqual(report["first_unaccepted_divergence"]["kind"], "added")

    def test_matching_bounds_and_gap(self):
        bound = {"checkpoint": "opening", "path": SCIENCE, "min": 0, "max": 2}
        self.states["opening"]["research"]["players"]["amber"]["accumulated"] = 2
        report = self.report([bound])
        self.assertEqual(report["status"], "matched")
        self.assertIsNone(report["first_unaccepted_divergence"])
        self.assertEqual(report["exact_difference_count"], 1)
        self.actual["checkpoints"][0]["coverage"] = {"research": False}
        report = self.report([bound])
        self.assertEqual(report["status"], "unsupported")
        self.assertEqual(report["coverage_gaps"], [{"checkpoint": "opening", "turn": 1, "side": "candidate", "domain": "research"}])

    def test_invalid_bounds_and_missing_candidate_values(self):
        bound = {"checkpoint": "opening", "path": SCIENCE, "min": 0, "max": 3}
        for rules in ([bound, bound], [{**bound, "min": 1}], [{**bound, "min": True}],
                      [{**bound, "path": ["not present"]}], [{**bound, "path": [["oops"]]}]):
            with self.subTest(rules=rules), self.assertRaises(ProtocolError):
                self.report(rules)
        self.states["opening"].pop("research")
        report = self.report([bound])
        self.assertFalse(report["bounded_assertions"][0]["passed"])
        self.assertEqual(report["status"], "mismatched")

    def test_legacy_and_typed_presentation_are_structurally_comparable(self):
        for schema in ("presentation.trace.v1", "glsmac.presentation.raw.v1"):
            with self.subTest(schema=schema):
                raw = schema == "glsmac.presentation.raw.v1"
                event = ({"seq": 0, "target": "a", "kind": "show", "data": {}} if raw else
                         {"seq": 0, "after_input": "start", "domain": "x", "kind": "show",
                          "object_id": "a", "fields": {}})
                legacy = {"schema": schema, "clock": {"kind": "event-sequence", "unit": "event"},
                          "focus": None, "events": [event], "modal_stack": [], "media": {},
                          ("nodes" if raw else "objects"): {}}
                expected = self.reference["checkpoints"][-1]["state"]
                typed = deepcopy(expected["presentation"])
                self.states["screening"]["presentation"] = deepcopy(legacy)
                self.assertEqual(self.report()["first_divergence"]["domain"], "presentation")
                expected["presentation"] = legacy
                self.states["screening"]["presentation"]["events"][0]["kind"] = "hide"
                self.assertEqual(self.report()["first_divergence"]["path"], ["presentation", "events", 0, "kind"])
                self.states["screening"]["presentation"] = typed
                self.assertEqual(self.report()["first_divergence"]["domain"], "presentation")
                expected["presentation"] = typed

    def test_legacy_research_with_player_named_schema(self):
        for output in (self.reference, self.actual):
            point = output["checkpoints"][0]
            point["state"] = {"turn": 1, "map": {"width": 1, "height": 1},
                              "players": [{"id": "schema"}], "units": [], "bases": [],
                              "research": {"schema": {"science": 1}}}
        self.actual["checkpoints"][0]["state"]["research"]["schema"]["science"] = 2
        report = self.report()
        self.assertEqual(report["first_divergence"]["path"], ["research", "schema", "science"])
        self.assertEqual(report["exact_difference_count"], 1)

    def test_shifted_positional_bound_keeps_array_structure_and_later_edits(self):
        expected = self.reference["checkpoints"][0]["state"]
        expected["samples"] = {"rolls": [0, 3, 5, 6]}
        self.states["opening"]["samples"] = {"rolls": [0, 2, 4, 5, 6]}
        rule = {"checkpoint": "opening", "path": ["samples", "rolls", 1], "min": 0, "max": 8}
        report = self.report([rule])
        self.assertEqual(report["status"], "mismatched")
        self.assertEqual(report["unaccepted_difference_count"], 1)
        self.assertEqual(report["first_unaccepted_divergence"]["kind"], "added")

    def test_checked_in_combat_interval_and_out_of_bound_type(self):
        rules = json.loads((CLI.parent / "fixtures/combat-bounds.json").read_text())
        self.states["combat"]["combat_event"]["events"][0]["damage"]["attacker"] = 2
        report = self.report(rules)
        self.assertEqual(report["status"], "matched")
        self.assertEqual(report["first_divergence"]["assertion"], "bounded_random")
        expected = self.reference["checkpoints"][0]["state"]
        expected["samples"] = {"roll": 1}
        self.states["opening"]["samples"] = {"roll": True}
        rules.append({"checkpoint": "opening", "path": ["samples", "roll"], "min": 0, "max": 2})
        report = self.report(rules)
        self.assertEqual(report["status"], "mismatched")
        self.assertFalse(report["bounded_assertions"][-1]["passed"])

    def test_empty_event_list_differs_from_omission(self):
        self.states["opening"].pop("combat_event")
        first = self.report()["first_divergence"]
        self.assertEqual(first["path"], ["combat_event"])
        self.assertEqual(first["kind"], "removed")
        self.assertEqual(first["expected"]["events"], [])

    def test_cli_json_markdown_and_error_status(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            cmd = [sys.executable, str(CLI)]
            for flag, doc in (("case-input", self.case), ("reference", self.reference), ("candidate", self.actual)):
                path = root / flag
                path.write_text(json.dumps(doc))
                cmd.extend(["--" + flag, str(path)])
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)["status"], "matched")
            self.states["ballot"]["turn"] += 1
            (root / "candidate").write_text(json.dumps(self.actual))
            result = subprocess.run([*cmd, "--format", "markdown"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("First divergence at **ballot**", result.stdout)
            (root / "candidate").write_text("{}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires checkpoints", result.stderr)
