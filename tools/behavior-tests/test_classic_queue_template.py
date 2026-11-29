"""Check the repeated original Classic two-city production template trace."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
SOURCE_QUEUE = ["SCOUT PATROL", "COLONY POD"]


class ClassicQueueTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-queue-template.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-queue-template.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_two_fresh_originals_and_the_frozen_founding(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 43)
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-governor-base-scope.json"),
                                        read_json(UI / "cases/classic-governor-base-scope.json"))
        prefix = earlier[self.case["input"]["founding_prefix"]]
        self.assertEqual(self.output["prefix"], prefix["prefix"])
        self.assertEqual(self.trace[:12], prefix["trace"][:12])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[12:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["preserved"], {"treasury": True})

    def test_actual_queue_rows_picker_focus_and_governor(self):
        for identity, waiting, focus in (
            ("source-empty", [], None), ("source-queue-open", [], 1),
            ("source-scout-inserted", ["SCOUT PATROL"], 2),
            ("source-two-orders", SOURCE_QUEUE, 3), ("source-queue-accepted", SOURCE_QUEUE, None),
            ("recipient-empty", [], 1), ("recipient-formers-inserted", ["FORMERS"], 2),
            ("recipient-sentinel", ["FORMERS"], None),
        ):
            with self.subTest(identity=identity):
                queue = self.points[identity]["queue"]
                self.assertEqual(queue["button"]["bounds"], [143, 574, 238, 594])
                self.assertEqual(queue["waiting"], waiting)
                self.assertEqual(queue["focused_slot"], focus)
                self.assertEqual([row["slot"] for row in queue["rows"]], list(range(1, 9)))
                self.assertEqual([row["item"] for row in queue["rows"]], waiting + [None] * (8 - len(waiting)))
                if focus:
                    top = 598 + 14 * (focus - 1)
                    self.assertEqual(queue["rows"][focus - 1]["focus_bounds"], [148, top, 233, top + 14])
        for identity in ("source-empty", "recipient-empty"):
            self.assertTrue(self.points[identity]["governor"]["governor"]["enabled"])
        for identity in ("source-queue-accepted", "recipient-sentinel"):
            self.assertFalse(self.points[identity]["governor"]["governor"]["enabled"])
        for identity, expected in (("source-scout-focus", 0), ("source-pod-focus", 1), ("recipient-formers-focus", 2)):
            picker = self.points[identity]["picker"]
            self.assertEqual(picker["focus"], expected)
            self.assertEqual(len(picker["cards"]), 20)
            buttons = sorted(picker["buttons"], key=lambda role: picker["buttons"][role]["bounds"][0])
            self.assertEqual(buttons, ["help", "ok", "replace", "insert", "delete", "cancel"])
            self.assertEqual(picker["buttons"]["insert"]["bounds"], [512, 505, 612, 525])
        recipient_cards = self.points["recipient-formers-focus"]["picker"]["cards"]
        self.assertEqual(recipient_cards[3]["option"]["label"], "(RELOCATE) HEADQUARTERS")
        self.assertEqual(recipient_cards[5]["option"]["label"], "THE WEATHER PARADIGM")
        self.inside("source-scout-inserted", self.points["source-scout-focus"]["picker"]["buttons"]["insert"]["bounds"])

    def test_original_template_save_slots_name_and_confirmation(self):
        empty = self.points["empty-queue-menu"]["menu"]["rows"]
        occupied = self.points["source-occupied-menu"]["menu"]["rows"]
        empty_labels = ["SELECT", "DELETE ALL ITEMS", "SAVE CURRENT LIST TO TEMPLATE.", "LOAD TEMPLATE INTO LIST."]
        self.assertEqual([row["label"]["label"] for row in empty], empty_labels)
        self.assertEqual([row["label"]["label"] for row in occupied], [empty_labels[0], "DELETE", *empty_labels[1:]])
        self.inside("source-save-slots", occupied[3]["bounds"])
        slots = self.points["source-save-slots"]["menu"]["rows"]
        self.assertEqual([row["label"]["label"] for row in slots], [f"TEMPLATE {i}" for i in range(1, 9)])
        self.inside("source-template-name", slots[0]["bounds"])
        initial = self.points["source-template-name"]["name_dialog"]
        draft = self.points["source-template-draft"]["name_dialog"]
        self.assertEqual(initial["title"]["label"], "NAME THIS TEMPLATE")
        self.assertEqual(initial["name"]["label"], "TEMPLATE 1")
        self.assertEqual(initial["selection_bounds"], [300, 371, 375, 390])
        self.assertEqual(draft["name"], {"label": "TWIN QUEUE", "bounds": [300, 375, 379, 386]})
        self.assertEqual(draft["buttons"]["cancel"]["bounds"], [514, 410, 841, 430])
        self.inside("source-overwrite-default", draft["buttons"]["ok"]["bounds"])
        default = self.points["source-overwrite-default"]["overwrite"]
        affirmative = self.points["source-overwrite-yes"]["overwrite"]
        self.assertEqual(default["prompt"]["label"], 'OVERWRITE "TWIN QUEUE" TEMPLATE?')
        self.assertEqual([row["selected"] for row in default["rows"]], [True, False])
        self.assertEqual([row["selected"] for row in affirmative["rows"]], [False, True])
        self.inside("source-overwrite-yes", default["rows"][1]["bounds"])
        self.inside("source-template-saved", affirmative["ok"]["bounds"])
        self.assertEqual(self.points["source-template-saved"]["queue"]["waiting"], SOURCE_QUEUE)

    def test_load_replaces_waiting_list_and_changes_current_project_before_city_refresh(self):
        load = self.points["recipient-load-menu"]["menu"]["rows"][-1]
        self.assertEqual(load["label"]["label"], "LOAD TEMPLATE INTO LIST.")
        self.inside("recipient-load-slots", load["bounds"])
        slots = self.points["recipient-load-slots"]["menu"]["rows"]
        self.assertEqual([row["label"]["label"] for row in slots], ["TWIN QUEUE", *(f"TEMPLATE {i}" for i in range(2, 9))])
        self.assertEqual(self.steps["recipient-load-dismissed"]["actions"], ["Escape"])
        self.assertEqual(self.points["recipient-load-dismissed"]["queue"]["waiting"], ["FORMERS"])
        self.inside("recipient-template-applied", slots[0]["bounds"])
        immediate = self.points["recipient-template-applied"]
        self.assertEqual(immediate["queue"]["waiting"], SOURCE_QUEUE)
        self.assertEqual(immediate["project"]["label"], "SCOUT PATROL")
        report = self.points["report-after-load"]
        self.assertEqual(report["campaign_footer"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual([(row["city"]["label"], row["project"]["label"], row["project_cost"])
                          for row in report["rows"]], [("GAIA'S LANDING", "FORMERS", 20), ("TEST GROVE", "FORMERS", 20)])
        self.assertEqual([row["governor_active"] for row in report["rows"]], [False, False])
        reopened = self.points["recipient-reopened"]
        self.assertEqual(reopened["project"]["label"], "FORMERS")
        self.assertEqual(reopened["queue"]["waiting"], SOURCE_QUEUE)

    def test_deleting_copied_item_preserves_source_and_recipient_reopen(self):
        remove = self.points["recipient-delete-menu"]["menu"]["rows"][1]
        self.assertEqual(remove["label"]["label"], "DELETE")
        self.inside("recipient-first-removed", remove["bounds"])
        target = self.points["recipient-first-removed"]
        source = self.points["source-unchanged"]
        returned = self.points["recipient-edit-persisted"]
        self.assertEqual(target, returned)
        self.assertEqual(target["queue"]["waiting"], ["COLONY POD"])
        self.assertEqual(target["queue"]["rows"][0]["item"], "COLONY POD")
        self.assertEqual(source["queue"]["waiting"], SOURCE_QUEUE)
        self.assertEqual([point["base"]["label"] for point in (target, source, returned)],
                         ["TEST GROVE", "GAIA'S LANDING", "TEST GROVE"])
        self.assertEqual([point["year"]["label"] for point in (target, source, returned)], ["M.Y. 2101"] * 3)
        self.inside("source-unchanged", target["city_arrows"]["previous"])
        self.inside("recipient-edit-persisted", source["city_arrows"]["next"])


if __name__ == "__main__":
    unittest.main()
