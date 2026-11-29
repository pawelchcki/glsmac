"""Check the paired original Auto-prune on and off recordings without assets."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
ENABLED = "design-workshop-research-auto-design"
DISABLED = "design-workshop-research-auto-prune-off"
DESIGN = "DESIGN UNITS AUTOMATICALLY."
PRUNE = "AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED)."


class WorkshopAutoPruneOffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {}
        for pack in (ENABLED, DISABLED):
            path = UI / "observations" / f"smacx-gog-2.0-{pack}.json"
            cases = read_json(UI / "cases" / f"{pack}.json")
            record = read_json(path)
            output, = validate_observations(record, cases).values()
            cls.packs[pack] = record, output, sha256(path.read_bytes()).hexdigest()
        cls.enabled = {row["action"]: row for row in cls.packs[ENABLED][1]["trace"]}
        cls.disabled = {row["action"]: row for row in cls.packs[DISABLED][1]["trace"]}

    def elements(self, checkpoint, points=None):
        source = self.disabled if points is None else points
        return {row["id"]: row for row in source[checkpoint]["locations"]["elements"]}

    def designs(self, checkpoint, points=None):
        source = self.disabled if points is None else points
        return {row["slot"]: row for row in source[checkpoint]["prototypes"]}

    def test_pinned_original_pair_and_source_identity(self):
        default, _, digest = self.packs[ENABLED]
        disabled, actual, _ = self.packs[DISABLED]
        self.assertEqual((default["repeat"], disabled["repeat"]), (2, 2))
        self.assertEqual(digest, "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4")
        self.assertEqual(actual["pair_sha256"], digest)
        for key in ("assets_sha256", "executable_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(default["reference"][key], disabled["reference"][key])

    def test_single_preference_changes_and_persists_after_commit(self):
        points = (("stock-auto-settings", True), ("draft-prune-off", False), ("reopen-committed-prune", False),
                  ("final-auto-settings", False))
        for name, checked in points:
            with self.subTest(checkpoint=name):
                settings = {row["label"]: row for row in self.elements(name).values() if row["role"] == "checkbox"}
                self.assertTrue(settings[DESIGN]["selected"])
                self.assertIs(settings[PRUNE]["selected"], checked)
                self.assertEqual(settings[PRUNE]["bounds"][:2], [418, 211] if checked else [419, 212])
        self.assertEqual(self.disabled["draft-prune-off"]["control"], [427, 220])
        self.assertEqual(self.disabled["accept-settings"]["control"], [300, 496])
        self.assertEqual(self.disabled["reopen-committed-prune"]["control"], "ctrl+p")

    def test_same_original_unlocks_and_complete_all_player_state(self):
        for name in self.enabled.keys() & self.disabled.keys():
            with self.subTest(checkpoint=name):
                self.assertEqual(self.enabled[name]["world"], self.disabled[name]["world"])
                self.assertEqual([row["id"] for row in self.disabled[name]["world"]["players"]], list(range(1, 8)))
        self.assertEqual(self.elements("physics-breakthrough")["unit-advance"]["label"], "LASER (2)")
        self.assertEqual(self.elements("mobility-breakthrough")["unit-advance"]["label"], "SPEEDER (2)")
        self.assertEqual(self.disabled["physics-workshop"]["draft"], self.enabled["physics-workshop"]["draft"])
        self.assertEqual(self.disabled["physics-production"]["picker"], self.enabled["physics-production"]["picker"])

    def test_research_still_creates_both_rovers_and_preserves_the_old_obsolete_flag(self):
        actions = ("mobility-breakthrough", "acknowledge-mobility", "mobility-workshop", "mobility-production", "finish")
        baseline = self.designs("mobility-breakthrough", self.enabled)
        before = self.designs("physics-breakthrough")
        for action in actions:
            with self.subTest(checkpoint=action):
                actual = self.designs(action)
                self.assertEqual(actual, baseline | {20: before[20]})
                self.assertEqual(actual.keys() - before.keys(), {64, 65})
                self.assertEqual([(actual[slot]["name"], actual[slot]["prototyped"]) for slot in (64, 65)],
                                 [("Recon Rover", True), ("Scout Rover", True)])
                self.assertTrue(baseline[20]["obsolete_for_player"])
                self.assertFalse(actual[20]["obsolete_for_player"])
                self.assertEqual(actual[20]["name"], "Unity Mining Laser")

    def test_proposal_preview_and_city_choices_match_the_default_automation_case(self):
        proposal = self.disabled["acknowledge-mobility"]
        self.assertEqual(proposal["screen"], "proposals")
        self.assertEqual(proposal["world"], self.enabled["auto-design-proposal"]["world"])
        self.assertEqual(proposal["locations"], self.enabled["auto-design-proposal"]["locations"])
        self.assertTrue(self.elements("acknowledge-mobility")["proposal-no"]["selected"])
        self.assertTrue(self.elements("focus-show-proposals")["proposal-yes"]["selected"])
        self.assertTrue(self.elements("focus-decline-proposals")["proposal-no"]["selected"])
        for name in ("post-mobility-goals", "mobility-workshop", "mobility-production"):
            self.assertEqual(self.disabled[name]["locations"], self.enabled[name]["locations"])
        current = self.disabled["mobility-production"]
        picker = current["picker"]
        self.assertEqual(picker, self.enabled["mobility-production"]["picker"])
        self.assertEqual([option["native_id"] for option in picker["options"]], [64, 65, 2, 0, 1, 27, 69, 72])
        self.assertEqual([row["details"][0] for row in picker["options"][:2]], ["2 turns", "2 turns"])
        self.assertEqual(picker["options"][picker["selected_index"]]["label"], "Formers")
        self.assertEqual(current["queue"], {"current": 1, "waiting": []})
        self.assertEqual(self.disabled["finish"]["queue"], current["queue"])
        self.assertEqual([u["prototype_id"] for u in current["world"]["units"] if u["owner"] == 1], [2])

    def test_location_projection_is_valid(self):
        for name, point in self.disabled.items():
            with self.subTest(checkpoint=name):
                location = point["locations"]
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                elements = self.elements(name)
                self.assertEqual(len(elements), len(location["elements"]))
                for row in elements.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"]:
                        self.assertIn(row["parent"], elements)


if __name__ == "__main__":
    unittest.main()
