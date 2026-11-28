from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")


class SaveLoadReferenceTests(unittest.TestCase):
    def test_original_save_cancel_hold_and_load_round_trip(self):
        suite = read_json(DIRECTORY / "cases/save-load.json")
        record = read_json(DIRECTORY / "observations/smacx-gog-2.0-save-load.json")
        results = validate_observations(record, suite)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["reference"]["contract"], "save-load-v1")
        self.assertEqual(record["repeat"], 2)

        case, = suite["cases"]
        checkpoints = validate_reference_output(results[case["id"]], case["input"])
        states = {point["id"]: point["state"] for point in checkpoints}
        self.assertEqual(len(states), 10)
        roster = {f"player:{slot}" for slot in range(1, 8)}
        for state in states.values():
            self.assertEqual({player["id"] for player in state["players"]}, roster)
            self.assertEqual({unit["owner"] for unit in state["units"]}, roster)
            self.assertEqual({base["owner"] for base in state["bases"]}, roster)
            self.assertEqual(set(state["research"]), roster)

        self.assertEqual(states["first-city"], states["cancelled-save"])
        self.assertEqual(
            states["saved"], dict(states["first-city"], persistence={"screen": "map", "save_present": True})
        )
        self.assertEqual(states["restored"], states["saved"])
        self.assertEqual(
            [state["persistence"]["screen"] for state in states.values()],
            ["map", "save", "map", "save", "save", "map", "map", "load", "load-summary", "map"],
        )

        def human_order(state):
            human_unit, = [unit for unit in state["units"] if unit["owner"] == "player:1"]
            return human_unit["native_order"]

        self.assertEqual([human_order(states[key]) for key in ("saved", "held-human-unit", "restored")],
                         [0, 2, 0])
