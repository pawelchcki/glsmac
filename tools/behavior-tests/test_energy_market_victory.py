"""Check the original Economic Victory schedule, intervening research, and ending."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/energy-market-victory.json"
RECORD = UI / "observations/smacx-gog-2.0-energy-market-victory.json"
PRIOR_CASES = UI / "cases/energy-market.json"
PRIOR_RECORD = UI / "observations/smacx-gog-2.0-energy-market.json"


class EconomicVictoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.suite = read_json(CASES)
        cls.output, = validate_observations(cls.record, cls.suite).values()
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}

    def test_exact_original_provenance_and_action_order(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.energy_market_victory.v1")
        case, = self.suite["cases"]
        self.assertEqual(list(self.points), case["input"]["checkpoints"])
        prefix = validate_observations(read_json(PRIOR_RECORD), read_json(PRIOR_CASES))
        accepted = prefix["original-energy-market-approve"]["trace"]
        self.assertEqual([{key: value for key, value in point.items() if key != "year"}
                          for point in self.trace[:6]], accepted[:6])
        self.assertEqual(self.points["year-2102"]["world"], accepted[6]["world"])

    def test_twenty_ordinary_elapsed_years_reach_the_scheduled_deadline(self):
        active = self.points["active-on-map"]
        self.assertEqual(active["markets"]["player:1"], {"deadline_turn": 21, "stake": 1000})
        self.assertEqual(active["diplomacy"]["relationships"]["player:1"]["energy"], 0)
        self.assertEqual(list(dict.fromkeys(point["year"] for point in self.trace)), list(range(2101, 2122)))
        for point in self.trace[5:]:
            with self.subTest(checkpoint=point["id"]):
                self.assertEqual(point["world"]["turn"], point["year"] - 2100)
                self.assertEqual(point["markets"], active["markets"])
        self.assertEqual(self.points["year-2120"]["diplomacy"]["modal"], 0)
        victory = self.points["victory-notice"]
        self.assertEqual(victory["diplomacy"]["modal"], 1)
        self.assertEqual(victory["paint"]["caption"]["label"], "ECONOMIC VICTORY!")
        self.assertEqual(victory["paint"]["turn_hud"]["mission_year"]["label"], "MISSION YEAR 2121")
        self.assertEqual(victory["diplomacy"]["relationships"]["player:1"]["energy"], 19)

    def test_original_research_events_interrupt_the_ordinary_map(self):
        prior, first, later_prior, later = (
            self.points[name] for name in ("year-2110", "breakthrough-2111", "year-2117", "breakthrough-2118"))
        self.assertEqual([point["world"]["players"][0]["owned_tech_ids"]
                          for point in (prior, first, later_prior, later)],
                         [[6, 61], [0, 6, 61], [0, 6, 61], [0, 6, 61, 78]])
        self.assertEqual(first["paint"]["technology"]["label"], "BIOGENETICS")
        self.assertEqual(later["paint"]["technology"]["label"], "PROGENITOR PSYCH")
        for year in (2105, 2111):
            priorities = self.points[f"research-priorities-{year}"]["paint"]["priorities"]
            self.assertEqual([row["label"] for row in priorities], ["EXPLORE", "DISCOVER", "BUILD", "CONQUER"])
            self.assertEqual([row["checked"] for row in priorities], [True, False, False, False])
        self.assertEqual(self.points["research-chronicle"]["paint"]["chronicle"]["year"], 2111)
        self.assertEqual(self.points["year-2111"]["diplomacy"]["modal"], 0)
        self.assertEqual(self.points["year-2118"]["diplomacy"]["modal"], 0)

    def test_final_sequence_preserves_all_seven_players_and_world_positions(self):
        end = self.trace[-5:]
        self.assertEqual([point["surface"] for point in end],
                         ["victory-notice", "victory-chronicle", "victory-memorial",
                          "epilogue-notice", "epilogue-page"])
        self.assertEqual(end[1]["paint"]["chronicle"]["year"], 2121)
        self.assertEqual([point["paint"]["control"]["label"] for point in end[1:3]], ["BACK", "CLOSE"])
        self.assertEqual(end[3]["paint"]["attribution"]["label"], "THE BOOK OF PLANET")
        for point in self.trace:
            with self.subTest(checkpoint=point["id"]):
                self.assertEqual(len(point["world"]["players"]), 7)
                self.assertEqual(set(point["diplomacy"]["relationships"]),
                                 {f"player:{slot}" for slot in range(1, 8)})
        for point in end:
            self.assertEqual(point["world"], end[0]["world"])
        self.assertEqual((len(end[0]["world"]["bases"]), len(end[0]["world"]["units"])), (7, 13))

    def test_locations_are_searchable_in_their_original_coordinate_spaces(self):
        locations = list(walk_geometry(self.output, ("rectangle", "point")))
        for checkpoint, kind, space, expected in (
            ("victory-notice", "rectangle", VIEWPORT_SPACE, [182, 422, 840, 442]),
            ("victory-memorial", "rectangle", VIEWPORT_SPACE, [469, 288, 556, 374]),
            ("epilogue-notice", "rectangle", VIEWPORT_SPACE, [211, 482, 811, 502]),
            ("epilogue-page", "rectangle", VIEWPORT_SPACE, [25, 244, 640, 516]),
            ("victory-notice", "point", MAP_TILE, [19, 67]),
        ):
            with self.subTest(checkpoint=checkpoint, location=expected):
                self.assertTrue(any((k, c, s, v) == (kind, checkpoint, space, expected)
                                    for k, _, _, c, s, v in locations))
        viewports = [value for kind, _, _, _, space, value in locations
                     if kind == "rectangle" and space == VIEWPORT_SPACE]
        self.assertTrue(all(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768
                            for x1, y1, x2, y2 in viewports))
