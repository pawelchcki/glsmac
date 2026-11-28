from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{owner}" for owner in range(1, 8)}
HUMAN = "player:1"


class SocialActivationReferenceTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(DIRECTORY / "cases/social-politics-activation.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-social-politics-activation.json")
        results = validate_observations(self.record, self.suite)
        self.traces = {}
        for case in self.suite["cases"]:
            trace = validate_reference_output(results[case["id"]], case["input"])
            choice = case["input"]["actions"][3]["kind"]
            self.traces[choice] = {point["id"]: point["state"] for point in trace}

    def test_repeat_binding_and_complete_world_for_both_profiles(self):
        self.assertEqual(self.record["reference"]["contract"], "social-politics-activation-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(set(self.traces), {"confirm", "cancel"})
        for choice, trace in self.traces.items():
            self.assertEqual(len(trace), 7)
            self.assertEqual([state["turn"] for state in trace.values()], [1, 1, 1, 1, 1, 2, 2])
            for checkpoint, state in trace.items():
                with self.subTest(choice=choice, checkpoint=checkpoint):
                    self.assertEqual({p["id"] for p in state["players"]}, OWNERS)
                    self.assertEqual({u["owner"] for u in state["units"]}, OWNERS)
                    self.assertEqual({b["owner"] for b in state["bases"]}, OWNERS)
                    self.assertEqual(set(state["research"]), OWNERS)
                    self.assertEqual(set(state["social_engineering"]), OWNERS)

    def test_confirm_is_the_only_pre_turn_input_difference(self):
        confirmed, canceled = self.suite["cases"]
        first, control = confirmed["input"], canceled["input"]
        self.assertEqual(first["fixture"], control["fixture"])
        differences = [(a, b) for a, b in zip(first["actions"], control["actions"], strict=True) if a != b]
        self.assertEqual(differences, [
            ({"id": "politics-closed", "kind": "confirm"}, {"id": "politics-closed", "kind": "cancel"}),
        ])
        for checkpoint in ("first-city", "politics-open", "police-state-draft"):
            self.assertEqual(self.traces["confirm"][checkpoint], self.traces["cancel"][checkpoint])
        applied = self.traces["confirm"]["politics-closed"]["social_engineering"][HUMAN]
        declined = self.traces["cancel"]["politics-closed"]["social_engineering"][HUMAN]
        self.assertEqual(applied["pending_models"], [1, 0, 0, 0])
        self.assertEqual(declined["pending_models"], [0, 0, 0, 0])
        self.assertEqual(applied["models"], declined["models"])
        self.assertEqual(applied["energy"], declined["energy"])

    def test_confirmed_policy_becomes_active_next_year_and_cancel_preserves_frontier(self):
        switched = self.traces["confirm"]
        control = self.traces["cancel"]
        active = switched["next-year"]["social_engineering"][HUMAN]
        frontier = control["next-year"]["social_engineering"][HUMAN]
        draft = switched["police-state-draft"]["social_engineering_ui"]["draft"]
        self.assertEqual(active["models"], active["pending_models"])
        self.assertEqual(active["models"], [1, 0, 0, 0])
        self.assertEqual(active["ratings"], active["pending_ratings"])
        self.assertEqual(active["ratings"], draft["ratings"])
        self.assertEqual(frontier["models"], [0, 0, 0, 0])
        self.assertEqual(frontier["ratings"], control["first-city"]["social_engineering"][HUMAN]["ratings"])
        self.assertEqual([active["energy"], frontier["energy"]], [112, 112])
        self.assertEqual([active["upheaval_cost_paid"], frontier["upheaval_cost_paid"]], [0, 0])
        self.assertEqual(switched["politics-reopened"]["social_engineering_ui"]["draft"], draft)
        for checkpoint in ("next-year", "politics-reopened"):
            before, after = control[checkpoint], switched[checkpoint]
            fields = set(before) - {"social_engineering", "social_engineering_ui"}
            self.assertEqual({k: before[k] for k in fields}, {k: after[k] for k in fields})
            for owner in OWNERS - {HUMAN}:
                self.assertEqual(before["social_engineering"][owner], after["social_engineering"][owner])
