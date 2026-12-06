"""Asset-free checks for the random-event rows of the planetary rules suite."""

from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from generate_planet_events_random_events import cases
from planet_events import random_events
from protocol import ProtocolError, canonical


ROOT = Path(__file__).resolve().parent


class RandomEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(ROOT / "cases/planet-events-rules.json")
        record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-rules.json")
        cls.outputs = validate_observations(record, suite)
        cls.cases = [c for c in suite["cases"] if c["input"]["operation"] in ("event_clock", "event_draw")]

    def test_exact_generation_and_complete_index_coverage(self):
        self.assertEqual(self.cases, cases())
        self.assertEqual(len({canonical(random_events.validate(c["input"])) for c in self.cases}), 441)
        self.assertEqual(Counter(c["input"]["operation"] for c in self.cases),
                         {"event_clock": 211, "event_draw": 230})
        indices = {self.outputs[f"event-index-seed{seed}"]["event_index"] for seed in range(128)}
        self.assertEqual(indices, set(range(22)))

    def test_actual_age_difficulty_and_rule_boundaries(self):
        for difficulty in range(6):
            for delta in (-1, 0, 1):
                for bell in (0, 1):
                    result = self.outputs[f"event-age-d{difficulty}-offset{delta}-bell{bell}"]
                    expected = {"base_draw": 95, "checkpoint": "event_index_drawn",
                                "event_index": 3, "final_seed": 1196435762}
                    if bell or delta < 0:
                        expected = {"base_draw": None, "checkpoint": "early_exit",
                                    "event_index": None, "final_seed": 0}
                    self.assertEqual(result, expected)

    def test_base_owner_count_population_and_running_event(self):
        for key in ("1-p4-owners1-flags0", "7-p4-owners7-flags0", "7-p3-owners1-flags0",
                    "7-p4-owners1-flags512"):
            self.assertEqual(self.outputs["event-bases-" + key], {
                "base_draw": 0, "checkpoint": "early_exit", "event_index": None,
                "final_seed": 1193672923,
            })
        self.assertEqual(self.outputs["event-bases-8-p4-owners7-flags0"]["event_index"], 5)
        for initial in (0, 73):
            self.assertEqual(self.outputs[f"event-reseed-m19-s{initial}-t82"], {
                "base_draw": 47, "checkpoint": "event_index_drawn", "event_index": 19,
                "final_seed": 2972770679,
            })

    def test_upkeep_timer_order_and_base_expiry(self):
        self.assertEqual(self.outputs["event-global-1-1-3"], {
            "checkpoint": "sunspots_ended", "base_events": [{"flags": 512, "turns": 1}],
            "dust_cloud": 1, "sunspots": 0, "solar_flares": 0, "perihelion": False})
        self.assertEqual(self.outputs["event-global--1000-1-1"], {
            "checkpoint": "dust_cloud_ended", "base_events": [{"flags": 512, "turns": 1}],
            "dust_cloud": 0, "sunspots": -1001, "solar_flares": 2, "perihelion": False})
        for initial, final in ((1, {"flags": 0, "turns": 0}), (0, {"flags": 512, "turns": -1}),
                               (-1, {"flags": 512, "turns": -1})):
            self.assertEqual(self.outputs[f"event-base-bit512-t{initial}"]["base_events"],
                             [final, {"flags": 33024, "turns": 5}, {"flags": 1024, "turns": 1}])

    def test_perihelion_calendar(self):
        for active, turn, stage, after in ((0, 89, "early_exit", False),
                                            (0, 90, "perihelion_began", True),
                                            (1, 109, "early_exit", True),
                                            (1, 110, "perihelion_ended", False)):
            data = self.outputs[f"event-calendar-{active}-{turn}-2100"]
            self.assertEqual((data["checkpoint"], data["perihelion"]), (stage, after))

    def test_invalid_fixtures(self):
        samples = {c["input"]["operation"]: c["input"] for c in self.cases}
        for op, changes in (
                ("event_clock", {"solar_flares": True}), ("event_clock", {"base_events": [0]}),
                ("event_clock", {"base_events": [{"flags": -1, "turns": 0}]}),
                ("event_clock", {"base_events": [{}] * 9}), ("event_clock", {"perihelion": 1}),
                ("event_draw", {"base_count": 129}), ("event_draw", {"population": 128}),
                ("event_draw", {"owners": 8}), ("event_draw", {"upkeep": 1}),
                ("event_draw", {"seed": 2**32}), ("event_draw", {"map_seed": -1})):
            with self.subTest(op=op, changes=changes), self.assertRaises(ProtocolError):
                random_events.validate(samples[op] | changes)


if __name__ == "__main__":
    unittest.main()
