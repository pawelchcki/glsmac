from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


DIRECTORY = Path(__file__).with_name("ui")


class MultiplayerSetupReferenceTests(unittest.TestCase):
    def test_transport_and_role_selection_and_return_paths(self):
        suite = read_json(DIRECTORY / "cases/multiplayer-setup.json")
        record = read_json(DIRECTORY / "observations/smacx-gog-2.0-multiplayer-setup.json")
        output = validate_observations(record, suite)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["reference"]["contract"], "ui.multiplayer_setup.v1")
        self.assertEqual(record["repeat"], 2)

        case, = suite["cases"]
        trace = output[case["id"]]["trace"]
        self.assertEqual(len(trace), len(case["input"]["actions"]) + 1)
        self.assertEqual([point["kind"] for point in trace], [
            "sliding-menu", "transport", "transport", "host-or-join", "host-or-join",
            "sliding-menu", "transport", "transport", "sliding-menu", "sliding-menu",
        ])
        self.assertEqual(trace[1], trace[2])
        self.assertEqual(trace[1], trace[6])
        self.assertEqual(len(trace[1]["entries"]), 5)
        self.assertEqual(trace[1]["selected"], ["INTERNET TCP/IP CONNECTION FOR DIRECTPLAY"])
        self.assertEqual(trace[3]["entries"], ["HOST", "JOIN"])
        self.assertEqual(trace[3]["selected"], ["HOST"])
        self.assertEqual(trace[4]["selected"], ["JOIN"])
        self.assertEqual(trace[5]["selected"], ["MULTIPLAYER"])
        self.assertEqual(trace[7]["selected"], ["HOTSEAT/PLAY-BY-EMAIL"])
        self.assertEqual(trace[8]["entries"], [
            "NEW MULTIPLAYER GAME", "MULTIPLAYER SCENARIO", "LOAD MULTIPLAYER GAME",
        ])
        self.assertEqual(trace[8]["selected"], ["NEW MULTIPLAYER GAME"])
        self.assertEqual(trace[9], trace[5])
