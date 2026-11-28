from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
PLAYERS = {f"player:{slot}" for slot in range(1, 8)}
CONTACTED = 0xC801000C


def pair(state):
    rows = state["diplomacy"]["relationships"]
    return [rows["player:1"]["status"][2], rows["player:2"]["status"][1]]


class FirstContactReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/first-contact.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-first-contact.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.initial, self.hidden, self.incoming, self.selected, self.closed, self.opened, self.final = self.states.values()

    def test_seeded_placement_leaves_contact_and_fog_clear(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "first-contact-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.states), [row["id"] for row in self.case["input"]["actions"]])
        self.assertEqual(self.initial["map"], {"width": 40, "height": 80})
        self.assertEqual(pair(self.initial), [0, 0])
        self.assertEqual(pair(self.hidden), [0, 0])
        expected = deepcopy(self.initial["units"])
        self.assertEqual((expected[1]["owner"], expected[1]["x"], expected[1]["y"]), ("player:2", 1, 3))
        expected[1].update(x=19, y=71)
        self.assertEqual(self.hidden["units"], expected)
        self.assertEqual(self.hidden["diplomacy"], self.initial["diplomacy"])
        for state, occupancy in ((self.initial, 0), (self.hidden, 2)):
            tile = state["contact_locations"]["tiles"][-1]
            self.assertEqual((tile["x"], tile["y"], tile["visible_to_factions"], tile["items"] & 3), (19, 71, 0, occupancy))
            self.assertEqual(state["units"][1]["visible_to_factions"] & 2, 0)

    def test_one_legal_move_reveals_unit_and_opens_original_notice(self):
        for state in list(self.states.values())[2:]:
            player, rival = state["units"][:2]
            self.assertEqual((player["owner"], player["x"], player["y"], player["movement_spent_thirds"], player["damage"]),
                             ("player:1", 19, 69, 3, 0))
            self.assertEqual((rival["owner"], rival["x"], rival["y"], rival["movement_spent_thirds"], rival["damage"]),
                             ("player:2", 19, 71, 0, 0))
            self.assertEqual(rival["visible_to_factions"] & 2, 2)
            scout, target = state["contact_locations"]["tiles"][1:]
            self.assertEqual((scout["occupant"], target["occupant"], scout["items"] & 3, target["items"] & 3), (1, 2, 2, 2))
            self.assertEqual(target["visible_to_factions"] & 2, 2)
        encounter_locations = [state["contact_locations"]["native_encounter_xy"] for state in self.states.values()]
        self.assertEqual(encounter_locations, [[-1, -1]] * 2 + [[19, 69]] * 2 + [[-1, -1]] * 3)
        for index, state in enumerate((self.incoming, self.selected)):
            diplomacy = state["diplomacy"]
            self.assertEqual((diplomacy["modal"], diplomacy["session"], diplomacy["peer_slot"]), (1, 1, 2))
            notice = state["contact_ui"]
            self.assertEqual((notice["space"], notice["size"], notice["channel"], notice["selected"]),
                             ("viewport-pixels-top-left", [1024, 768], 10, index))
            elements = {element["id"]: element for element in notice["elements"]}
            self.assertEqual(elements["caption"]["label"], "COMMUNICATIONS OFFICER")
            self.assertEqual(elements["message"]["label"], "CHAIRMAN YANG OF THE HIVE")
            self.assertEqual(elements["caption"]["bounds"], [413, 223, 609, 233])
            self.assertEqual(elements["message"]["bounds"], [321, 250, 824, 265])
            self.assertEqual(elements["portrait"]["bounds"], [178, 244, 309, 401])
            self.assertEqual(elements["ok"]["bounds"], [183, 488, 838, 508])
            for row, top in enumerate((414, 436, 458)):
                element = elements[f"row-{row}"]
                self.assertEqual(element["bounds"], [183, top, 838, top + 20])
                self.assertEqual(element["selected"], row == index)
            self.assertEqual(notice["choices"], ["SWITCH TO MAIN VIEWSCREEN", "CLOSE THE CHANNEL",
                                                 "DISPLAY FACTION LEADER PROFILE"])

    def test_directed_status_and_all_other_world_fields_through_commlink_toggle(self):
        self.assertEqual([pair(state) for state in self.states.values()], [[0, 0]] * 4 + [[CONTACTED] * 2] * 3)
        self.assertEqual([state["contact_locations"]["commlink_window"]["visible"] for state in self.states.values()],
                         [False, False, False, False, False, True, False])
        for index, state in enumerate(self.states.values()):
            self.assertEqual(state["turn"], 1)
            self.assertEqual({player["id"] for player in state["players"]}, PLAYERS)
            self.assertEqual([player["id"] for player in state["players"] if player["is_human"]], ["player:1"])
            self.assertEqual({unit["owner"] for unit in state["units"]}, PLAYERS)
            self.assertEqual({base["owner"] for base in state["bases"]}, PLAYERS)
            self.assertEqual(state["units"][2:], self.initial["units"][2:])
            self.assertEqual(state["bases"], self.initial["bases"])
            self.assertEqual(state["research"], self.initial["research"])
            expected = deepcopy(self.initial["diplomacy"]["relationships"])
            if index >= 2:
                expected["player:1"]["last_spoke"][2] = 1
            if index >= 4:
                expected["player:1"]["status"][2] = CONTACTED
                expected["player:2"]["status"][1] = CONTACTED
            self.assertEqual(state["diplomacy"]["relationships"], expected)
        self.assertEqual(self.opened["contact_locations"]["commlink_window"]["bounds"], [886, 357, 1024, 513])
        paint = self.opened["contact_ui"]
        self.assertEqual((paint["peer"], paint["status"]), ("YANG", "TRUCE"))
        self.assertEqual(paint["contact_glyphs"], [897, 369, 932, 378])
        self.assertEqual(paint["status_glyphs"], [980, 369, 1015, 376])
        self.assertEqual(paint["list_frame"], [891, 363, 1020, 513])
        self.assertEqual(paint["commlink_button"], [908, 533, 1014, 547])

    def test_native_encounter_communication_and_status_writes(self):
        encounter, communication, *writes = self.final["first_contact_trace"]["events"]
        self.assertEqual(encounter, {"kind": "encounter", "observer": 1, "peer": 2, "x": 19, "y": 69,
                                     "fungal_tower": 0, "native_unit": 0, "turn": 1, "active": 1,
                                     "pair_status": [0, 0]})
        self.assertEqual(communication, {"kind": "communicate", "speaker": 1, "peer": 2, "option": 0,
                                         "turn": 1, "active": 1, "pair_status": [0, 0]})
        for event in writes:
            self.assertEqual((event["kind"], event["turn"], event["active"]), ("contact-status-write", 1, 1))
        human_to_rival, rival_to_human = [1, 2], [2, 1]
        actual = [(event["direction"], event["pair_status"]) for event in writes]
        self.assertEqual(actual, [(rival_to_human, [0, 0]), (human_to_rival, [0, 0])] * 4 + [
            (rival_to_human, [0, 0x10004]), (human_to_rival, [0x10004, 0x10004]),
            (rival_to_human, [0x10004, 0x10004]), (human_to_rival, [0x10004, 0x10004]),
            (rival_to_human, [0x10004, 0x10004]), (human_to_rival, [0x8801000C, 0x10004]),
            (rival_to_human, [0x8801000C, 0x8801000C]), (human_to_rival, [CONTACTED, 0x8801000C]),
            (rival_to_human, [CONTACTED, CONTACTED]),
        ])
