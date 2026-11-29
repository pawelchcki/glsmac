"""Validate the original persisted recreation of a retired Workshop design."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-retired-design-recreation"
RETIRE = "design-workshop-two-base-retirement"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


def pack(slug):
    suite = read_json(UI / f"cases/{slug}.json")
    record = read_json(UI / f"observations/smacx-gog-2.0-{slug}.json")
    case, = suite["cases"]
    return case, record, validate_observations(record, suite)[case["id"]]["trace"]


class WorkshopRetiredDesignRecreationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.trace = pack(SLUG)
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeat_and_fixture_match_the_two_city_retirement(self):
        _, prior, source = pack(RETIRE)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], prior["reference"][key])
        self.assertEqual(self.record["reference"]["paired_adapter_sha256"], prior["reference"]["adapter_sha256"])
        self.assertEqual(self.trace[0]["action"], self.case["input"]["start_checkpoint"])
        self.assertEqual(self.trace[0], dict(source[-1], workshop_preview=None))
        self.assertEqual(len(self.trace), 15)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 775)
        for step, point in zip(self.case["input"]["steps"], self.trace[1:], strict=True):
            self.assertEqual((point["action"], point["screen"], point["controls"]),
                             (step["id"], step["screen"], step["controls"]))
            self.assertEqual(point["world"]["turn"], 5)
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(point["editor"], {"active": False, "used": True})

    def test_real_weapon_selection_changes_the_draft_before_apply_allocates_it(self):
        before = self.points["reopen-retired-slot"]
        self.assertEqual((before["draft"]["slot"], before["draft"]["weapon_id"]), (66, 0))
        self.assertEqual(before["workshop_preview"], {
            "status": "DESIGNING NEW UNIT (SLOT #3)", "preview_name": "SCOUT INFANTRY", "cost_minerals": 8,
        })
        self.assertEqual(self.elements("reopen-retired-slot")["draft-cost"]["label"], "COST: 8")
        menu = self.elements("open-weapon-picker")
        self.assertEqual(menu["weapon-0-0"]["label"], "HAND WEAPONS")
        self.assertTrue(menu["weapon-0-0"]["selected"])
        self.assertEqual(menu["weapon-0-1"]["label"], "LASER")
        self.assertTrue(menu["weapon-0-1"]["enabled"])
        self.assertFalse(menu["weapon-0-1"]["selected"])
        self.assertEqual(menu["weapon-0-1"]["bounds"], [351, 172, 456, 263])
        self.assertEqual(menu["weapon-0-1-value"]["label"], "2")
        draft = self.points["select-laser"]
        self.assertEqual(draft["draft"], dict(before["draft"], weapon_id=1))
        self.assertEqual(draft["workshop_preview"], {
            "status": "DESIGNING NEW UNIT (SLOT #3)", "preview_name": "LASER INFANTRY", "cost_minerals": 16,
        })
        for action in ("reopen-retired-slot", "open-weapon-picker", "select-laser"):
            self.assertEqual(self.points[action]["prototypes"], self.trace[0]["prototypes"])

    def test_apply_reuses_same_slot_flags_and_cost_then_persists_through_reopening(self):
        _, _, retired_trace = pack(RETIRE)
        old, = [point for point in retired_trace if point["action"] == "select-built-source"]
        original, = [row for row in old["prototypes"] if row["slot"] == 66]
        restored = self.points["apply-recreated-design"]
        actual, = [row for row in restored["prototypes"] if row["slot"] == 66]
        self.assertEqual(actual, original)
        self.assertEqual(actual["name"], "Laser Infantry")
        self.assertEqual(actual["stored_cost"], 2)
        self.assertTrue(actual["prototyped"])
        self.assertFalse(actual["obsolete_for_player"])
        self.assertEqual(restored["prototypes"], old["prototypes"])
        for action in ("apply-recreated-design", "select-recreated-card"):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual((point["draft"]["slot"], point["draft"]["weapon_id"]), (66, 1))
                self.assertEqual(point["workshop_preview"], {
                    "status": "EXAMINING PREVIOUS DESIGN", "preview_name": "LASER INFANTRY", "cost_minerals": 16,
                })
                layout = self.elements(action)
                self.assertEqual(layout["draft-cost"]["label"], "COST: 16")
                self.assertEqual(layout["draft-cost"]["bounds"], [483, 229, 540, 238])
                self.assertEqual(layout["apply"]["bounds"], [243, 489, 348, 509])
        self.assertEqual(self.points["reopen-workshop"]["draft"]["slot"], 67)
        self.assertEqual(self.points["reopen-workshop"]["workshop_preview"]["preview_name"], "SCOUT INFANTRY")
        card = self.elements("select-recreated-card")["roster-4"]
        self.assertEqual((card["label"], card["selected"], card["bounds"]), ("3. LASER", True, [315, 706, 385, 756]))
        index = self.trace.index(restored)
        for point in self.trace[index:]:
            self.assertEqual(point["prototypes"], restored["prototypes"])

    def test_apply_leaves_all_units_active_projects_stocks_and_queues_unchanged(self):
        initial = self.trace[0]
        self.assertEqual(initial["energy"]["1"], 115)
        self.assertEqual([(row["id"], row["current"], row["waiting"]) for row in initial["cities"] if row["owner"] == 1],
                         [(0, -69, [2]), (7, -69, [2, 65])])
        self.assertEqual([row["runtime_id"] for row in initial["world"]["units"] if row["owner"] == 1], [0])
        for point in self.trace:
            with self.subTest(action=point["action"]):
                for key in ("world", "cities", "energy"):
                    self.assertEqual(point[key], initial[key])

    def test_both_city_pickers_offer_recreated_design_with_the_same_quote(self):
        _, _, prior_trace = pack(RETIRE)
        prior_points = {row["action"]: row for row in prior_trace}
        for before, action in (("inspect-garden-queue", "inspect-garden-offers"),
                               ("inspect-landing-queue", "inspect-landing-offers")):
            with self.subTest(action=action):
                options = self.points[action]["picker"]["options"]
                self.assertEqual(options, [
                    {"native_id": 66, "label": "Laser Infantry", "details": ["16 turns", "2-1-1"]},
                    *prior_points[before]["picker"]["options"],
                ])
                layout = self.elements(action)
                self.assertEqual(layout["option-0"]["bounds"], [176, 69, 308, 174])
                self.assertEqual(layout["option-0"]["native_id"], 66)
                self.assertEqual(layout["option-0-name"]["label"], "LASER INFANTRY")
                self.assertEqual(layout["active-project"]["label"], "STOCKPILE ENERGY")
                self.assertEqual(layout["queue-cancel"]["bounds"], [718, 505, 818, 525])
        self.assertEqual(self.points["inspect-garden-offers"]["picker"]["selected_index"], 1)
        self.assertEqual(self.points["focus-garden-laser"]["picker"]["selected_index"], 0)
        self.assertTrue(self.elements("focus-garden-laser")["option-0"]["selected"])

    def test_all_measured_elements_use_exclusive_viewport_bounds(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                locations = point["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                elements = locations["elements"]
                ids = {row["id"] for row in elements}
                self.assertEqual(len(ids), len(elements))
                for row in elements:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(row["parent"], ids | {None})


if __name__ == "__main__":
    unittest.main()
