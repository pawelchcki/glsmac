"""Check original duplicate filtering, clearing and displayed slot order."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-second-ability-eligibility"
NONE = "NO SPECIAL ABILITY"
MORALE = "HIGH MORALE: GAINS MORALE UPGRADE"
POLICE = "NON-LETHAL METHODS: X2 POLICE POWERS"
MORALE_FLAG = 16384
POLICE_FLAG = 4194304
PAIR_MASK = MORALE_FLAG | POLICE_FLAG


class WorkshopSecondAbilityEligibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases" / f"{PACK}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{PACK}.json")
        cls.case, = cases["cases"]
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["action"]: row for row in cls.output["trace"]}

    def elements(self, name):
        return {row["id"]: row for row in self.points[name]["locations"]["elements"]}

    def options(self, name):
        return [row for row in self.elements(name).values() if row["role"] == "option"]

    def cards(self, name):
        return tuple(self.elements(name)[f"ability-{i}-name"]["label"].removesuffix(":") for i in (1, 2))

    def assert_picker(self, name, labels, selected):
        rows = self.options(name)
        self.assertEqual(tuple(row["label"] for row in rows), labels)
        self.assertEqual([row["row"] for row in rows if row["selected"]], [selected])
        elements = self.elements(name)
        for ordinal in range(1, len(rows)):
            self.assertEqual(elements[f"option-{ordinal}-cost"]["label"], "COST: 1")

    def test_repeat_and_proven_neural_source(self):
        self.assertEqual(self.record["repeat"], 2)
        earlier = read_json(UI / "observations/smacx-gog-2.0-design-workshop-neural-abilities.json")
        metadata = self.record["reference"]
        self.assertEqual(metadata["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        for key in ("executable_sha256", "assets_sha256", "map_sha256", "gaian_source"):
            self.assertEqual(metadata[key], earlier["reference"][key])
        older, = earlier["observations"]
        self.assertEqual(self.output["world"], older["output"]["world"])
        self.assertEqual(self.output["initial_prototypes"], older["output"]["initial_prototypes"])
        world = self.output["world"]
        self.assertEqual([row["id"] for row in world["players"]], list(range(1, 8)))
        owner, = [row for row in world["players"] if row["is_human"]]
        self.assertEqual((world["turn"], owner["owned_tech_ids"]), (1, [6, 37, 52]))

    def test_second_picker_excludes_the_first_ability_and_clamps_on_down(self):
        self.assert_picker("open-first-with-neither", (NONE, MORALE, POLICE), 0)
        self.assert_picker("open-second-with-first-morale", (NONE, POLICE), 0)
        self.assert_picker("focus-second-police", (NONE, POLICE), 1)
        self.assert_picker("attempt-next-second-row", (NONE, POLICE), 1)
        self.assertEqual(self.points["attempt-next-second-row"]["control"], "Down")
        self.assertEqual(self.elements("focus-second-police"), self.elements("attempt-next-second-row"))
        self.assertEqual(self.elements("open-second-with-first-morale")["dialog"]["bounds"], [199, 325, 825, 445])
        self.assertEqual(self.points["cancel-second-at-boundary"]["draft"], self.points["choose-first-morale"]["draft"])
        self.assertEqual(self.cards("cancel-second-at-boundary"), ("HIGH MORALE", "NONE"))

    def test_first_picker_reciprocates_and_clearing_keeps_police_in_slot_two(self):
        self.assertEqual(self.cards("choose-second-police"), ("HIGH MORALE", "NON-LETHAL METHODS"))
        self.assert_picker("open-first-with-second-police", (NONE, MORALE), 0)
        self.assert_picker("focus-only-first-morale", (NONE, MORALE), 1)
        self.assert_picker("attempt-next-first-row", (NONE, MORALE), 1)
        self.assertEqual(self.points["attempt-next-first-row"]["control"], "Down")
        self.assertEqual(self.elements("focus-only-first-morale"), self.elements("attempt-next-first-row"))
        self.assert_picker("focus-clear-first", (NONE, MORALE), 0)
        first = self.points["choose-second-police"]["draft"]
        self.assertEqual(self.points["clear-first"]["draft"], dict(first, ability_flags=POLICE_FLAG))
        self.assertEqual(self.cards("clear-first"), ("NONE", "NON-LETHAL METHODS"))
        self.assertEqual(self.points["clear-first"]["render"]["cost_minerals"], 8)

    def test_own_second_row_is_eligible_and_replacement_changes_which_first_row_is_hidden(self):
        self.assert_picker("open-second-after-clear", (NONE, MORALE, POLICE), 0)
        self.assertEqual(self.elements("open-second-after-clear")["dialog"]["bounds"], [199, 315, 825, 454])
        self.assert_picker("focus-replacement-second-morale", (NONE, MORALE, POLICE), 1)
        self.assertEqual(self.points["replace-second-with-morale"]["draft"]["ability_flags"], MORALE_FLAG)
        self.assertEqual(self.cards("replace-second-with-morale"), ("NONE", "HIGH MORALE"))
        self.assert_picker("open-first-with-second-morale", (NONE, POLICE), 0)
        self.assert_picker("focus-first-police", (NONE, POLICE), 1)

    def test_apply_reloads_the_same_mask_into_the_observed_committed_card_order(self):
        first = self.points["choose-second-police"]
        reversed_pair = self.points["choose-first-police"]
        self.assertEqual(first["draft"], reversed_pair["draft"])
        self.assertEqual(reversed_pair["draft"]["ability_flags"], PAIR_MASK)
        self.assertEqual(self.cards("choose-first-police"), ("NON-LETHAL METHODS", "HIGH MORALE"))
        self.assertEqual(reversed_pair["render"]["cost_minerals"], 16)
        self.assertIsNone(reversed_pair["committed_design"])
        applied = self.points["apply-pair"]
        self.assertEqual(applied["draft"], reversed_pair["draft"])
        self.assertEqual(self.cards("apply-pair"), ("HIGH MORALE", "NON-LETHAL METHODS"))
        self.assertEqual(applied["committed_design"], {
            "slot": 64, "name": "Trained Infantry", "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
            "reactor_id": 1, "ability_flags": PAIR_MASK, "stored_cost": 2,
            "obsolete_for_player": False, "prototyped": True,
        })
        self.assertEqual(self.points["reopen-workshop"]["draft"]["slot"], 65)
        self.assertEqual(self.points["select-committed-pair"]["draft"], applied["draft"])
        self.assertEqual(self.cards("select-committed-pair"), self.cards("apply-pair"))
        self.assertEqual(self.points["select-committed-pair"]["render"], applied["render"])
        self.assertEqual(self.points["finish"]["committed_design"], applied["committed_design"])

    def test_locations_are_bounded_and_the_controls_are_actually_hit(self):
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])
        for name, point in self.points.items():
            with self.subTest(checkpoint=name):
                location = point["locations"]
                self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
                items = self.elements(name)
                self.assertEqual(len(items), len(location["elements"]))
                for row in items.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"] is not None:
                        self.assertIn(row["parent"], items)
        for before, after, identity in (
            ("choose-first-morale", "open-second-with-first-morale", "ability-2"),
            ("attempt-next-second-row", "cancel-second-at-boundary", "cancel"),
            ("choose-second-police", "open-first-with-second-police", "ability-1"),
            ("choose-first-police", "apply-pair", "apply"),
        ):
            left, top, right, bottom = self.elements(before)[identity]["bounds"]
            x, y = self.points[after]["control"]
            self.assertTrue(left <= x < right and top <= y < bottom)


if __name__ == "__main__":
    unittest.main()
