"""Verify classic Hotseat protected save, load, and resumed visible state."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
DEIRDRE = "LADY DEIRDRE OF THE GAIANS"
YANG = "CHAIRMAN YANG OF THE HIVE"


class ClassicHotseatSaveResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-hotseat-save-resume.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-hotseat-save-resume.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["click"]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_exact_classic_executable_and_repeated_setup_prefix(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 27)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-hotseat-first-round.json"),
            read_json(UI / "cases/classic-hotseat-first-round.json"),
        )[self.case["input"]["prefix"]]["trace"]
        end = next(i for i, point in enumerate(prefix, 1) if point["id"] == self.case["input"]["prefix_end"])
        self.assertEqual(self.output["matched_prefix"], [point["id"] for point in prefix[:end]])
        self.assertEqual(len(self.output["matched_prefix"]), 19)
        self.assertEqual(self.points["restarted-main"], prefix[0]["paint"])

    def test_new_password_is_masked_through_original_verification(self):
        setup = self.points["setup-masked"]
        self.assertEqual(setup["leader"]["label"], DEIRDRE)
        self.assertEqual(setup["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(setup["password"]["masked_glyphs"], {"count": 8, "bounds": [405, 444, 452, 450]})
        self.inside_action("verify-password", setup["buttons"][1]["bounds"])
        verify = self.points["verify-password"]
        filled = self.points["verify-masked"]
        self.assertEqual(verify["heading"]["label"], "PLEASE VERIFY NEW PASSWORD")
        self.assertEqual(verify["password"]["entry_bounds"], [261, 321, 841, 340])
        self.assertFalse(verify["password"]["entered"])
        self.assertEqual(filled["password"]["masked_glyphs"], {"count": 8, "bounds": [261, 324, 308, 330]})
        for point in (setup, verify, filled):
            self.assertTrue(point["campaign_values_hidden"])
        self.inside_action("gaian-guide", filled["buttons"][0]["bounds"])

    def test_original_save_selector_cancel_filename_file_and_relaunch(self):
        handoff = self.points["protected-handoff"]
        self.inside_action("save-open", handoff["buttons"][0]["bounds"])
        box = self.points["save-open"]
        self.assertEqual(box["title"]["label"], "SAVE")
        self.assertEqual(box["frame"], [354, 154, 670, 546])
        self.assertEqual([row["label"] for row in box["entries"]], ["..", "AUTO"])
        self.assertTrue(box["entries"][0]["selected"])
        self.assertTrue(box["filename"]["selected"])
        self.assertEqual(box["filename"]["text"]["label"], "DEIRDRE OF THE GAIANS, 2102.SAV")
        self.assertTrue(box["campaign_values_hidden"])
        self.inside_action("save-canceled", box["buttons"][1]["bounds"])
        self.assertEqual(handoff, self.points["save-canceled"])
        self.assertEqual(box, self.points["save-reopened"])
        named = self.points["save-named"]
        self.assertEqual(named["filename"]["text"]["label"], "LOCAL.SAV")
        self.assertFalse(named["filename"]["selected"])
        self.inside_action("restarted-main", named["buttons"][0]["bounds"])
        self.assertTrue(self.steps["restarted-main"]["wait_for_exit_and_relaunch"])
        self.assertEqual(self.output["persistence"], {
            "save_name": "LOCAL.SAV", "canceled_did_not_create_save": True,
            "process_restarted": True, "saved_file_loaded": True, "both_seat_tile_labels_preserved": True,
        })

    def test_actual_hotseat_load_file_summary_and_recipient_handoff(self):
        menu = self.points["resume-hotseat-menu"]
        load_choice, = [item for item in menu["buttons"] if item["label"] == "LOAD MULTIPLAYER GAME"]
        self.inside_action("load-open", load_choice["plate_bounds"])
        load = self.points["load-open"]
        self.assertEqual(load["frame"], [361, 160, 681, 541])
        self.assertEqual(load["filename"]["frame"], [371, 485, 671, 505])
        self.assertEqual([row["label"] for row in load["entries"]], ["..", "AUTO", "LOCAL.SAV"])
        file, = [row for row in load["entries"] if row["selected"]]
        self.assertEqual(file["bounds"], [368, 239, 673, 255])
        self.assertEqual(file["label"], "LOCAL.SAV")
        self.inside_action("load-summary", load["buttons"][0]["bounds"])
        summary = self.points["load-summary"]
        self.assertEqual(summary["frame"], [195, 264, 828, 503])
        self.assertEqual(summary["title"]["label"], "DIFFICULTY LEVEL: CITIZEN")
        self.assertEqual(summary["leader"]["label"], DEIRDRE)
        self.assertEqual(summary["year"]["label"], "MISSION YEAR 2102")
        self.inside_action("resumed-protected-handoff", summary["buttons"][0]["bounds"])
        protected = deepcopy(self.points["protected-handoff"])
        self.assertEqual(protected["hud"]["panes"]["central"], [266, 581, 759, 679])
        protected["hud"]["panes"]["central"] = [269, 584, 724, 676]
        self.assertEqual(protected, self.points["resumed-protected-handoff"])

    def test_wrong_password_stays_covered_and_correct_password_reveals_gaia(self):
        base = self.points["resumed-protected-handoff"]
        wrong = self.points["wrong-password-masked"]
        rejected = self.points["wrong-password-reselected"]
        corrected = self.points["correct-password-masked"]
        for area in (base, wrong, rejected, corrected):
            self.assertTrue(area["campaign_values_hidden"])
            self.assertEqual(area["covered_regions"], base["covered_regions"])
            self.assertEqual(area["leader"]["label"], DEIRDRE)
            self.assertEqual(area["year"]["label"], "MISSION YEAR 2102")
            self.assertEqual(area["password"]["entry_bounds"], [302, 441, 841, 460])
            self.assertEqual(area["password"]["prompt"]["label"], "ENTER PASSWORD:")
        self.assertFalse(base["password"]["entered"])
        self.assertFalse(wrong["password"]["selected"])
        self.assertTrue(rejected["password"]["selected"])
        self.assertEqual(rejected["password"]["selection_bounds"], [302, 440, 349, 460])
        self.assertEqual(wrong["password"]["masked_glyphs"], {"count": 8, "bounds": [302, 444, 349, 450]})
        self.assertEqual(wrong, corrected)
        self.inside_action("wrong-password-reselected", wrong["buttons"][1]["bounds"])
        self.inside_action("gaian-resumed", corrected["buttons"][1]["bounds"])
        self.assertEqual(self.points["gaian-resumed"]["campaign"]["year"]["label"], "MISSION YEAR 2102")

    def test_both_scouts_keep_hold_through_the_loaded_round(self):
        for seat in ("gaian", "hive"):
            ready, held, resumed = (self.points[f"{seat}-{status}"] for status in ("active", "held", "resumed"))
            self.assertEqual(ready["scout"]["order"]["label"], "NO ORDERS")
            self.assertEqual(held["scout"]["order"], resumed["scout"]["order"])
            self.assertEqual(resumed["scout"]["order"]["label"], "HOLD")
            self.assertEqual(held["scout"]["faction_flag"], resumed["scout"]["faction_flag"])
            self.assertEqual(resumed["campaign"]["year"]["label"], "MISSION YEAR 2102")
            self.assertEqual(resumed["no_orders_banner"]["bounds"], [304, 528, 713, 537])
        hive = self.points["hive-resumed-handoff"]
        self.assertTrue(hive["campaign_values_hidden"])
        self.assertEqual(hive["leader"]["label"], YANG)
        self.assertEqual(hive["year"]["label"], "MISSION YEAR 2102")
        self.assertFalse(hive["password"]["entered"])
        self.inside_action("hive-resumed", hive["buttons"][1]["bounds"])


if __name__ == "__main__":
    unittest.main()
