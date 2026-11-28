from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{owner}" for owner in range(1, 8)}


class FirstContactMapsReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/first-contact-map-exchange.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-first-contact-map-exchange.json")
        results = validate_observations(self.record, suite)
        self.cases = {}
        for case in suite["cases"]:
            points = validate_reference_output(results[case["id"]], case["input"])
            branch = case["input"]["fixture"]["reply"]
            self.cases[branch] = {point["id"]: point["state"] for point in points}
        self.accept = self.cases["accept"]
        self.decline = self.cases["decline"]

    def test_independent_repeat_binding_and_same_frozen_pending_offer(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["profile"], "first-contact-map-exchange-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.accept), ["map-offer", "accept-choice", "confirmed"])
        self.assertEqual(list(self.decline), ["map-offer", "confirmed"])
        self.assertEqual(self.accept["map-offer"], self.decline["map-offer"])
        preceding = read_json(DIRECTORY / "observations/smacx-gog-2.0-first-contact-active-channel.json")
        self.assertEqual(self.record["reference"]["map_sha256"], preceding["reference"]["map_sha256"])
        pending = preceding["observations"][0]["output"]["checkpoints"][-1]["state"]
        self.assertEqual({k: v for k, v in pending.items() if k != "first_contact_trace"},
                         {k: v for k, v in self.accept["map-offer"].items() if k != "map_knowledge"})

    def test_each_of_1600_original_masks_and_all_seven_factions(self):
        for points in self.cases.values():
            for state in points.values():
                self.assertEqual(state["turn"], 1)
                self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
                self.assertEqual([player["id"] for player in state["players"] if player["is_human"]], ["player:1"])
                self.assertEqual(set(state["research"]), OWNERS)
                self.assertEqual({actor["owner"] for actor in state["units"]}, OWNERS)
                self.assertEqual({base["owner"] for base in state["bases"]}, OWNERS)
                knowledge = state["map_knowledge"]
                self.assertEqual((knowledge["half_width"], knowledge["tile_count"], knowledge["tile_stride_bytes"]),
                                 (20, 1600, 44))
                masks = knowledge["tile_visibility_masks"]
                self.assertEqual(len(masks), 1600)
                self.assertTrue(all(type(mask) is int and 0 <= mask <= 255 for mask in masks))
                counts = [sum(bool(mask & (1 << owner)) for mask in masks) for owner in range(1, 8)]
                self.assertEqual(knowledge["visible_tile_count_by_player"], counts)
        baseline = self.accept["map-offer"]["map_knowledge"]
        self.assertEqual(baseline["visible_tile_count_by_player"], [22, 22, 21, 21, 21, 21, 21])
        self.assertEqual(self.accept["accept-choice"]["map_knowledge"], baseline)
        self.assertEqual(self.decline["confirmed"]["map_knowledge"], baseline)
        result = self.accept["confirmed"]
        traded = result["map_knowledge"]
        self.assertEqual(traded["visible_tile_count_by_player"], [43, 43, 21, 21, 21, 21, 21])
        self.assertEqual(traded["other_tile_fields_sha256"], baseline["other_tile_fields_sha256"])
        changed = []
        for index, (before, after) in enumerate(zip(baseline["tile_visibility_masks"], traded["tile_visibility_masks"], strict=True)):
            self.assertEqual(before & ~6, after & ~6)
            if before != after:
                y, column = divmod(index, 20)
                changed.append({"x": column * 2 + y % 2, "y": y, "offset_bytes": index * 44,
                                "before": before, "after": after})
        self.assertEqual(result["map_exchange"]["changed_tiles"], changed)
        self.assertEqual(len(changed), 42)
        self.assertEqual(sum(row["before"] == 2 and row["after"] == 6 for row in changed), 21)
        self.assertEqual(sum(row["before"] == 4 and row["after"] == 6 for row in changed), 21)
        self.assertEqual(baseline["traded_maps_masks_by_player"], [0] * 7)
        self.assertEqual(traded["traded_maps_masks_by_player"], [6, 2, 0, 0, 0, 0, 0])
        self.assertEqual([base["mask"] for base in baseline["base_visibility"][:2]], [2, 4])
        self.assertEqual([base["mask"] for base in traded["base_visibility"][:2]], [6, 6])
        self.assertEqual([base["reported_population_bytes"] for base in traded["base_visibility"][:2]],
                         [[0, 1, 1, 0, 0, 0, 0, 0]] * 2)
        self.assertEqual(traded["base_visibility"][2:], baseline["base_visibility"][2:])

    def test_original_visibility_writes_and_two_coordinate_reads(self):
        accepted = self.accept["confirmed"]["map_exchange"]
        declined = self.decline["confirmed"]["map_exchange"]
        self.assertEqual(declined, {"reply": "decline", "events": [], "changed_tiles": []})
        events = accepted["events"]
        self.assertEqual([(row["tile"], row["tile_masks"], row["traded_maps"]) for row in events], [
            ([19, 67], [6, 4], [0, 2]), ([19, 67], [6, 4], [0, 2]), ([1, 3], [6, 6], [6, 2]),
            ([19, 67], [6, 6], [6, 2]), ([19, 67], [6, 6], [6, 2]), ([1, 3], [6, 6], [6, 2]),
        ])
        self.assertTrue(all(row["kind"] == "tile-visibility-write" and row["turn"] == 1 and row["active"] == 1
                            for row in events))

    def test_real_reply_focus_and_following_painted_treaty_controls(self):
        self.assertEqual(self.accept["map-offer"]["contact_ui"]["selected"], 0)
        picked = self.accept["accept-choice"]["contact_ui"]
        self.assertEqual(picked["selected"], 1)
        row = picked["paint"]["choices"][1]
        self.assertEqual((row["id"], row["bounds"], row["highlighted"]), ("exchange-maps", [211, 327, 808, 347], True))
        self.assertEqual(self.decline["map-offer"]["contact_ui"]["paint"]["choices"][0]["id"], "keep-maps-private")
        first = self.accept["map-offer"]
        for points in self.cases.values():
            state = points["confirmed"]
            ui = state["contact_ui"]
            self.assertEqual((ui["view"], ui["heading"], ui["topics"], ui["selected"]),
                             ("treaty-offer", "HIVE - MAGNANIMOUS", ["TREATY", "OF FRIENDSHIP"], 0))
            self.assertEqual(ui["registry"]["native_choices"], {"count": 2, "selected": 0})
            self.assertEqual(ui["paint"]["ok"], [211, 505, 811, 525])
            self.assertEqual([(row["id"], row["bounds"], row["highlighted"]) for row in ui["paint"]["choices"]], [
                ("accept-treaty", [211, 305, 808, 325], True),
                ("refuse-treaty", [211, 327, 808, 347], False),
            ])
            for field in ("players", "units", "bases", "research"):
                self.assertEqual(state[field], first[field])
            pair = state["diplomacy"]["relationships"]
            self.assertEqual([pair["player:1"]["status"][2], pair["player:2"]["status"][1]], [0x01010004] * 2)
