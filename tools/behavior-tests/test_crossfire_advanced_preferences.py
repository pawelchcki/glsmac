from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import NATIVE, walk_rectangles
from ui import audio_visual_locations_contract as preferences
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-advanced-preferences.json"
OBSERVATIONS = UI / "observations"
NEW_FACILITY = "STOP FOR NEW FACILITIES BUILT."

ADVANCED = (
    "RADIO BUTTONS SELECT WITH SINGLE CLICK.", "CLICK ON UNIT ALWAYS CANCELS ORDERS.",
    "CONFIRM ODDS BEFORE ATTACKING.", "PAUSE AFTER EVERY BATTLE.", "FAST BATTLE RESOLUTION.",
    "MOVE UNITS WITH ORDERS QUICKLY.", "MOVE ALL UNITS QUICKLY.", "DON'T CENTER ON UNITS WITH ORDERS.",
    "ZOOM-TO-BASE DOESN'T RECENTER MAP.", "DETAILED MAIN MENUS.", "DETAILED RIGHT-CLICK MENUS.",
    "RIGHT-CLICK POPS UP MENU.",
)
AUTOMATION = (
    "AIR UNITS RETURN HOME WHEN REACH LIMIT OF FUEL RANGE.", "AUTOMATED FORMERS CAN PLANT FORESTS.",
    "AUTOMATED FORMERS CAN RAISE/LOWER TERRAIN.", "AUTOMATED FORMERS CAN BUILD CONDENSERS, BOREHOLES, ETC.",
    "AUTOMATED FORMERS CAN REMOVE FUNGUS.", "AUTOMATED FORMERS CAN BUILD SENSORS.",
    "AUTOMATED FORMERS CAN BUILD ROADS AND TUBES.", "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ PACT.",
    "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TREATY.", "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TRUCE.",
    "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ VENDETTA.",
    "DO NOT CANCEL FOR UNITS OF DIFFERENT CLASS (LAND/SEA/AIR).",
    "WAKE PASSENGERS WHEN TRANSPORT REACHES LAND.", "ALWAYS INVESTIGATE MONOLITH.",
)


class CrossfireAdvancedPreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        reference = OBSERVATIONS / "smacx-gog-2.0-crossfire-advanced-preferences.json"
        cls.record = read_json(reference)
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_repeated_original_used_physical_small_display_and_same_seven_players(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_advanced_preferences.v1")
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        baseline, = read_json(OBSERVATIONS / "smacx-gog-2.0-datalinks-locations.json")["observations"]
        self.assertEqual(self.output["world"], baseline["output"]["world"])
        self.assertEqual([row["id"] for row in self.output["world"]["players"]], list(range(1, 8)))

    def test_actual_tab_inventory_and_visible_native_registrations(self):
        classic, = read_json(OBSERVATIONS / "smac-gog-classic-map-preferences.json")["observations"]
        classic_pages = {p["action"]["id"]: p["locations"]["rows"] for p in classic["output"]["trace"]
                         if p["action"]["id"] in ("warning-open", "warning-more")}
        self.assertEqual(self.labels("advanced"), ADVANCED)
        self.assertEqual(self.labels("automation"), AUTOMATION)
        self.assertEqual(self.labels("warning"), tuple(row["label"] for row in classic_pages["warning-open"]))
        self.assertEqual(self.labels("warning-more"), tuple(row["label"] for row in classic_pages["warning-more"]))
        self.assertEqual(self.panel("warning-back")["rows"], self.panel("warning")["rows"])

        lists = {
            "game": ("PREFERENCES", "basic-checkbox-list", 386),
            "advanced": ("ADV. PREFERENCES", "advanced-checkbox-list", 386),
            "warning": ("WARNING PREFERENCES", "warning-checkbox-list", 331),
            "warning-continuation": ("WARNING PREFERENCES", "warning-continuation-checkbox-list", 291),
            "automation": ("AUTOMATION PREFERENCES", "automation-checkbox-list", 386),
        }
        for phase in self.trace.values():
            panel = phase["panel"]
            if panel is None:
                continue
            with self.subTest(checkpoint=phase["id"]):
                title, identity, bottom = lists[panel["page"]]
                self.assertEqual(panel["active_tab"], title)
                self.assertEqual(panel["list_registration"]["id"], identity)
                self.assertEqual(panel["native_checkbox_bounds"], [306, 10, 763, bottom])
                self.assertEqual(panel["native_window_bounds"], [50, 0, 828, 390])
                self.assertEqual(panel["window_registration"]["id"], "preferences")
                self.assertEqual(set(panel["buttons"]), set(preferences.TABS + preferences.ACTIONS))
                self.assertEqual([name for name, b in panel["buttons"].items() if b["selected"]], [title])
                self.assertEqual([name for name, b in panel["buttons"].items() if b["highlighted"]], [title])
                controls = [panel["list_registration"]]
                for b in panel["buttons"].values():
                    self.assertEqual(b["native_bounds"], b["painted_bounds"])
                    controls.append(b["registration"])
                if "page_control" in panel:
                    controls.append(panel["page_control"]["registration"])
                self.assertTrue(all(node["parent"] == "preferences" for node in controls))
                self.assertEqual(len({node["registry_index"] for node in controls}), len(controls))

    def test_warning_more_and_back_use_same_partly_covered_native_control(self):
        more, back = (self.panel(phase)["page_control"] for phase in ("warning", "warning-more"))
        self.assertEqual([more["label"], back["label"]], ["MORE", "BACK"])
        self.assertEqual([more["glyph_bounds"], back["glyph_bounds"]],
                         [[400, 366, 425, 375], [400, 366, 426, 375]])
        for control in (more, back):
            self.assertEqual(control["registration"]["id"], "more")
            self.assertEqual(control["native_bounds"], [306, 360, 520, 380])
            self.assertEqual(control["visible_fill_bounds"], [[306, 360, 520, 375], [306, 378, 498, 380]])
        self.assertEqual(self.panel("warning-back")["page_control"]["label"], "MORE")

    def test_pending_warning_cancel_apply_and_restore_agree_with_original_bit(self):
        cleared = ["apply", "reopen-applied", "warning-restore-draft"]
        self.assertEqual([name for name, p in self.trace.items() if not p["native_new_facility_warning"]], cleared)
        self.assertEqual([name for name, p in self.trace.items() if p["panel"] is None],
                         ["initial", "cancel", "apply", "restore", "close"])
        stock = self.panel("warning")["rows"]
        for name, checked in (
            ("warning", True), ("warning-draft-off", False), ("warning-draft-retained", False),
            ("reopen-canceled", True), ("warning-draft-for-ok", False), ("reopen-applied", False),
            ("warning-restore-draft", True), ("reopen-restored", True),
        ):
            rows = self.panel(name)["rows"]
            self.assertEqual((rows[0]["label"], rows[0]["checked"]), (NEW_FACILITY, checked))
            self.assertEqual(rows[0]["label_glyphs"], stock[0]["label_glyphs"])
            self.assertEqual(rows[1:], stock[1:])

    def test_location_index_distinguishes_clipped_native_window_from_800px_paint(self):
        locations = list(walk_rectangles(self.output))
        native = [row for row in locations if row[3] == NATIVE]
        visible = [row for row in locations if row[3] == VIEWPORT_SPACE]
        self.assertEqual(len(locations), 799)
        self.assertEqual(len(native), 166)
        self.assertEqual(len(visible), 633)
        self.assertTrue(all(0 <= left < right <= 800 and 0 <= top < bottom <= 600
                            for _, _, _, _, (left, top, right, bottom) in visible))

    def panel(self, identity):
        return self.trace[identity]["panel"]

    def labels(self, identity):
        return tuple(row["label"] for row in self.panel(identity)["rows"])
