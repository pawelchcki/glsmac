"""Verify repeat-backed classic Laser Squad production and unit selection."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


class ClassicWorkshopLaserProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-workshop-laser-production.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-workshop-laser-production.json")
        cls.output, = validate_observations(cls.record, cases).values()
        cls.points = {row["id"]: row["locations"] for row in cls.output["trace"]}

    def nodes(self, checkpoint):
        return {row["id"]: row for row in self.points[checkpoint]["elements"]}

    def assert_inside(self, outer, inner):
        x1, y1, x2, y2 = outer
        left, top, right, bottom = inner
        self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, (outer, inner))

    def test_two_independent_original_runs_bind_creation_and_mineral_input(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_workshop_laser_production.v1")
        self.assertEqual(self.record["reference"]["observation"], "painted-only")
        setup_cases = read_json(UI / "cases/classic-workshop-laser.json")
        setup_record = read_json(UI / "observations/smac-gog-classic-workshop-laser.json")
        setup_id, = validate_observations(setup_record, setup_cases)
        self.assertEqual(self.output["creation_prefix_case"], self.case["input"]["creation_prefix"])
        self.assertEqual(self.output["creation_prefix_case"], setup_id)
        self.assertEqual(self.output["source_fixture"], setup_record["observations"][0]["output"]["source_fixture"])
        self.assertEqual(self.output["initial_mineral_income"],
                         {"net_per_turn": self.case["input"]["initial_minerals_per_turn"],
                          "bounds": [715, 355, 756, 364]})
        self.assertEqual(list(self.points), [step["id"] for step in self.case["input"]["steps"]])

    def test_picker_highlight_precedes_real_city_project_and_mineral_progress(self):
        picker = self.points["highlight-laser"]
        self.assertEqual(picker["project"]["label"], "COLONY POD")
        self.assertEqual(picker["selected_index"], 0)
        self.assertEqual(picker["cards"][0]["option"]["label"], "LASER SQUAD")
        self.assertEqual(picker["cards"][0]["focus_outline"], [177, 70, 307, 173])
        for checkpoint, estimate in (("confirm-project", 2), ("project-my2102", 1)):
            city = self.points[checkpoint]
            self.assertEqual((city["project"], city["turn_estimate"]), ("LASER SQUAD", estimate))
            self.assertEqual(city["mineral_income"]["net_per_turn"], 2)
            self.assertEqual(self.nodes(checkpoint)["project"]["bounds"], [29, 643, 110, 654])
            self.assertEqual(self.nodes(checkpoint)["project-turns"]["label"], f"TURNS: {estimate}")
            self.assertEqual([self.nodes(checkpoint)[f"queue-row-{i}"]["label"] for i in range(1, 9)],
                             [f"{i}. EMPTY SLOT" for i in range(1, 9)])

    def test_two_ordinary_turns_reach_prototype_milestone_and_gallery(self):
        self.assertEqual(self.points["close-city-2101"]["year"], 2101)
        self.assertEqual(self.points["my2102"]["year"], 2102)
        self.assertEqual(self.points["close-city-2102"]["year"], 2102)
        for before, after in (("first-turn-warning", "choose-first-end"),
                              ("second-turn-warning", "choose-second-end")):
            self.assertEqual([key for key, choice in self.points[before]["choices"].items() if choice["selected"]],
                             ["cancel"])
            self.assertEqual([key for key, choice in self.points[after]["choices"].items() if choice["selected"]],
                             ["yes"])
        milestone = self.nodes("prototype-milestone")
        self.assertEqual(milestone["caption"]["label"], "FIRST VEHICLE PROTOTYPE ON PLANET")
        self.assertEqual(milestone["caption"]["bounds"], [257, 132, 736, 143])
        self.assertEqual(milestone["caption-panel"]["bounds"], [252, 127, 773, 174])
        self.assertEqual((milestone["action"]["label"], milestone["action"]["bounds"]),
                         ("BACK", [824, 747, 1024, 768]))
        gallery = self.nodes("milestone-gallery")
        self.assertEqual(gallery["action"]["label"], "CLOSE")
        self.assertEqual(gallery["action-label"]["bounds"], [901, 753, 946, 763])
        self.assertEqual(gallery["gallery-insignia"]["bounds"], [487, 197, 536, 244])

    def test_completed_laser_stack_card_selects_laser_after_first_unit_guide(self):
        notice = self.nodes("production-notice")
        self.assertEqual(self.points["production-notice"]["year"], 2103)
        self.assertEqual(notice["build-notice"]["label"], "GAIA'S LANDING BUILDS LASER SQUAD.")
        self.assertEqual(notice["build-notice"]["bounds"], [294, 589, 489, 599])
        self.assertEqual(notice["unit-name"]["label"], "SCOUT PATROL")
        self.assertTrue(notice["scout-card"]["selected"])
        self.assertFalse(notice["laser-card"]["selected"])
        self.assertEqual(notice["laser-card-stats"]["label"], "2-1-1")
        guide = self.nodes("select-laser-unit")
        self.assertEqual(guide["guide-close"]["bounds"], [24, 725, 624, 745])
        self.assertEqual(guide["guide-message"]["bounds"], [18, 670, 632, 719])
        self.assertEqual(guide["guide-leader-origin"]["bounds"], [324, 649, 327, 650])
        self.assertTrue(guide["unit-name"]["clipped"])
        unit = self.nodes("close-unit-guide")
        self.assertTrue(unit["laser-card"]["selected"])
        self.assertFalse(unit["scout-card"]["selected"])
        self.assertEqual(unit["laser-card"]["bounds"], [209, 707, 274, 755])
        self.assertEqual({key: unit[key]["label"] for key in ("unit-name", "unit-stats", "morale", "home", "moves", "orders")},
                         {"unit-name": "LASER SQUAD", "unit-stats": "(2-1-1)", "morale": "GREEN",
                          "home": "GAIA'S LANDING", "moves": "MOVES:1", "orders": "NO ORDERS"})

    def test_workshop_reselect_reports_completed_prototype_and_usage(self):
        completed = self.nodes("inspect-completed-design")
        self.assertEqual(completed["draft-quote"]["label"], "COST: 20")
        self.assertEqual(completed["prototype-complete"]["label"], "PROTOTYPE COMPLETE")
        self.assertEqual(completed["prototype-complete"]["bounds"], [441, 244, 576, 253])
        self.assertEqual(self.points["inspect-completed-design"]["roster_selection"], ["1. LASER"])
        self.assertEqual(self.points["inspect-completed-design"]["rendered_usage"],
                         {"active": 1, "in_production": 1})
        self.assertEqual(completed["usage-active"]["bounds"], [161, 613, 200, 622])
        self.assertEqual(completed["usage-production"]["bounds"], [141, 627, 220, 638])

    def test_viewport_geometry_and_actual_pointer_targets(self):
        for checkpoint, location in self.points.items():
            self.assertEqual((location["space"], location["size"]), ("viewport-pixels-top-left", [1024, 768]))
            seen = {}
            for row in location.get("elements", []):
                identity, parent = row["id"], row["parent"]
                self.assertNotIn(identity, seen, checkpoint)
                self.assert_inside(seen[parent] if parent else [0, 0, 1024, 768], row["bounds"])
                seen[identity] = row["bounds"]
        steps = self.case["input"]["steps"]
        for previous, current in zip(steps, steps[1:]):
            if "target" not in current:
                continue
            state = self.points[previous["id"]]
            identity = current["target"]
            if "elements" in state:
                bounds = self.nodes(previous["id"])[identity]["bounds"]
            elif identity == "turn-complete":
                bounds = state["turn_complete"]["bounds"]
            elif state["view"] == "turn-warning":
                bounds = state["ok"]["bounds"] if identity == "ok" else state["choices"][identity]["bounds"]
            else:
                bounds = state["buttons"][identity]["bounds"]
            x, y = current["input"]
            self.assert_inside(bounds, [x, y, x + 1, y + 1])
