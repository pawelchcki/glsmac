"""Check the same original Special Ability 1 row on Infantry and Needlejet."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-police-chassis-eligibility"
POLICE_FLAG = 4194304
POLICE = "NON-LETHAL METHODS: X2 POLICE POWERS"
AIR_CHOICES = (
    "NO SPECIAL ABILITY", "AIR SUPERIORITY: ATTACKS AIR UNITS", "HIGH MORALE: GAINS MORALE UPGRADE",
)


class WorkshopPoliceChassisEligibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases" / f"{PACK}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{PACK}.json")
        cls.case, = suite["cases"]
        cls.output, = validate_observations(cls.record, suite).values()
        cls.trace = {row["action"]: row for row in cls.output["trace"]}

    def elements(self, name):
        return {row["id"]: row for row in self.trace[name]["locations"]["elements"]}

    def options(self, name):
        return [row for row in self.elements(name).values() if row["role"] == "option"]

    def test_repeats_and_independent_two_tech_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        source = read_json(UI / "observations/smacx-gog-2.0-design-workshop-needlejet.json")
        for key in ("executable_sha256", "assets_sha256", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], source["reference"][key])
        self.assertEqual([row["id"] for row in self.output["world"]["players"]], list(range(1, 8)))
        human, = [row for row in self.output["world"]["players"] if row["is_human"]]
        self.assertEqual((self.output["world"]["turn"], human["owned_tech_ids"]), (1, [6, 37, 39]))
        prior, = source["observations"]
        self.assertEqual(self.output["world"], prior["output"]["world"])
        self.assertEqual(self.output["initial_prototypes"], prior["output"]["initial_prototypes"])
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])

    def test_aircraft_menu_clamps_at_last_row_and_escape_keeps_the_draft(self):
        for name, selected in (
            ("aircraft-abilities", 0), ("aircraft-focus-air-superiority", 1),
            ("aircraft-focus-high-morale", 2), ("aircraft-attempt-next-row", 2),
            ("cleared-aircraft-abilities", 0),
        ):
            with self.subTest(name=name):
                entries = self.options(name)
                self.assertEqual(tuple(row["label"] for row in entries), AIR_CHOICES)
                self.assertEqual([row["row"] for row in entries if row["selected"]], [selected])
                self.assertEqual(self.elements(name)["dialog"]["bounds"], [199, 315, 825, 454])
        self.assertEqual(self.trace["aircraft-attempt-next-row"]["control"], "Down")
        self.assertEqual(self.trace["cancel-aircraft-abilities"]["draft"], self.trace["open-aircraft"]["draft"])

    def test_infantry_adds_an_eligible_fourth_row_with_a_measured_cost(self):
        initial = self.trace["open-aircraft"]["draft"]
        infantry = self.trace["choose-infantry"]["draft"]
        self.assertEqual(infantry, dict(initial, chassis_id=0))
        rows = self.options("infantry-abilities")
        self.assertEqual(tuple(row["label"] for row in rows), AIR_CHOICES + (POLICE,))
        self.assertEqual(self.elements("infantry-abilities")["dialog"]["bounds"], [199, 306, 825, 464])
        row = rows[-1]
        self.assertEqual(row["bounds"], [211, 403, 811, 419])
        field = self.elements("infantry-abilities")["option-3-cost"]
        self.assertEqual((field["label"], field["bounds"]), ("COST: 1", [760, 405, 805, 417]))
        self.assertTrue(self.options("focus-nonlethal-methods")[-1]["selected"])
        applied_to_draft = self.trace["choose-nonlethal-methods"]
        self.assertEqual(applied_to_draft["draft"], dict(infantry, ability_flags=POLICE_FLAG))
        self.assertEqual(self.elements(applied_to_draft["action"])["ability-1-name"]["label"], "NON-LETHAL METHODS:")
        self.assertIsNone(applied_to_draft["committed_design"])

    def test_hover_glyph_state_is_distinct_from_selection_and_does_not_show_a_tip(self):
        for name, hovered in (("hover-aircraft-last", 2), ("hover-nonlethal-methods", 3)):
            with self.subTest(name=name):
                row = self.trace[name]
                options = self.options(name)
                self.assertEqual([x["row"] for x in options if x["selected"]], [0])
                self.assertEqual([x["row"] for x in options if x["hovered"]], [hovered])
                self.assertEqual(row["sampled_frames"], self.case["input"]["hover_sampling"]["count"])
                self.assertIsNone(row["tooltip"])
                left, top, right, bottom = options[hovered]["bounds"]
                x, y = row["pointer"]
                self.assertTrue(left <= x < right and top <= y < bottom)

    def test_switching_to_aircraft_clears_only_incompatible_draft_ability(self):
        police = self.trace["choose-nonlethal-methods"]["draft"]
        jet = self.trace["choose-needlejet-with-police"]
        self.assertEqual(jet["draft"], dict(police, chassis_id=5, ability_flags=0))
        self.assertEqual(jet["screen"], "workshop")
        self.assertEqual(self.elements(jet["action"])["ability-1-name"]["label"], "NONE")
        self.assertEqual(self.elements(jet["action"])["chassis-name"]["label"], "NEEDLEJET")
        self.assertEqual(self.trace["return-to-infantry"]["draft"], dict(police, ability_flags=0))
        self.assertEqual(self.elements("return-to-infantry")["ability-1-name"]["label"], "NONE")
        self.assertEqual(tuple(row["label"] for row in self.options("return-to-infantry-abilities")),
                         AIR_CHOICES + (POLICE,))

    def test_real_apply_commits_only_on_the_eligible_infantry_draft(self):
        records = [point["committed_design"] for point in self.trace.values()]
        first = list(self.trace).index("apply-police-infantry")
        self.assertEqual(records[:first], [None] * first)
        design = records[first]
        self.assertEqual(design, {
            "slot": 65, "name": "Police Infantry", "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
            "reactor_id": 1, "ability_flags": POLICE_FLAG, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        })
        self.assertEqual(records[first:], [design] * (len(records) - first))
        opened = self.trace["inspect-committed-infantry"]
        self.assertEqual(opened["draft"], self.trace["apply-police-infantry"]["draft"])
        self.assertEqual(opened["render"]["status"], "EXAMINING PREVIOUS DESIGN")
        self.assertEqual(opened["render"]["preview_name"], "POLICE INFANTRY")
        self.assertEqual(opened["render"]["cost_minerals"], 8)

    def test_viewport_bounds_match_actual_pointer_targets(self):
        for name, point in self.trace.items():
            with self.subTest(name=name):
                location = point["locations"]
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                items = self.elements(name)
                self.assertEqual(len(items), len(location["elements"]))
                for row in items.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"] is not None:
                        self.assertIn(row["parent"], items)
        for previous, action, target in (
            ("hover-nonlethal-methods", "focus-nonlethal-methods", "option-3"),
            ("infantry-police-chassis", "choose-needlejet-with-police", "cell-1-0"),
            ("reselect-nonlethal-methods", "apply-police-infantry", "apply"),
        ):
            left, top, right, bottom = self.elements(previous)[target]["bounds"]
            x, y = self.trace[action]["control"]
            self.assertTrue(left <= x < right and top <= y < bottom)


if __name__ == "__main__":
    unittest.main()
