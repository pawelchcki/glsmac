from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{owner}" for owner in range(1, 8)}


class HiveCommlinkReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/hive-commlink-negotiation.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-hive-commlink-negotiation.json")
        results = validate_observations(self.record, suite)
        self.case, = suite["cases"]
        points = validate_reference_output(results[self.case["id"]], self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}

    def test_all_player_projection_and_untraded_technologies(self):
        self.assertEqual(self.record["reference"]["contract"], "hive-commlink-negotiation-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(len(self.states), 9)
        initial = self.states["initial-known-contact"]
        self.assertEqual(initial["research"]["player:1"]["owned_tech_ids"], [6])
        self.assertEqual(initial["research"]["player:2"]["owned_tech_ids"], [43])
        for checkpoint, state in self.states.items():
            with self.subTest(checkpoint=checkpoint):
                self.assertEqual(state["turn"], 1)
                self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
                self.assertEqual({unit["owner"] for unit in state["units"]}, OWNERS)
                self.assertEqual({base["owner"] for base in state["bases"]}, OWNERS)
                self.assertEqual(set(state["diplomacy"]["relationships"]), OWNERS)
                for key in ("map", "players", "units", "bases", "research"):
                    self.assertEqual(state[key], initial[key])
                for owner, row in state["diplomacy"]["relationships"].items():
                    self.assertEqual(row["energy"], initial["diplomacy"]["relationships"][owner]["energy"])
                    for field in ("status", "agenda", "friction", "last_spoke", "native_counter", "patience"):
                        self.assertEqual(len(row[field]), 8)

    def test_rendered_negotiation_and_refusal_highlight(self):
        ui = {key: state["diplomacy_ui"] for key, state in self.states.items()}
        self.assertEqual(ui["commlink-open"]["contact"], "1. YANG")
        self.assertEqual(ui["hive-greeting"]["heading"], "HIVE - NONCOMMITTAL")
        self.assertEqual(ui["tech-barter"]["topics"], ["CENTAURI ECOLOGY", "DOCTRINE LOYALTY"])
        self.assertEqual(ui["tech-appeal"]["topics"], ["EMERGENCY", "CENTAURI ECOLOGY"])
        offered, refused = ui["treaty-offer"], ui["treaty-refusal-highlight"]
        self.assertEqual(offered["choices"], 2)
        self.assertEqual(offered["topics"], ["TREATY", "OF FRIENDSHIP"])
        self.assertEqual([offered["selected"], refused["selected"]], [0, 1])
        self.assertEqual(ui["truce-further-business"]["status"], "TRUCE")
        self.assertEqual(ui["returned-to-map"], {"stage": "map", "button": "COMMLINK"})
        self.assertEqual([s["diplomacy"]["session"] for s in self.states.values()], [0, 0, 1, 1, 1, 1, 1, 1, 0])

    def test_truce_persists_after_declining_the_treaty(self):
        def pair(checkpoint):
            rows = self.states[checkpoint]["diplomacy"]["relationships"]
            return rows["player:1"]["status"][2], rows["player:2"]["status"][1]

        self.assertEqual(pair("initial-known-contact"), (8, 8))
        self.assertEqual(pair("tech-appeal"), (8, 8))
        for checkpoint in ("treaty-offer", "treaty-refusal-highlight", "truce-further-business"):
            self.assertEqual(pair(checkpoint), (0x1000C, 0x1000C))
        self.assertEqual(pair("returned-to-map"), (0x8801000C, 0x8801000C))
        self.assertTrue(all(value & 4 and not value & 2 for value in pair("returned-to-map")))
        baseline = self.states["initial-known-contact"]["diplomacy"]["relationships"]
        for state in self.states.values():
            selected_targets = {"player:1": 2, "player:2": 1}
            for owner, row in state["diplomacy"]["relationships"].items():
                expected = dict(baseline[owner])
                if owner in selected_targets:
                    target = selected_targets[owner]
                    expected["status"] = expected["status"].copy()
                    expected["status"][target] = row["status"][target]
                self.assertEqual(row, expected)
