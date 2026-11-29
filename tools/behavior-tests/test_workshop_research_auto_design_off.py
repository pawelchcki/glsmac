"""Check the paired original Auto Design on and off recordings without assets."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-research-auto-design"
DESIGN = "DESIGN UNITS AUTOMATICALLY."
PRUNE = "AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED)."


class WorkshopResearchAutoDesignOffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.on, cls.off = {}, {}
        for suffix, target in (("", cls.on), ("-off", cls.off)):
            record = UI / "observations" / f"smacx-gog-2.0-{PACK}{suffix}.json"
            cases = read_json(UI / "cases" / f"{PACK}{suffix}.json")
            target["record"] = read_json(record)
            target["sha256"] = sha256(record.read_bytes()).hexdigest()
            target["case"], = cases["cases"]
            target["output"], = validate_observations(target["record"], cases).values()
            target["points"] = {row["action"]: row for row in target["output"]["trace"]}

    def locations(self, case, checkpoint):
        return {row["id"]: row for row in case["points"][checkpoint]["locations"]["elements"]}

    def settings(self, checkpoint):
        return {row["label"]: row for row in self.locations(self.off, checkpoint).values()
                if row["role"] == "checkbox"}

    def designs(self, case, checkpoint):
        return {row["slot"]: row for row in case["points"][checkpoint]["prototypes"]}

    def options(self, case, checkpoint):
        return case["points"][checkpoint]["picker"]["options"]

    def test_repeat_and_frozen_enabled_reference(self):
        self.assertEqual(self.off["record"]["repeat"], 2)
        self.assertEqual(self.on["record"]["repeat"], 2)
        self.assertEqual(self.off["output"]["pair_sha256"], self.on["sha256"])
        self.assertEqual(self.on["sha256"], "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4")
        enabled, disabled = (case["record"]["reference"] for case in (self.on, self.off))
        for source in ("executable_sha256", "assets_sha256", "map_sha256", "gaian_source",
                       "engine_version", "ocr_model_sha256"):
            self.assertEqual(enabled[source], disabled[source])
        self.assertEqual(disabled["pair_adapter_sha256"], enabled["adapter_sha256"])
        self.assertEqual(self.off["case"]["input"], dict(self.on["case"]["input"], auto_design=False,
                                                      paired_case=self.on["case"]["id"]))

    def test_toggle_is_committed_and_kept_with_auto_prune_enabled(self):
        for checkpoint, expected in (("stock-auto-settings", True), ("draft-auto-off", False),
                                     ("reopen-committed-settings", False), ("final-auto-settings", False)):
            with self.subTest(checkpoint=checkpoint):
                settings = self.settings(checkpoint)
                self.assertIs(settings[DESIGN]["selected"], expected)
                self.assertTrue(settings[PRUNE]["selected"])
                self.assertEqual(settings[DESIGN]["bounds"][:2], [418, 187] if expected else [419, 188])
        self.assertEqual(self.off["points"]["accept-settings"]["control"], [300, 496])
        self.assertEqual(self.off["points"]["reopen-committed-settings"]["control"], "ctrl+p")

    def test_same_original_tech_unlocks_and_all_player_state(self):
        for checkpoint in self.off["points"].keys() & self.on["points"].keys():
            with self.subTest(checkpoint=checkpoint):
                world = self.off["points"][checkpoint]["world"]
                self.assertEqual(world, self.on["points"][checkpoint]["world"])
                self.assertEqual([row["id"] for row in world["players"]], list(range(1, 8)))
        for checkpoint, label, turn, owned in (
            ("physics-breakthrough", "LASER (2)", 5, [3, 6]),
            ("mobility-breakthrough", "SPEEDER (2)", 6, [3, 5, 6]),
        ):
            with self.subTest(checkpoint=checkpoint):
                point = self.off["points"][checkpoint]
                self.assertEqual(point["world"]["turn"], turn)
                human, = [row for row in point["world"]["players"] if row["is_human"]]
                self.assertEqual(human["owned_tech_ids"], owned)
                self.assertEqual(self.locations(self.off, checkpoint)["unit-advance"]["label"], label)
        laser = self.locations(self.off, "physics-weapon")["weapon-0-1"]
        self.assertTrue(laser["enabled"])
        self.assertEqual((laser["label"], laser["bounds"]), ("LASER", [351, 172, 456, 263]))
        draft = self.off["points"]["physics-workshop"]
        self.assertEqual(draft["draft"], self.on["points"]["physics-workshop"]["draft"])
        self.assertEqual(draft["workshop_quote"]["preview_name"], "LASER SQUAD")
        self.assertEqual(draft["workshop_quote"]["cost_minerals"], 16)

    def test_original_proposal_and_roster_follow_auto_design_setting(self):
        after_acknowledgement = self.off["points"]["acknowledge-mobility"]
        self.assertEqual(after_acknowledgement["screen"], "goals")
        next_goal = self.on["points"]["post-mobility-goals"]
        self.assertEqual(after_acknowledgement["world"], next_goal["world"])
        self.assertEqual(after_acknowledgement["locations"], next_goal["locations"])
        self.assertEqual(self.locations(self.off, "acknowledge-mobility")["research-caption"]["label"],
                         "SELECT RESEARCH GOAL")
        self.assertEqual(self.on["points"]["auto-design-proposal"]["screen"], "proposals")
        disabled = self.designs(self.off, "mobility-workshop")
        self.assertEqual(disabled, self.designs(self.off, "physics-workshop"))
        enabled = self.designs(self.on, "mobility-workshop")
        self.assertEqual({slot: enabled[slot]["name"] for slot in enabled.keys() - disabled.keys()},
                         {64: "Recon Rover", 65: "Scout Rover"})
        self.assertFalse(disabled[20]["obsolete_for_player"])
        self.assertEqual(enabled[20], dict(disabled[20], obsolete_for_player=True))
        self.assertEqual(self.off["points"]["mobility-workshop"]["draft"]["slot"], 64)
        self.assertEqual(self.on["points"]["mobility-workshop"]["draft"]["slot"], 66)
        self.assertEqual(self.designs(self.off, "close-mobility-workshop"), disabled)
        self.assertEqual(self.designs(self.off, "mobility-production"), disabled)
        control = self.off["points"]["close-mobility-workshop"]["control"]
        left, top, right, bottom = self.locations(self.off, "mobility-workshop")["cancel"]["bounds"]
        self.assertTrue(left <= control[0] < right and top <= control[1] < bottom)

    def test_city_offers_share_the_facility_unlock_and_keep_the_queue(self):
        before = self.options(self.off, "physics-production")
        after = self.options(self.off, "mobility-production")
        enabled = self.options(self.on, "mobility-production")
        self.assertEqual([row["native_id"] for row in before], [2, 0, 1, 69, 72])
        self.assertEqual([row["native_id"] for row in after], [2, 0, 1, 27, 69, 72])
        self.assertEqual(after, enabled[2:])
        point = self.off["points"]["mobility-production"]
        self.assertEqual(after[point["picker"]["selected_index"]]["label"], "Formers")
        self.assertEqual(point["queue"], {"current": 1, "waiting": []})
        self.assertEqual(self.off["points"]["finish"]["queue"], point["queue"])
        self.assertEqual([r["prototype_id"] for r in point["world"]["units"] if r["owner"] == 1], [2])

    def test_elements_measure_visible_control_and_active_choices(self):
        for name, point in self.off["points"].items():
            with self.subTest(checkpoint=name):
                locations = point["locations"]
                self.assertEqual((locations["space"], locations["size"]), ("viewport-pixels-top-left", [1024, 768]))
                self.assertEqual(len(self.locations(self.off, name)), len(locations["elements"]))
                for row in locations["elements"]:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
