from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


DIRECTORY = Path(__file__).with_name("state_trace")


class HotseatFirstRoundReferenceTests(unittest.TestCase):
    def test_two_humans_keep_separate_turns_and_see_sealed_handoffs(self):
        suite = read_json(DIRECTORY / "cases/hotseat-first-round.json")
        record = read_json(DIRECTORY / "observations/smacx-gog-2.0-hotseat-first-round.json")
        results = validate_observations(record, suite)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["reference"]["contract"], "ui.hotseat_first_round.v1")
        self.assertEqual(record["repeat"], 2)
        case, = suite["cases"]
        trace = results[case["id"]]["trace"]
        self.assertEqual(len(trace), 11)
        self.assertIn("ALREADY BEEN TAKEN", trace[2]["message"])
        self.assertEqual(len(trace[1]["participants"]), 1)
        self.assertEqual(len(trace[3]["participants"]), 2)
        handoffs = [row for row in trace if row.get("screen") == "handoff"]
        self.assertEqual([row["world"]["active_faction"] for row in handoffs], [1, 2, 1])
        self.assertEqual([row["world"]["year"] for row in handoffs], [1, 1, 2])
        self.assertTrue(all(row["handoff"]["upper_viewport_black"] for row in handoffs))
        for row in trace[4:]:
            world = row["world"]
            self.assertEqual({player["slot"] for player in world["players"]}, set(range(1, 8)))
            self.assertEqual([player["slot"] for player in world["players"] if player["human"]], [1, 2])
            for domain in ("bases", "units"):
                self.assertEqual({entry["faction"] for entry in world[domain]}, set(range(1, 8)))
                for entry in world[domain]:
                    self.assertTrue(0 <= entry["x"] < 40 and 0 <= entry["y"] < 80)
                    self.assertEqual(entry["x"] % 2, entry["y"] % 2)
        orders = [[unit["order"] for unit in row["world"]["units"] if unit["faction"] in (1, 2)]
                  for row in handoffs]
        self.assertEqual(orders, [[0, 0], [2, 0], [2, 2]])
