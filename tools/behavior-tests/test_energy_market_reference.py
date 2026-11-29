"""Check repeated original Economic Victory price, controls, and scheduled date."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/energy-market.json"
RECORD = UI / "observations/smacx-gog-2.0-energy-market.json"


def balance(point):
    return point["diplomacy"]["relationships"]["player:1"]["energy"]


class EnergyMarketReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        outputs = validate_observations(cls.record, cls.suite)
        cls.blocked, cls.declined, cls.approved = (outputs[case["id"]] for case in cls.suite["cases"])

    def test_exact_original_pairs_share_the_same_world_and_planetary_economics(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], "ui.energy_market.v1")
        self.assertNotEqual(ref["gaian_stock_sha256"], ref["gaian_fixture_sha256"])
        opening = self.blocked["trace"][0]["world"]
        self.assertEqual(opening["players"][0]["owned_tech_ids"], [6, 61])
        self.assertEqual((len(opening["players"]), len(opening["bases"]), len(opening["units"])), (7, 7, 7))
        for case, result in zip(self.suite["cases"], (self.blocked, self.declined, self.approved), strict=True):
            self.assertEqual([p["id"] for p in result["trace"]], case["input"]["checkpoints"])
            self.assertEqual(result["trace"][0]["world"], opening)
            self.assertEqual(result["trace"][1]["world"], opening)

    def test_shortcut_is_blocked_at_999_and_quote_opens_at_1000(self):
        staged, after = self.blocked["trace"][1:]
        self.assertEqual((balance(staged), balance(after)), (999, 999))
        self.assertEqual(after["diplomacy"]["modal"], 0)
        self.assertEqual(after["markets"]["player:1"], {"deadline_turn": 0, "stake": 0})
        for output in (self.declined, self.approved):
            staged, quote = output["trace"][1:3]
            self.assertEqual((balance(staged), balance(quote)), (1000, 1000))
            self.assertEqual(quote["diplomacy"]["modal"], 1)
            self.assertEqual(quote["paint"]["quoted_credits"], 1000)
            self.assertEqual([row["id"] for row in quote["paint"]["choices"] if row["selected"]], ["no"])
            self.assertEqual(quote["markets"], staged["markets"])

    def test_decline_preserves_treasury_and_approval_debits_exactly_the_quoted_amount(self):
        declined = self.declined["trace"][-1]
        self.assertEqual(balance(declined), 1000)
        self.assertEqual(declined["diplomacy"]["modal"], 0)
        self.assertEqual(declined["markets"]["player:1"], {"deadline_turn": 0, "stake": 0})
        before = self.approved["trace"][1]
        selected, committed, returned = self.approved["trace"][3:6]
        self.assertEqual([entry["id"] for entry in selected["paint"]["choices"] if entry["selected"]], ["yes"])
        self.assertEqual(balance(selected), balance(before))
        self.assertEqual((balance(committed), balance(returned)), (0, 0))
        self.assertEqual(committed["paint"]["expected_mission_year"], 2121)
        self.assertEqual(committed["markets"]["player:1"], {"deadline_turn": 21, "stake": 1000})
        self.assertEqual(committed["markets"], returned["markets"])
        self.assertEqual(returned["world"], before["world"])
        self.assertEqual(returned["paint"]["displayed_energy"]["value"], 0)

    def test_the_native_due_date_and_stake_persist_after_an_ordinary_elapsed_year(self):
        opening, *_, active, next_year = self.approved["trace"]
        self.assertEqual((opening["world"]["turn"], active["world"]["turn"], next_year["world"]["turn"]), (1, 1, 2))
        self.assertEqual(next_year["markets"], active["markets"])
        self.assertEqual(balance(next_year), 1)
        self.assertEqual(next_year["paint"]["displayed_energy"]["value"], 1)
        self.assertEqual(next_year["paint"]["mission_year"]["label"], "MISSION YEAR 2102")

    def test_economist_controls_and_native_actor_points_are_searchable(self):
        quote = self.approved["trace"][2]["paint"]
        self.assertEqual(quote["caption"]["glyph_bounds"], [447, 266, 577, 276])
        self.assertEqual([choice["bounds"] for choice in quote["choices"]], [[183, 420, 838, 440], [183, 442, 838, 462]])
        locations = list(walk_geometry(self.approved, ("rectangle", "point")))
        self.assertTrue(any(kind == "rectangle" and checkpoint == "market-approved" and label == "OK"
                            and space == VIEWPORT_SPACE and value == [182, 422, 840, 442]
                            for kind, path, label, checkpoint, space, value in locations))
        self.assertTrue(any(kind == "point" and checkpoint == "active-on-map" and space == MAP_TILE
                            and value == [19, 67] for kind, path, label, checkpoint, space, value in locations))
