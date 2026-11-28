"""Verify original Laboratory Summary geometry and its Technology/Bases transition."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
OWNERS = set(range(1, 8))


class LaboratoryLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/laboratory-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-laboratory-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]

    def test_original_route_opens_switches_and_closes(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([state["id"] for state in self.trace], [
            "first-city-map", "laboratory-open", "bases-tab", "technology-restored", "laboratory-closed",
        ])
        self.assertEqual([state["selected_tab"] for state in self.trace],
                         [None, "technology", "bases", "technology", None])
        for state in (self.trace[0], self.trace[-1]):
            self.assertEqual(state["elements"], {})
            self.assertIsNone(state["laboratory_values"])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])

    def test_tab_selection_replaces_the_painted_list_and_leaves_other_geometry_fixed(self):
        original, bases, restored = [point["elements"] for point in self.trace[1:4]]
        self.assertEqual(original, restored)
        self.assertEqual(set(original), set(bases))
        changed = {key for key in original if original[key] != bases[key]}
        self.assertEqual(changed, {"technology-tab", "bases-tab", "list-row-label", "list-row-value"})
        for key, before in (("technology-tab", True), ("bases-tab", False)):
            self.assertEqual(bases[key], {**original[key], "selected": not before})
            self.assertEqual(original[key]["selected"], before)
        self.assertEqual(original["list-row-label"], {
            "role": "text", "text": "CENTAURI ECOLOGY", "bounds": [15, 609, 107, 619],
        })
        self.assertEqual(bases["list-row-label"], {
            "role": "text", "text": "GAIA'S LANDING", "bounds": [15, 609, 96, 619],
        })

    def test_progress_meters_cards_and_routes_have_measured_bounds(self):
        for frame in self.trace[1:4]:
            elements = frame["elements"]
            self.assertEqual(len(elements), 43)
            for name, element in elements.items():
                with self.subTest(checkpoint=frame["id"], element=name):
                    left, top, right, bottom = element["bounds"]
                    self.assertTrue(0 <= left < right <= 1024)
                    self.assertTrue(0 <= top < bottom <= 768)
            for identity, bounds in {
                "progress-track": [193, 52, 831, 73], "progress-marker": [193, 52, 263, 73],
                "research-card": [414, 208, 610, 369], "research-icon": [493, 261, 536, 304],
                "future-technology-connectors": [610, 255, 636, 323], "secrets": [639, 241, 829, 281],
                "gene-splicing": [639, 297, 829, 337], "explore-bar": [788, 599, 1011, 614],
                "explore-progress-marker": [788, 599, 798, 614],
            }.items():
                self.assertEqual(elements[identity]["bounds"], bounds)
        for index, control in ((2, "bases-tab"), (3, "technology-tab"), (4, "close")):
            left, top, right, bottom = self.trace[index - 1]["elements"][control]["bounds"]
            (x, y), = self.case["input"]["checkpoints"][index]["clicks"]
            self.assertTrue(left <= x < right and top <= y < bottom)

    def test_rendered_native_counter_crosscheck_and_all_player_observation(self):
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        self.assertEqual({row["id"] for row in world["players"]}, OWNERS)
        for group in ("bases", "units"):
            self.assertEqual(len(world[group]), 7)
            self.assertEqual({row["owner"] for row in world[group]}, OWNERS)
        human, = [row for row in world["players"] if row["is_human"]]
        self.assertIn(6, human["owned_tech_ids"])
        for frame in self.trace[1:4]:
            self.assertEqual(frame["laboratory_values"], {
                "cost": 9, "accumulated": human["research_accumulated"], "per_turn": 1,
            })
            self.assertEqual(frame["elements"]["selected-technology"]["text"], "BIOGENETICS")
            self.assertIn("2101", frame["elements"]["laboratory-summary"]["text"])
            self.assertIn("2110", frame["elements"]["breakthrough-schedule"]["text"])


if __name__ == "__main__":
    unittest.main()
