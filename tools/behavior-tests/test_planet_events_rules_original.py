"""Asset-free checks for planetary calendars, elections, pricing and victory."""

from collections import Counter
import json
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from generate_planet_events_rules import generate
from planet_events.rules_original import validate_input
from protocol import ProtocolError, canonical

ROOT = Path(__file__).resolve().parent


class RulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/planet-events-rules.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-rules.json")
        cls.observed = validate_observations(cls.record, cls.suite)

    def test_exact_generator_and_disjoint_matrix(self):
        path = ROOT / "cases/planet-events-rules.json"
        self.assertEqual(path.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        fixtures = [validate_input(c["input"]) for c in self.suite["cases"]]
        self.assertEqual(len(set(map(canonical, fixtures))), len(fixtures))
        self.assertEqual(Counter(d["operation"] for d in fixtures), {
            "calendar": 240, "market": 1133, "ballot": 622, "rating": 960, "transcending": 441,
            "victory": 428, "score": 528, "event_clock": 211, "event_draw": 230})

    def test_market_quotation_and_directed_pact(self):
        for key, price in (("size0", 1000), ("size24", 141751), ("single-pop20-cash1001", 2740),
                           ("buyer1-roster0", 163195), ("buyer1-roster254", 1000),
                           ("buyer1-owner7-pact", 242253), ("buyer1-owner7-surrender", 242253),
                           ("buyer1-owner7-both", 16950)):
            self.assertEqual(self.observed["market-" + key], {"energy_quote": price})
        for buyer in range(1, 8):
            self.assertEqual(self.observed[f"market-buyer{buyer}-roster254"]["energy_quote"], 1000)

    def test_weighted_ballot_rounding(self):
        for total, yes, result in ((4, 2, -1), (4, 3, 1), (5, 2, -1), (5, 3, 1), (6, 4, 1)):
            self.assertEqual(self.observed[f"ballot-total{total}-yes{yes}"], {
                "total_weight": total, "yes_weight": yes, "opposing_weight": total - yes, "resolution": result})
        for key in ("ballot-aliens-254", "ballot-living-0"):
            self.assertEqual(self.observed[key], {"total_weight": 0, "yes_weight": 0, "opposing_weight": 0,
                                                  "resolution": -1})

    def test_calendar_and_rating_boundaries(self):
        for difficulty, end in ((2, 2500), (3, 2400)):
            for turn in (-1, 0, 1):
                self.assertEqual(self.observed[f"calendar-d{difficulty}-start2100-t{turn}"], {
                    "start_year": 2100, "mission_year": 2100 + turn, "retirement_year": end,
                    "objective_points": 0, "victory_bonus": 0, "victory_goal": 9999, "sudden_death_goal": 9999})
        for mask, rating in ((0, 125), (1, 133), (4, 125), (31, 133)):
            self.assertEqual(self.observed[f"rating-d5-flags{mask}-p1337"], {"rating": rating})

    def test_iron_man_score_write_and_native_life_adjustment(self):
        for key, component, total, stored, rating in (
                ("flags0-settings0-life1", 0, 1337, 1337, 125),
                ("flags4-settings0-life1", 0, 1337, 2674, 250),
                ("flags4-settings2-life1", 0, 1337, 1337, 125),
                ("flags4-settings0-life0", -334, 1003, 2006, 188),
                ("flags4-settings0-life2", 334, 1671, 3342, 313),
                ("flags4-settings1-life2", 0, 1337, 2674, 250),
                ("flags31-settings0-life2", 334, 1671, 3342, 334)):
            with self.subTest(key=key):
                self.assertEqual(self.observed["score-" + key], {
                    "components": [1337, 0, 0, 0, 0, component, 0, 0, 0], "total": total,
                    "faction_score": stored, "rating": rating})

    def test_victory_scan_order_and_production_sign(self):
        for who, coop, code in ((4, 0, 12), (1, 1, 13), (1, 0, 14)):
            self.assertEqual(self.observed[f"victory-f{who}-y2399-t100-energy1000-coop{coop}"], {
                "game_state": 4194305, "victory_type": code,
                "faction_flags": [262144 if s == who else 0 for s in range(1, 8)]})
        self.assertEqual(self.observed["victory-f1-y2399-t0-energy0-coop0"]["victory_type"], 0)
        self.assertEqual(self.observed["victory-f1-y2400-t0-energy0-coop0"]["victory_type"], 8)
        self.assertEqual(self.observed["victory-simultaneous-254"]["faction_flags"],
                         [262144, 262144, 0, 262144, 262144, 0, 0])
        self.assertEqual(self.observed["transcending-active-7-item-102"], {"ascending": 1, "transcending": [0] * 7})
        self.assertEqual(self.observed["transcending-active-7-item102"], {"ascending": 1, "transcending": [0] * 6 + [1]})

    def test_rejects_malformed_fixtures(self):
        sample = {row["input"]["operation"]: row["input"] for row in self.suite["cases"]}
        for op, changes in (("market", {"relations": "none"}), ("market", {"credits": [True] * 7}),
                            ("market", {"bases": [{"owner": 1, "population": 3, "hq": True}] * 2}),
                            ("ballot", {"ballots": ["invalid"] * 7}), ("ballot", {"aliens": 3}),
                            ("rating", {"difficulty": True}), ("calendar", {"turn": -2}),
                            ("victory", {"living": 0}), ("transcending", {"voice_site": 0, "bases": []})):
            with self.subTest(op=op, changes=changes), self.assertRaises(ProtocolError):
                validate_input(sample[op] | changes)


if __name__ == "__main__":
    unittest.main()
