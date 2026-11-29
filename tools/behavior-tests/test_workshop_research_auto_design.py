"""Assert the observed original Alien Crossfire technology and design lifecycle."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.former_work_sources import arid_map


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-research-auto-design.json"
AUTO_DESIGN = "DESIGN UNITS AUTOMATICALLY."
AUTO_PRUNE = "AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED)."
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"


class WorkshopResearchAutoDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.output, = validate_observations(cls.record, suite).values()
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, checkpoint):
        return {row["id"]: row for row in self.points[checkpoint]["locations"]["elements"]}

    def roster(self, checkpoint):
        return {row["slot"]: row for row in self.points[checkpoint]["prototypes"]}

    def human(self, checkpoint):
        rows = self.points[checkpoint]["world"]["players"]
        human, = [row for row in rows if row["is_human"]]
        self.assertEqual(human["id"], 1)
        return human

    def test_repeat_original_and_private_research_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        evidence = self.record["reference"]
        self.assertEqual(evidence["kind"], "original-executable")
        self.assertEqual(evidence["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(evidence["map_sha256"], sha256(arid_map()).hexdigest())
        self.assertNotEqual(evidence["gaian_source"]["controlled_sha256"],
                            evidence["gaian_source"]["original_sha256"])

    def test_stock_settings_and_uncommitted_disable(self):
        for name, expected in (("stock-auto-settings", True), ("draft-auto-off", False),
                               ("restored-auto-settings", True), ("final-auto-settings", True)):
            with self.subTest(name=name):
                boxes = {row["label"]: row for row in self.elements(name).values()
                         if row["role"] == "checkbox"}
                self.assertIs(boxes[AUTO_DESIGN]["selected"], expected)
                self.assertTrue(boxes[AUTO_PRUNE]["selected"])
                self.assertEqual([len(boxes), len([row for row in self.elements(name).values()
                                                   if row["role"] == "button"])], [8, 10])

    def test_real_end_turn_unlocks_laser_without_creating_an_infantry_design(self):
        self.assertEqual(self.human("choose-physics")["owned_tech_ids"], [6])
        self.assertEqual(self.human("choose-physics")["research_target"], 3)
        year = self.points["physics-breakthrough"]["world"]["turn"]
        self.assertEqual(year, 5)
        self.assertEqual(self.human("physics-breakthrough")["owned_tech_ids"], [3, 6])
        self.assertEqual(self.elements("physics-breakthrough")["unit-advance"]["label"], "LASER (2)")
        self.assertEqual(self.elements("physics-breakthrough")["breakthrough-ok"]["bounds"], [252, 649, 772, 669])
        self.assertEqual(self.elements("choose-mobility")["monument-control"]["label"], "BACK")
        self.assertEqual(self.elements("monument-gallery")["monument-control"]["label"], "CLOSE")
        self.assertEqual(self.human("close-monuments")["research_target"], 5)
        self.assertEqual(self.roster("stock-workshop"), self.roster("physics-workshop"))
        draft_before = self.points["stock-workshop"]
        draft_after = self.points["physics-workshop"]
        self.assertEqual(draft_before["draft"]["weapon_id"], 0)
        self.assertEqual(draft_after["draft"], dict(draft_before["draft"], weapon_id=1))
        self.assertEqual(draft_after["workshop_quote"], {
            "status": "DESIGNING NEW UNIT (SLOT #1)", "preview_name": "LASER SQUAD", "cost_minerals": 16,
        })
        laser_before = self.elements("stock-weapon")["weapon-0-1"]
        laser_after = self.elements("physics-weapon")["weapon-0-1"]
        self.assertFalse(laser_before["enabled"])
        self.assertTrue(laser_after["enabled"])
        self.assertEqual((laser_after["label"], laser_after["bounds"]), ("LASER", laser_before["bounds"]))
        self.assertEqual(self.elements("physics-weapon")["weapon-0-1-value"]["label"], "2")
        before, after = [self.points[f"{phase}-production"]["picker"]["options"] for phase in ("stock", "physics")]
        self.assertEqual([row["native_id"] for row in before], [row["native_id"] for row in after])

    def test_next_real_discovery_adds_two_designs_and_marks_existing_obsolete(self):
        self.assertEqual(self.points["mobility-breakthrough"]["world"]["turn"], 6)
        self.assertEqual(self.human("mobility-breakthrough")["owned_tech_ids"], [3, 5, 6])
        self.assertEqual(self.elements("mobility-breakthrough")["unit-advance"]["label"], "SPEEDER (2)")
        previous, found = map(self.roster, ("physics-workshop", "mobility-breakthrough"))
        self.assertEqual(found.keys() - previous.keys(), {64, 65})
        self.assertEqual(previous.keys() - found.keys(), set())
        self.assertEqual([slot for slot in previous if previous[slot] != found[slot]], [20])
        self.assertEqual(previous[20]["name"], "Unity Mining Laser")
        self.assertFalse(previous[20]["obsolete_for_player"])
        self.assertTrue(found[20]["obsolete_for_player"])
        for checkpoint, slot, name, weapon in (("select-recon-rover", 64, "Recon Rover", 1),
                                               ("select-scout-rover", 65, "Scout Rover", 0)):
            row = found[slot]
            self.assertEqual(row, {
                "slot": slot, "name": name, "chassis_id": 1, "weapon_id": weapon, "armor_id": 0,
                "reactor_id": 1, "ability_flags": 0, "stored_cost": 2,
                "obsolete_for_player": False, "prototyped": True,
            })
            self.assertEqual(self.points[checkpoint]["draft"]["slot"], slot)
            self.assertEqual(self.points[checkpoint]["workshop_quote"]["preview_name"], name.upper())
            self.assertEqual(self.points[checkpoint]["workshop_quote"]["cost_minerals"], 16)
            self.assertEqual(self.roster(checkpoint), found)

    def test_proposal_focus_and_decline_leave_both_native_designs_intact(self):
        for checkpoint, chosen in (("auto-design-proposal", "no"), ("focus-show-proposals", "yes"),
                                   ("focus-decline-proposals", "no")):
            with self.subTest(checkpoint=checkpoint):
                rendered = self.elements(checkpoint)
                self.assertEqual(rendered["proposal-title"]["label"], "OPERATIONS DIRECTOR")
                self.assertEqual(rendered["proposal-message-2"]["label"], "THE NEW UNITS OUR ENGINEERS ARE PROPOSING?")
                self.assertEqual(rendered["proposal-no"]["bounds"], [182, 340, 839, 360])
                self.assertEqual(rendered["proposal-yes"]["bounds"], [182, 362, 839, 382])
                self.assertEqual([name for name in ("no", "yes") if rendered[f"proposal-{name}"]["selected"]],
                                 [chosen])
                self.assertEqual(self.roster(checkpoint), self.roster("mobility-breakthrough"))
        self.assertEqual(self.roster("post-mobility-goals"), self.roster("mobility-breakthrough"))
        self.assertEqual(self.points["auto-design-proposal"]["world"], self.points["focus-decline-proposals"]["world"])

    def test_new_designs_are_painted_production_offers_without_a_queue_change(self):
        point = self.points["mobility-production"]
        options = point["picker"]["options"]
        self.assertEqual([(row["native_id"], row["label"]) for row in options[:2]],
                         [(64, "Recon Rover"), (65, "Scout Rover")])
        elements = self.elements("mobility-production")
        for index, expected in enumerate(("RECON ROVER", "SCOUT ROVER")):
            card = elements[f"option-{index}"]
            self.assertEqual(card["label"], expected)
            self.assertEqual(elements[f"option-{index}-detail-0"]["label"].upper(), "2 TURNS")
            self.assertFalse(card["selected"])
        self.assertEqual(options[point["picker"]["selected_index"]]["label"], "Formers")
        self.assertEqual([item["native_id"] for item in options], [64, 65, 2, 0, 1, 27, 69, 72])
        self.assertEqual(elements["option-5"]["label"], "COMMAND CENTER")
        self.assertEqual(point["queue"], {"current": 1, "waiting": []})
        self.assertEqual(self.points["finish"]["queue"], point["queue"])
        self.assertEqual(self.roster("finish"), self.roster("mobility-breakthrough"))
        gaian_units = [row for row in point["world"]["units"] if row["owner"] == 1]
        self.assertEqual([row["prototype_id"] for row in gaian_units], [2])

    def test_all_players_and_viewport_locations(self):
        for name, point in self.points.items():
            with self.subTest(name=name):
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                location = point["locations"]
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                elements = self.elements(name)
                self.assertEqual(len(elements), len(location["elements"]))
                for row in elements.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, (name, row))
                    if row["parent"]:
                        self.assertIn(row["parent"], elements)
        controls = {
            "physics-breakthrough": ("next-goals", "breakthrough-ok"),
            "next-goals": ("choose-mobility", "goal-0"),
            "auto-design-proposal": ("focus-show-proposals", "proposal-yes"),
            "focus-show-proposals": ("focus-decline-proposals", "proposal-no"),
            "focus-decline-proposals": ("post-mobility-goals", "proposal-ok"),
            "mobility-workshop": ("select-recon-rover", "roster-3"),
            "select-recon-rover": ("select-scout-rover", "roster-4"),
            "mobility-production": ("cancel-mobility-production", "cancel"),
        }
        for before, (after, identity) in controls.items():
            left, top, right, bottom = self.elements(before)[identity]["bounds"]
            x, y = self.points[after]["control"]
            self.assertTrue(left <= x < right and top <= y < bottom, (before, identity))
        for stage in ("stock", "physics", "mobility"):
            with self.subTest(stage=stage):
                before = self.points[f"{stage}-city"]["world"]
                after = self.points[f"cancel-{stage}-production"]["world"]
                self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
