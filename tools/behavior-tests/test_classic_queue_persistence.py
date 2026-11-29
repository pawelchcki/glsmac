"""Verify the original save-scoped Classic queue template and restart controls."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
ORDERS = ["SCOUT PATROL", "COLONY POD"]
BEFORE, AFTER = "TRCQT.SAV", "TRCQZ.SAV"
STOCK_SLOTS = [f"TEMPLATE {i}" for i in range(1, 9)]


class ClassicQueuePersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-queue-persistence.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-queue-persistence.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def slots(self, identity):
        return [row["label"]["label"] for row in self.points[identity]["menu"]["rows"]]

    def selected_file(self, identity, filename):
        paint = self.points[identity]
        row, = (entry for entry in paint["entries"] if entry["selected"])
        self.assertEqual(row["label"]["label"], filename)
        self.assertEqual(paint["filename"]["glyph"]["label"], filename)
        self.assertTrue(paint["filename"]["selected"])
        return row["bounds"]

    def test_original_repeat_and_frozen_stock_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 45)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-advanced-governor.json"),
                                        read_json(UI / "cases/classic-advanced-governor.json"))
        prior = earlier[self.case["input"]["opening_prefix"]]
        self.assertEqual(self.output["prefix"], prior["prefix"])
        self.assertEqual(self.trace[:3], prior["trace"][:3])

    def test_original_saves_are_written_on_both_sides_of_template_creation(self):
        self.assertEqual(self.case["input"]["save_names"], [BEFORE, AFTER])
        self.assertEqual(self.steps["pre-save-created"]["creates"], BEFORE)
        self.assertEqual(self.steps["post-save-created"]["creates"], AFTER)
        self.assertEqual(self.points["pre-save-picker"]["filename"]["frame_bounds"], [362, 476, 662, 496])
        for stem, name in (("pre", BEFORE), ("post", AFTER)):
            draft = self.points[f"{stem}-save-draft"]
            self.assertEqual(draft["filename"]["glyph"]["label"], name)
            self.assertFalse(draft["filename"]["selected"])
            self.inside(f"{stem}-save-created", draft["buttons"]["ok"]["bounds"])
        order = list(self.points)
        sequence = ("pre-save-created", "source-template-saved", "source-cleared", "post-save-created")
        self.assertEqual([identity for identity in order if identity in sequence], list(sequence))
        self.assertEqual(self.output["persistence"]["native_template_name_present_only_in"], AFTER)
        self.assertTrue(self.output["persistence"]["native_saves_unchanged"])

    def test_clear_queue_changes_waiting_rows_before_later_snapshot(self):
        saved = self.points["source-template-saved"]
        self.assertEqual(saved["queue"]["waiting"], ORDERS)
        self.assertEqual(saved["project"]["label"], "FORMERS")
        choices = ["clear-default", "clear-yes"]
        for index, identity in enumerate(choices):
            point = self.points[identity]
            self.assertEqual(point["queue"]["waiting"], ORDERS)
            panel = point["clear_queue"]
            self.assertEqual(panel["prompt"]["label"], "DELETE ALL ITEMS IN QUEUE?")
            self.assertEqual([row["selected"] for row in panel["choices"]], [index == 0, index == 1])
        self.inside("clear-yes", self.points["clear-default"]["clear_queue"]["choices"][1]["bounds"])
        self.inside("source-cleared", self.points["clear-yes"]["clear_queue"]["ok"]["bounds"])
        after_clear = self.points["source-cleared"]
        self.assertEqual(after_clear["queue"]["waiting"], [])
        self.assertFalse(after_clear["governor"]["governor"]["enabled"])

    def test_same_process_older_save_restores_stock_template(self):
        self.selected_file("same-process-load-picker", AFTER)
        self.inside("pre-save-selected", self.selected_file("pre-save-selected", BEFORE))
        self.inside("pre-save-summary", self.points["pre-save-selected"]["buttons"]["ok"]["bounds"])
        summary = self.points["pre-save-summary"]
        self.assertEqual(summary["year"]["label"], "MISSION YEAR 2101")
        self.inside("pre-save-loaded", summary["buttons"]["ok"]["bounds"])
        earlier = self.points["pre-save-city"]
        self.assertEqual(earlier["queue"]["waiting"], [])
        self.assertTrue(earlier["governor"]["governor"]["enabled"])
        self.assertEqual(self.slots("pre-save-template-slots"), STOCK_SLOTS)
        self.assertEqual(self.points["pre-save-template-slots"]["menu"]["bounds"], [183, 606, 280, 766])

    def test_normal_quit_and_restart_load_template_from_later_file(self):
        self.assertEqual(self.output["persistence"], {
            "native_saves_unchanged": True, "normal_quit": True, "fresh_original_process": True,
            "same_private_profile": True, "selected_tile_restored": True, "treasury_preserved": True,
            "native_template_name_present_only_in": AFTER,
        })
        initial = self.points["quit-default"]["quit"]
        confirmed = self.points["quit-yes"]["quit"]
        self.assertEqual([row["selected"] for row in initial["choices"]], [True, False])
        self.assertEqual([row["selected"] for row in confirmed["choices"]], [False, True])
        self.inside("quit-yes", initial["choices"][1]["bounds"])
        self.inside("fresh-original-main", confirmed["ok"]["bounds"])
        main = self.points["fresh-original-main"]
        load, = (button for button in main["buttons"] if button["label"] == "LOAD GAME")
        self.inside("fresh-original-load-picker", load["plate_bounds"])
        self.selected_file("fresh-original-load-picker", BEFORE)
        self.inside("post-save-selected", self.selected_file("post-save-selected", AFTER))
        self.inside("post-save-summary", self.points["post-save-selected"]["buttons"]["ok"]["bounds"])
        self.inside("post-save-loaded", self.points["post-save-summary"]["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["post-save-city"]["queue"]["waiting"], [])
        self.assertEqual(self.slots("post-save-template-slots"), ["TWIN QUEUE", *STOCK_SLOTS[1:]])
        menu = self.points["post-save-template-slots"]["menu"]
        self.assertEqual(menu["bounds"], [183, 606, 284, 766])
        named = menu["rows"][0]
        self.inside("post-save-template-applied", named["bounds"])
        result = self.points["post-save-template-applied"]
        self.assertEqual(result["queue"]["waiting"], ORDERS)
        self.assertEqual(result["project"]["label"], "FORMERS")
        self.assertEqual(result["year"]["label"], "M.Y. 2101")


if __name__ == "__main__":
    unittest.main()
