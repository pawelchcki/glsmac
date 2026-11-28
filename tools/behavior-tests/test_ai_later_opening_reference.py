from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}
MORGAN = "player:4"
UNIVERSITY = "player:3"
GAIANS = "player:1"


def owned_base(state, owner):
    base, = [base for base in state["bases"] if base["owner"] == owner]
    return base


class AILaterOpeningReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/ai-later-opening-turns.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-later-opening-turns.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        points = validate_reference_output(outputs[case["id"]], case["input"])
        self.states = {2100 + point["state"]["turn"]: point["state"] for point in points}

    def test_repeat_and_complete_roster_for_every_round(self):
        self.assertEqual(self.record["reference"]["profile"], "ai-later-opening-turns-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(list(self.states), list(range(2101, 2110)))
        self.assertEqual([len(state["units"]) for state in self.states.values()],
                         [7, 7, 7, 7, 7, 7, 7, 8, 9])
        initial = self.states[2101]
        expected_bases = [(base["id"], base["x"], base["y"]) for base in initial["bases"]]
        for state in self.states.values():
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual([row["id"] for row in state["players"] if row["is_human"]], [GAIANS])
            self.assertEqual(len(state["players"]), 7)
            self.assertEqual(len(state["bases"]), 7)
            self.assertEqual({row["id"] for row in state["players"]}, OWNERS)
            self.assertEqual({row["owner"] for row in state["units"]}, OWNERS)
            self.assertEqual({row["owner"] for row in state["bases"]}, OWNERS)
            self.assertEqual(set(state["research"]), OWNERS)
            self.assertEqual([(base["id"], base["x"], base["y"]) for base in state["bases"]],
                             expected_bases)
            for unit in state["units"]:
                x, y = unit["x"], unit["y"]
                self.assertTrue(0 <= x < 40 and 0 <= y < 80 and (x + y) % 2 == 0)

    def test_first_year_endpoints_agree_with_independent_opening_trace(self):
        old_record = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-opening-turns.json")
        prior = old_record["observations"][0]["output"]["checkpoints"]
        endpoint_ids = {"first-city", "year-2102", "year-2103"}
        for checkpoint in prior:
            if checkpoint["id"] not in endpoint_ids:
                continue
            expected = checkpoint["state"]
            actual = self.states[2100 + expected["turn"]]
            units = [{key: value for key, value in unit.items() if key != "home_base"}
                     for unit in actual["units"]]
            self.assertEqual(dict(actual, units=units), expected)

    def test_every_computer_starting_unit_changes_tile_each_round(self):
        initial = self.states[2101]
        previous = {unit["id"]: (unit["x"], unit["y"]) for unit in initial["units"]}
        starting_ids = set(previous)
        controlled = next(unit["id"] for unit in initial["units"] if unit["owner"] == GAIANS)
        rover = next(unit["id"] for unit in initial["units"] if unit["prototype"] == "scout-rover")
        route = {}
        for year, state in list(self.states.items())[1:]:
            current = {unit["id"]: (unit["x"], unit["y"]) for unit in state["units"]
                       if unit["id"] in starting_ids}
            self.assertEqual(set(current), starting_ids)
            self.assertEqual(current[controlled], (19, 67))
            for unit_id in starting_ids - {controlled}:
                self.assertNotEqual(previous[unit_id], current[unit_id])
            route[year] = current[rover]
            previous = current
        self.assertEqual((route[2104], route[2105], route[2109]), ((39, 19), (1, 19), (9, 19)))

    def test_university_and_morgan_acquire_their_previous_research_targets(self):
        def research(year, owner):
            return self.states[year]["research"][owner]

        self.assertEqual([research(year, UNIVERSITY)["accumulated"] for year in range(2103, 2108)],
                         [2, 4, 7, 9, 0])
        self.assertEqual([research(year, MORGAN)["accumulated"] for year in range(2103, 2109)],
                         [1, 3, 5, 7, 9, 0])
        for year, owner, technology in ((2107, UNIVERSITY, 32), (2108, MORGAN, 45)):
            before, after = research(year - 1, owner), research(year, owner)
            self.assertEqual(before["target_id"], technology)
            self.assertEqual(set(after["owned_tech_ids"]) - set(before["owned_tech_ids"]), {technology})
            self.assertEqual(after["target_id"], 0)
            self.assertEqual(after["accumulated"], 0)

    def test_natural_births_match_home_projects_and_stock(self):
        for year, owner, prototype, project_id, stock, location in (
            (2108, GAIANS, "formers", 1, 15, (19, 67)),
            (2109, MORGAN, "synthmetal-sentinels", 256, 19, (37, 53)),
        ):
            before, after = self.states[year - 1], self.states[year]
            existing_ids = {unit["id"] for unit in before["units"]}
            birth, = [unit for unit in after["units"] if unit["id"] not in existing_ids]
            home_before = owned_base(before, owner)
            home_after = owned_base(after, owner)
            self.assertEqual(birth["owner"], owner)
            self.assertEqual(birth["prototype"], prototype)
            self.assertEqual(birth["home_base"], home_before["id"])
            self.assertEqual((birth["x"], birth["y"]), location)
            self.assertEqual(home_before["project"], {"id": project_id, "name": prototype})
            self.assertEqual(home_before["resources"]["minerals"], stock)
            self.assertEqual(home_after["project"], {"id": 0, "name": "colony-pod"})
            self.assertEqual(home_after["resources"]["minerals"], 0)
        former_before = next(unit for unit in self.states[2108]["units"] if unit["prototype"] == "formers")
        former_after = next(unit for unit in self.states[2109]["units"] if unit["id"] == former_before["id"])
        guard = next(unit for unit in self.states[2109]["units"] if unit["prototype"] == "synthmetal-sentinels")
        self.assertEqual((former_before["order_code"], former_after["order_code"]), (0, 2))
        self.assertEqual((guard["order_code"], guard["movement_spent_thirds"]), (2, 3))
