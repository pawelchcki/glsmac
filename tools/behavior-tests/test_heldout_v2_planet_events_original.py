"""Asset-free checks on Wave 2 planetary decisions, state changes and coverage."""

from collections import Counter, defaultdict
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from planet_events import climate_original, native_original, pods_original, rules_original, stacks_original


ROOT = Path(__file__).resolve().parent


class PlanetEventsHeldoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(ROOT / "cases/heldout-v2-planet-events.json")
        record = read_json(ROOT / "observations/smacx-gog-2.0-heldout-v2-planet-events.json")
        cls.cases = suite["cases"]
        outputs = validate_observations(record, suite)
        cls.by_operation = defaultdict(list)
        for case in cls.cases:
            data = case["input"]
            operation = data.get("mode", data.get("operation", data.get("query", "capture")))
            cls.by_operation[operation].append((data, outputs[case["id"]]))

    def values(self, operation, field):
        return {result[field] for _, result in self.by_operation[operation]}

    def test_adapter_contracts_and_operation_counts(self):
        for case in self.cases:
            algorithm = case["algorithm"]
            if algorithm == native_original.ALGORITHM:
                native_original.validate_case(case)
            elif algorithm == climate_original.ALGORITHM:
                climate_original.validate_input(case["input"])
            elif algorithm == pods_original.ALGORITHM:
                pods_original.validate_case(case)
            elif algorithm == rules_original.ALGORITHM:
                rules_original.validate_input(case["input"])
            elif algorithm == stacks_original.ALGORITHM:
                stacks_original.validate_case(case)
            else:
                self.fail(f"unexpected planetary adapter: {algorithm}")
        self.assertEqual({name: len(rows) for name, rows in self.by_operation.items()}, {
            "capture": 256, "schedule": 56, "council": 56, "warming": 56, "bloom_gate": 56,
            "spawn": 56, "shoreline": 56, "pearls": 56, "monolith": 64, "artifact_pod": 64,
            "artifact_base": 64, "artifact_leap": 64, "artifact_study": 64, "calendar": 48,
            "rating": 48, "score": 48, "market": 48, "ballot": 48, "victory": 48,
            "transcending": 48, "event_clock": 48, "event_draw": 512, "transfer": 80,
            "sensor": 80, "design": 80, "availability": 80, "site": 80,
        })

    def test_native_stack_and_climate_boundaries(self):
        self.assertEqual(self.values("capture", "checkpoint"),
                         {"alternate_combat", "capture_failed", "ordinary_combat", "agitated", "stack_transferred"})
        for data, result in self.by_operation["capture"]:
            self.assertEqual(len(result["targets"]), len(data["stack"]))
            if result["checkpoint"] == "stack_transferred":
                self.assertEqual({t["owner"] for t in result["targets"]}, {data["faction"]})
        offsets = Counter(data["progress"] + data["step"] - data["threshold"]
                          for data, _ in self.by_operation["schedule"])
        self.assertTrue(all(offsets[offset] for offset in (-1, 0, 1)))
        self.assertEqual(self.values("schedule", "refresh_requested"), {False, True})
        self.assertEqual(self.values("spawn", "pool_result"), {None, "reserved", "full"})
        self.assertEqual(self.values("council", "branch"), {"melt", "shade"})
        self.assertEqual(self.values("bloom_gate", "search_requested"), {False, True})
        for _, result in self.by_operation["shoreline"]:
            self.assertEqual(len(result["visible_items"]), 7)
        for data, result in self.by_operation["pearls"]:
            if not data["apply_credit"]:
                self.assertEqual(result["credits"], data["credits"])

    def test_pod_artifact_and_victory_decisions(self):
        self.assertEqual(self.values("artifact_pod", "route"), {"reroll", "spawn_call"})
        self.assertEqual(self.values("artifact_base", "route"), {"study_call", "consume_call", "continue"})
        self.assertEqual(self.values("monolith", "wants_monolith"), {False, True})
        self.assertEqual(self.values("artifact_leap", "valid_tech_leap"), {False, True})
        for data, result in self.by_operation["calendar"]:
            self.assertEqual(result["mission_year"], data["start"] + data["turn"])
        self.assertEqual(self.values("ballot", "resolution"), {-1, 1})
        self.assertEqual(self.values("victory", "victory_type"), {0, 8, 12, 13, 14})
        self.assertEqual(self.values("event_draw", "checkpoint"), {"early_exit", "event_index_drawn"})
        indices = self.values("event_draw", "event_index") - {None}
        self.assertEqual(indices, set(range(22)))

    def test_stack_transfer_and_tile_interactions(self):
        for data, result in self.by_operation["transfer"]:
            moved = data["move"]
            self.assertEqual(result["lift_result"], moved)
            self.assertEqual(result["lifted"]["vehicles"][moved], [-1] * 4)
            self.assertEqual(result["dropped"]["tiles"][0 if data["same_site"] else 1]["head"], moved)
        self.assertEqual(self.values("sensor", "sensor_source"), {0, 1, 2})
        self.assertEqual(self.values("site", "former_choice_code"), {0, 4, 6, 7, 14, 20})
        for op, field in (("design", "available"), ("availability", "land_available"),
                          ("availability", "sea_available"), ("site", "good_sensor")):
            self.assertEqual(self.values(op, field), {False, True})


if __name__ == "__main__":
    unittest.main()
