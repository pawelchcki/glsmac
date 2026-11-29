"""Verify the Classic Governor's native Colony Pod eligibility and project changes."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicGovernorPodEligibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-governor-pod-eligibility.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-governor-pod-eligibility.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_repeat_and_frozen_advanced_settings_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 25)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-advanced-governor.json"),
                                        read_json(UI / "cases/classic-advanced-governor.json"))
        accepted = earlier[self.case["input"]["settings_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.trace[:6], accepted["trace"][:6])
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_only_colony_pod_permission_changes_and_rereads(self):
        baseline = self.points["advanced-baseline"]["settings"]
        self.assertEqual(len(baseline["options"]), 19)
        self.assertEqual([i for i, row in enumerate(baseline["options"]) if not row["checked"]], [1, 2, 18])
        pod = baseline["options"][15]
        self.assertEqual(pod, {
            "text": {"label": "GOVERNOR MAY PRODUCE COLONY PODS.", "bounds": [226, 508, 478, 523]},
            "checked": True, "checkbox": [185, 504, 203, 522], "bounds": [206, 504, 839, 523],
        })
        denied = {**baseline, "options": baseline["options"][:15] + [{**pod, "checked": False}]
                  + baseline["options"][16:]}
        for step in ("pod-deny-draft", "pod-deny-draft-again", "denied-reread"):
            self.assertEqual(self.points[step]["settings"], denied)
        for step in ("cancel-reread", "pod-allowed-draft", "restored-reread"):
            self.assertEqual(self.points[step]["settings"], baseline)
        for step in ("pod-deny-draft", "pod-deny-draft-again", "pod-allowed-draft"):
            self.inside(step, pod["checkbox"])
        self.inside("cancelled-report", baseline["buttons"]["cancel"]["bounds"])
        self.inside("denied-report", baseline["buttons"]["ok"]["bounds"])
        self.inside("restored-report", baseline["buttons"]["ok"]["bounds"])

    def test_report_distinguishes_cancelled_draft_explore_and_reallowing_pods(self):
        projects = (
            ("FORMERS", [493, 74, 539, 83], 20, (
                "selected-report", "pod-deny-draft", "cancelled-report", "cancel-reread",
                "pod-deny-draft-again", "denied-report",
            )),
            ("SCOUT PATROL", [492, 74, 561, 83], 10, (
                "denied-explore-report", "denied-explore-selected", "denied-reread", "pod-allowed-draft",
            )),
            ("COLONY POD", [492, 74, 554, 85], 30, ("restored-report", "restored-reread", "restored-done")),
        )
        for label, bounds, cost, identities in projects:
            for identity in identities:
                with self.subTest(identity=identity):
                    row = self.points[identity]["row"]
                    self.assertEqual(row["project"], {"label": label, "bounds": bounds})
                    self.assertEqual(row["project_cost"], cost)
                    self.assertTrue(row["selected"])
                    self.assertEqual(row["bounds"], [193, 59, 831, 99])
        self.assertEqual(self.points["cancelled-report"]["row"], self.points["selected-report"]["row"])
        self.assertEqual(self.points["denied-report"]["row"], self.points["selected-report"]["row"])
        command, = (button for button in self.points["selected-report"]["governor"]["governor_buttons"]
                    if button["label"]["text"] == "ADVANCED SETTINGS")
        self.inside("advanced-baseline", command["bounds"])
        self.inside("denied-reread", command["bounds"])

    def test_explore_highlight_and_city_guards_survive_reallowing_pods(self):
        start = self.points["denied-city"]
        for identity, project, bounds, selected in (
            ("denied-city", "FORMERS", [43, 643, 98, 652], False),
            ("denied-explore", "SCOUT PATROL", [25, 643, 115, 652], True),
            ("restored-explore-city", "COLONY POD", [32, 643, 108, 652], True),
        ):
            p = self.points[identity]
            self.assertEqual(p["project"], {"label": project, "bounds": bounds})
            self.assertEqual(p["year"]["label"], "M.Y. 2101")
            self.assertEqual(p["population"]["population"], 1)
            governor = p["governor"]
            self.assertTrue(governor["governor"]["enabled"])
            self.assertEqual([button["label"]["label"] for button in governor.values() if button.get("selected")],
                             ["EXPLORE"] if selected else [])
            self.assertEqual(p["queue_rows"], start["queue_rows"])
            self.assertEqual(p["inhabitants"], start["inhabitants"])
        explore = start["governor"]["governor-explore"]
        self.assertEqual(explore["bounds"], [180, 73, 290, 91])
        self.inside("denied-explore", explore["bounds"])
        self.assertEqual(self.steps["restored-explore-city"]["actions"], ["Enter"])
        for step in ("denied-map", "denied-explore-map", "restored-map", "restored-map-closed"):
            self.assertEqual(self.points[step], self.points["stock-map"])


if __name__ == "__main__":
    unittest.main()
