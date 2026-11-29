import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import walk_rectangles
from ui import crossfire_menu_viewport_original as small
from ui.spatial import VIEWPORT_SPACE


class CrossfireMenuViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(small.CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(small.UI / "observations/smacx-gog-2.0-crossfire-menu-viewport.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["checkpoints"]
        cls.points = {point["id"]: point for point in cls.trace}
        baseline, = read_json(small.BASELINE)["observations"]
        cls.baseline = baseline["output"]["checkpoints"]
        cls.baseline_id = baseline["id"]

    def test_repeated_original_runs_used_physical_800px_display(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], small.CONTRACT)
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(reference["adapter_sha256"], small.fingerprint())
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.case["input"]["video_mode"], 800)
        self.assertEqual(self.case["input"]["viewport"], [800, 600])
        self.assertEqual(list(self.points), list(small.PHASES))

    def test_route_has_same_original_labels_order_and_focus_as_1024px(self):
        earlier = read_json(small.UI / "cases/multiplayer-locations.json")["cases"]
        self.assertEqual(len(earlier), 1)
        self.assertEqual(self.baseline_id, self.case["input"]["baseline_case"])
        self.assertEqual(earlier[0]["input"]["actions"], self.case["input"]["actions"])
        for original, baseline in zip(self.trace, self.baseline, strict=True):
            with self.subTest(phase=original["id"]):
                self.assertEqual(original["state"], baseline["state"])
                by_id = self.elements(original)
                for old in baseline["locations"]["elements"]:
                    current = by_id[old["id"]]
                    for field in ("role", "label", "parent", "selected"):
                        self.assertEqual(current.get(field), old.get(field))
        for phase, focus in (("transport-after-end", "INTERNET TCP/IP CONNECTION FOR DIRECTPLAY"),
                             ("host-default", "HOST"), ("join-selected", "JOIN"),
                             ("title-after-cancel", "MULTIPLAYER"),
                             ("hotseat-submenu", "NEW MULTIPLAYER GAME"),
                             ("title-after-escape", "MULTIPLAYER")):
            self.assertEqual(self.points[phase]["state"]["selected"], [focus])

    def test_sliding_menu_glyphs_only_translate(self):
        count = 0
        for point, baseline in zip(self.trace, self.baseline, strict=True):
            if point["state"]["kind"] != "sliding-menu":
                continue
            per_id = self.elements(point)
            for earlier in baseline["locations"]["elements"]:
                count += 1
                left, top, right, bottom = earlier["bounds"]
                self.assertEqual(per_id[earlier["id"]]["bounds"],
                                 [left - 224, top - 168, right - 224, bottom - 168])
        self.assertEqual(count, 25)

    def test_original_modals_get_narrower_and_role_question_wraps(self):
        transport = self.elements(self.points["transport"])
        old_transport = self.elements(self.baseline[1])
        self.assertEqual(transport["window"]["bounds"], [229, 203, 571, 396])
        self.assertEqual(old_transport["window"]["bounds"], [261, 284, 763, 484])
        roles = self.elements(self.points["host-default"])
        old_roles = self.elements(self.baseline[3])
        self.assertEqual(roles["window"]["bounds"], [230, 219, 569, 381])
        self.assertEqual(old_roles["window"]["bounds"], [262, 308, 761, 460])
        first, second = (roles[f"prompt-line-{index}"] for index in range(2))
        self.assertEqual(first["label"] + " " + second["label"], old_roles["prompt"]["label"])
        self.assertEqual(second["label"], "ONE?")
        self.assertLess(first["bounds"][3], second["bounds"][1])
        self.assertNotIn("prompt-line-1", old_roles)
        join = self.elements(self.points["join-selected"])
        for element in roles:
            self.assertEqual(roles[element]["bounds"], join[element]["bounds"])
        self.assertTrue(roles["row-0"]["selected"])
        self.assertTrue(join["row-1"]["selected"])

    def test_location_index_keeps_every_measured_rectangle_in_800px_viewport(self):
        def inside(inner, outer):
            return outer[0] <= inner[0] < inner[2] <= outer[2] and outer[1] <= inner[1] < inner[3] <= outer[3]

        for point in self.trace:
            location = point["locations"]
            self.assertEqual(location["size"], [800, 600])
            self.assertEqual(location["space"], VIEWPORT_SPACE)
            current = self.elements(point)
            self.assertEqual(len(current), len(location["elements"]))
            for row in current.values():
                self.assertTrue(inside(row["bounds"], [0, 0, 800, 600]))
                if row["parent"] is not None:
                    self.assertTrue(inside(row["bounds"], current[row["parent"]]["bounds"]))
                if "label_bounds" in row:
                    self.assertTrue(inside(row["label_bounds"], row["bounds"]))
        rectangles = list(walk_rectangles(self.output))
        self.assertEqual(len(rectangles), 119)
        self.assertTrue(all(rectangle[3] == VIEWPORT_SPACE for rectangle in rectangles))

    @staticmethod
    def elements(point):
        return {entry["id"]: entry for entry in point["locations"]["elements"]}
