from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
EXCHANGE_FLAG = 0x01000000


class FirstContactActiveReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/first-contact-active-channel.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-first-contact-active-channel.json")
        self.case, = suite["cases"]
        output = validate_observations(self.record, suite)[self.case["id"]]
        points = validate_reference_output(output, self.case["input"])
        self.states = {point["id"]: point["state"] for point in points}
        self.incoming = self.states["incoming-contact"]
        self.map_offer = self.states["map-exchange-offer"]

    def test_repeat_binding_and_same_original_encounter_before_choice(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "first-contact-active-channel-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.states), [action["id"] for action in self.case["input"]["actions"]])
        original_suite = read_json(DIRECTORY / "cases/first-contact.json")
        original_record = read_json(DIRECTORY / "observations/smacx-gog-2.0-first-contact.json")
        original_case, = original_suite["cases"]
        old = validate_observations(original_record, original_suite)[original_case["id"]]
        self.assertEqual(list(self.states.values())[:3], [point["state"] for point in old["checkpoints"][:3]])
        self.assertEqual(self.record["reference"]["map_sha256"], original_record["reference"]["map_sha256"])
        self.assertEqual(self.incoming["contact_ui"]["selected"], 0)
        self.assertEqual(self.incoming["contact_ui"]["channel"], 10)

    def test_actual_portrait_choices_and_new_map_offer(self):
        expected = (("hive-greeting", "HIVE - NONCOMMITTAL", None, ()),
                    ("technology-offer", "HIVE - NONCOMMITTAL", 0,
                     ("decline-exchange", "accept-exchange", "consult-datalinks")),
                    ("select-technology-exchange", "HIVE - NONCOMMITTAL", 1,
                     ("decline-exchange", "accept-exchange", "consult-datalinks")),
                    ("map-exchange-offer", "HIVE - MAGNANIMOUS", 0,
                     ("keep-maps-private", "exchange-maps", "consult-datalinks")))
        for phase, heading, selected, choices in expected:
            ui = self.states[phase]["contact_ui"]
            self.assertEqual((ui["heading"], ui["selected"]), (heading, selected))
            self.assertEqual((ui["space"], ui["size"]), ("viewport-pixels-top-left", [1024, 768]))
            self.assertEqual(ui["paint"]["frames"]["portrait-frame"], [206, 137, 337, 294])
            registry = {node["id"]: node for node in ui["registry"]["popup"]}
            self.assertEqual(registry["diplomacy-popup"]["viewport_bounds"], [178, 105, 878, 555])
            self.assertEqual(ui["paint"]["ok"], [211, 505, 811, 525])
            self.assertEqual(registry["dialog-0/ok"]["viewport_bounds"], ui["paint"]["ok"])
            self.assertEqual(ui["registry"]["native_choices"], None if selected is None else
                             {"count": len(choices), "selected": selected})
            self.assertEqual([row["id"] for row in ui["paint"]["choices"]], list(choices))
            for index, row in enumerate(ui["paint"]["choices"]):
                top = 305 + 22 * index
                self.assertEqual(row["bounds"], [211, top, 808, top + 20])
                self.assertEqual(row["highlighted"], index == selected)
        self.assertEqual(self.states["technology-offer"]["contact_ui"]["topics"], ["DOCTRINE: LOYALTY", "CENTAURI ECOLOGY"])
        self.assertEqual(self.map_offer["contact_ui"]["topics"], ["EXCHANGE CARTOGRAPHIC INFORMATION"])
        notice = self.states["acquired-doctrine-loyalty"]["contact_ui"]
        self.assertEqual((notice["title"], notice["technology"]), ("WE HAVE ACQUIRED TECHNOLOGY", "DOCTRINE: LOYALTY"))
        self.assertEqual(notice["title_bounds"], [382, 104, 637, 117])
        self.assertEqual(notice["technology_bounds"], [386, 136, 641, 175])
        self.assertEqual(notice["ok"], {"label": "OK", "bounds": [252, 649, 772, 669],
                                        "glyph_bounds": [502, 654, 521, 664]})

    def test_observed_exchange_and_no_other_world_or_roster_change(self):
        for index, state in enumerate(list(self.states.values())[3:], start=3):
            for field in ("turn", "map", "players", "bases", "units", "contact_locations"):
                self.assertEqual(state[field], self.incoming[field])
            research = deepcopy(self.incoming["research"])
            rows = deepcopy(self.incoming["diplomacy"]["relationships"])
            if index >= 6:
                for owner, peer in ((1, 2), (2, 1)):
                    key = f"player:{owner}"
                    research[key]["owned_tech_ids"] = [6, 43]
                    rows[key]["agenda"][peer] = 384
                    rows[key]["status"][peer] = EXCHANGE_FLAG
            if index == 7:
                rows["player:2"]["friction"][1] = 0
            self.assertEqual(state["research"], research)
            self.assertEqual(state["diplomacy"]["relationships"], rows)
            self.assertEqual([rows["player:1"]["status"][2] & 8, rows["player:2"]["status"][1] & 8], [0, 0])
            native = state["diplomacy"]
            self.assertEqual((native["modal"], native["session"], native["peer_slot"]), (1, 1, 2))

    def test_hardware_connects_actual_encounter_and_exchange_writes(self):
        encounter, communicate, *writes = self.map_offer["first_contact_trace"]["events"]
        self.assertEqual((encounter["kind"], encounter["observer"], encounter["peer"], encounter["x"], encounter["y"]),
                         ("encounter", 1, 2, 19, 69))
        self.assertEqual((communicate["kind"], communicate["speaker"], communicate["peer"], communicate["option"]),
                         ("communicate", 1, 2, 0))
        self.assertEqual(encounter["pair_status"], [0, 0])
        self.assertEqual(communicate["pair_status"], [0, 0])
        self.assertEqual([(event["direction"], event["pair_status"]) for event in writes], [
            ([2, 1], [0, 0]), ([1, 2], [0, 0]), ([2, 1], [0, 0]), ([1, 2], [0, 0]),
            ([2, 1], [0, EXCHANGE_FLAG]), ([1, 2], [EXCHANGE_FLAG, EXCHANGE_FLAG]),
        ])
        self.assertTrue(all(event["kind"] == "contact-status-write" and event["active"] == 1
                            and event["turn"] == 1 for event in writes))
