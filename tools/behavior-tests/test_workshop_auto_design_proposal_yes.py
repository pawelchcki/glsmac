"""Verify the original Operations Director's affirmative Auto Design branch."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
ENABLED = "design-workshop-research-auto-design"
YES = "design-workshop-auto-design-proposal-yes"


class WorkshopAutoDesignProposalYesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {}
        for pack in (ENABLED, YES):
            receipt = UI / "observations" / f"smacx-gog-2.0-{pack}.json"
            cases = read_json(UI / "cases" / f"{pack}.json")
            record = read_json(receipt)
            trace, = validate_observations(record, cases).values()
            cls.packs[pack] = record, trace, sha256(receipt.read_bytes()).hexdigest()
        enabled, actual = [cls.packs[name][1] for name in (ENABLED, YES)]
        cls.paired = {row["action"]: row for row in enabled["trace"]}
        cls.points = {row["action"]: row for row in actual["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_fresh_pairs_share_the_exact_independent_original_prefix(self):
        enabled, _, digest = self.packs[ENABLED]
        accepted, output, _ = self.packs[YES]
        self.assertEqual((enabled["repeat"], accepted["repeat"]), (2, 2))
        self.assertEqual(digest, "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4")
        self.assertEqual(output["pair_sha256"], digest)
        self.assertEqual(output["verified_prefix_count"], 34)
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(accepted["reference"][key], enabled["reference"][key])
        for point in ("auto-design-proposal", "focus-show-proposals"):
            self.assertEqual(self.points[point], self.paired[point])

    def test_real_yes_confirmation_opens_workshop(self):
        default, focused, confirmed = [self.points[name] for name in (
            "auto-design-proposal", "focus-show-proposals", "accept-proposal",
        )]
        self.assertTrue(self.elements(default["action"])["proposal-no"]["selected"])
        self.assertTrue(self.elements(focused["action"])["proposal-yes"]["selected"])
        self.assertEqual(confirmed["control"], [509, 401])
        self.assertEqual(confirmed["screen"], "workshop")
        self.assertEqual(self.elements("accept-proposal")["workshop-caption"]["label"], "DESIGN WORKSHOP")
        self.assertEqual(self.elements("focus-show-proposals")["proposal-ok"]["bounds"], [182, 392, 839, 412])
        self.assertEqual(self.elements("accept-proposal")["cancel"]["bounds"], [675, 515, 780, 535])

    def test_automatic_open_selects_existing_recon_rover_and_centers_its_roster_card(self):
        point = self.points["accept-proposal"]
        self.assertEqual(point["draft"], {
            "slot": 64, "chassis_id": 1, "weapon_id": 1, "armor_id": 0, "reactor_id": 1,
            "ability_flags": 0, "custom_name": "",
        })
        self.assertEqual(point["workshop_quote"], {
            "status": "EXAMINING PREVIOUS DESIGN", "preview_name": "RECON ROVER", "cost_minerals": 16,
        })
        layout = self.elements("accept-proposal")
        self.assertEqual([row["id"] for row in layout.values()
                          if row["id"].startswith("roster-") and row.get("selected")], ["roster-5"])
        self.assertEqual((layout["roster-5"]["label"], layout["roster-5"]["bounds"]),
                         ("1. RECON", [387, 706, 457, 756]))
        self.assertEqual((layout["roster-6"]["label"], layout["roster-6"]["bounds"], layout["roster-6"]["selected"]),
                         ("2. SCOUT", [459, 706, 529, 756], False))
        self.assertEqual(self.paired["mobility-workshop"]["draft"]["slot"], 66)

    def test_dismissing_recon_presents_scout_without_reopening_from_the_map(self):
        scout = self.points["cancel-recon-proposal"]
        self.assertEqual(scout["screen"], "workshop")
        self.assertEqual(scout["control"], [725, 524])
        self.assertEqual(scout["pointer_move"], [10, 10])
        self.assertEqual(scout["draft"], {
            "slot": 65, "chassis_id": 1, "weapon_id": 0, "armor_id": 0, "reactor_id": 1,
            "ability_flags": 0, "custom_name": "",
        })
        self.assertEqual(scout["workshop_quote"], {
            "status": "EXAMINING PREVIOUS DESIGN", "preview_name": "SCOUT ROVER", "cost_minerals": 16,
        })
        layout = self.elements("cancel-recon-proposal")
        self.assertEqual((layout["roster-5"]["label"], layout["roster-5"]["bounds"], layout["roster-5"]["selected"]),
                         ("2. SCOUT", [387, 706, 457, 756], True))
        self.assertEqual((layout["roster-4"]["label"], layout["roster-4"]["bounds"], layout["roster-4"]["selected"]),
                         ("1. RECON", [315, 706, 385, 756], False))
        self.assertEqual(self.points["cancel-scout-proposal"]["control"], scout["control"])

    def test_proposal_changes_neither_prototypes_nor_relevant_all_player_state(self):
        baseline = self.points["auto-design-proposal"]
        after_research_choice = self.paired["choose-flexibility"]["world"]
        expected = baseline["world"]
        for action, state in self.points.items():
            with self.subTest(action=action):
                if action == "choose-flexibility":
                    expected = after_research_choice
                self.assertEqual(state["world"], expected)
                self.assertEqual(state["world"]["turn"], 6)
                self.assertEqual([row["id"] for row in state["world"]["players"]], list(range(1, 8)))
                self.assertEqual(state["prototypes"], baseline["prototypes"])
                self.assertEqual(state["queue"], {"current": 1, "waiting": []})
        rows = {row["slot"]: row for row in baseline["prototypes"]}
        self.assertEqual((rows[64]["name"], rows[65]["name"]), ("Recon Rover", "Scout Rover"))
        self.assertTrue(rows[64]["prototyped"] and rows[65]["prototyped"])
        self.assertTrue(rows[20]["obsolete_for_player"])

    def test_research_and_city_production_match_after_exiting_workshop(self):
        returned = self.points["cancel-scout-proposal"]
        self.assertEqual(returned["screen"], "goals")
        self.assertEqual(returned["locations"], self.paired["post-mobility-goals"]["locations"])
        self.assertIsNone(returned["draft"])
        for name in ("choose-flexibility", "mobility-city", "mobility-production",
                     "cancel-mobility-production", "close-mobility-city"):
            self.assertEqual(self.points[name], self.paired[name])
        picker = self.points["mobility-production"]["picker"]
        self.assertEqual([row["label"] for row in picker["options"][:2]], ["Recon Rover", "Scout Rover"])
        self.assertEqual(picker["options"][picker["selected_index"]]["label"], "Formers")

    def test_measured_location_rectangles_have_unique_ids_and_valid_parents(self):
        for action, point in self.points.items():
            with self.subTest(action=action):
                layout = point["locations"]
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = self.elements(action)
                self.assertEqual(len(ids), len(layout["elements"]))
                for row in layout["elements"]:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"] is not None:
                        self.assertIn(row["parent"], ids)


if __name__ == "__main__":
    unittest.main()
