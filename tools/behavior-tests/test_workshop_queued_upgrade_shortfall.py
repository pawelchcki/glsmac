"""Test the original Workshop bulk retrofit refusal against its funded paired route."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-queued-upgrade-shortfall"
FUNDED = "design-workshop-queued-upgrade"
SOLO = "design-workshop-individual-upgrade"
SOLO_ID = "workshop-individual-upgrade-insufficient-energy"
OBSERVED = "world", "human_base", "energy", "rival_queues", "prototypes", "map_selection"
QUEUE = {"current": 66, "size": 3, "waiting": [66, 2, 66]}


def accepted_pack(slug):
    suite = read_json(UI / "cases" / f"{slug}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{slug}.json")
    return record, suite["cases"], validate_observations(record, suite)


class WorkshopQueuedUpgradeShortfallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cases, outputs = accepted_pack(SLUG)
        cls.case, = cases
        cls.trace = outputs[cls.case["id"]]["trace"]
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeats_pin_the_map_binary_and_independent_low_treasury_build(self):
        solo, _, solo_cases = accepted_pack(SOLO)
        funded, _, _ = accepted_pack(FUNDED)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(len(self.trace), 23)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 1000)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256"):
            self.assertEqual(self.record["reference"][key], solo["reference"][key])
            self.assertEqual(self.record["reference"][key], funded["reference"][key])
        self.assertEqual(self.record["reference"]["paired_adapters"], {
            SOLO: solo["reference"]["adapter_sha256"], FUNDED: funded["reference"]["adapter_sha256"],
        })
        self.assertEqual(self.record["reference"]["gaian_source"], solo["reference"]["gaian_sources"][SOLO_ID])
        baseline = solo_cases[SOLO_ID]["trace"][0]
        for key in ("world", "human_base", "energy", "map_selection"):
            self.assertEqual(self.points["built-source"][key], baseline[key])

    def test_same_actual_controls_form_the_funded_and_unfunded_queue(self):
        _, funded_cases, funded_outputs = accepted_pack(FUNDED)
        funded_case, = funded_cases
        output, = funded_outputs.values()
        self.assertEqual(self.case["input"]["starting_energy_bonus"], 0)
        steps = self.case["input"]["steps"]
        for input_step, observed in zip(steps, self.trace, strict=True):
            with self.subTest(action=observed["action"]):
                self.assertEqual(observed["action"], input_step["id"])
                self.assertEqual(observed["screen"], input_step["screen"])
                self.assertEqual(observed["control"], input_step.get("control"))
        length = [point["action"] for point in self.trace].index("select-source-design") + 1
        self.assertEqual(steps[:length], funded_case["input"]["steps"][:length])
        for low, paid in zip(self.trace[:length], output["trace"][:length], strict=True):
            with self.subTest(action=low["action"]):
                for key in ("queue", "picker", "draft", "world", "prototypes"):
                    self.assertEqual(low[key], paid[key])
                self.assertEqual(low["energy"], dict(paid["energy"], **{"1": 14}))
        self.assertEqual(self.points["store-queue"]["queue"], QUEUE)

    def test_shortfall_only_offers_ok_and_down_does_not_reveal_a_choice(self):
        expected_lines = [
            "TO UPGRADE ALL OF OUR OBSOLETE LASER INFANTRY (2-1-1) UNITS TO THE",
            "NEW LASER SQUAD (2-2-1) MODEL WOULD COST 40 ENERGY CREDITS. AT",
            "PRESENT WE HAVE ONLY 14 CREDITS IN RESERVE.",
        ]
        for action in ("request-upgrade", "press-down", "reopen-shortfall"):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["modal_state"], 2)
                self.assertTrue(point["workshop_open"])
                self.assertIsNone(point["upgrade_quote"])
                self.assertEqual(point["notice"], {
                    "caption": "OPERATIONS DIRECTOR", "lines": expected_lines,
                    "cost_energy": 40, "available_energy": 14, "responses": ["OK"],
                })
                layout = self.elements(action)
                self.assertEqual(set(layout), {
                    "dialog", "title-panel", "caption", "portrait", "message-panel", "message-0", "message-1",
                    "message-2", "ok", "ok-label",
                })
                self.assertEqual([row["id"] for row in layout.values() if row["role"] == "button"], ["ok"])
                self.assertEqual(layout["dialog"]["bounds"], [170, 285, 854, 484])
                self.assertEqual(layout["ok"]["bounds"], [182, 454, 840, 474])
                self.assertEqual(layout["ok-label"]["bounds"], [501, 458, 520, 470])
                self.assertEqual(layout, self.elements("request-upgrade"))

    def test_keyboard_and_pointer_acknowledgment_return_to_the_same_workshop_draft(self):
        before = self.points["select-source-design"]
        for action, control in (("acknowledge-enter", "Return"), ("acknowledge-ok", [510, 464])):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["control"], control)
                self.assertEqual(point["modal_state"], 1)
                self.assertTrue(point["workshop_open"])
                self.assertEqual(point["draft"], before["draft"])
                self.assertEqual(point["draft"]["slot"], 66)
                self.assertIsNone(point["notice"])
                layout = self.elements(action)
                self.assertEqual(layout["active-count"]["label"], "1 ACTIVE")
                self.assertEqual(layout["production-count"]["label"], "3 IN PRODUCTION")

    def test_refusal_keeps_map_units_designs_city_and_all_seven_factions(self):
        first = self.points["built-source"]
        fields = {key: first[key] for key in OBSERVED}
        self.assertEqual([row["id"] for row in first["world"]["players"]], list(range(1, 8)))
        self.assertEqual([row["owner"] for row in first["rival_queues"]], list(range(2, 8)))
        self.assertEqual(first["energy"]["1"], 14)
        unit, = [row for row in first["world"]["units"] if row["runtime_id"] == 7]
        self.assertEqual((unit["owner"], unit["prototype_id"], unit["home_base_id"], unit["x"], unit["y"],
                          unit["order_code"], unit["movement_spent"]), (1, 66, 0, 19, 67, 0, 0))
        self.assertEqual(first["human_base"]["raw_minerals"], 0)
        for point in self.trace:
            with self.subTest(action=point["action"]):
                self.assertEqual({key: point[key] for key in OBSERVED}, fields)
        start = self.trace.index(self.points["store-queue"])
        for point in self.trace[start:]:
            self.assertEqual(point["queue"], QUEUE)

    def test_reopened_queue_preserves_order_and_both_offered_designs(self):
        final = self.points["reopen-queue"]
        self.assertEqual([row["native_id"] for row in final["picker"]["options"]], [66, 65, 64, 2, 0, 69, 73])
        layout = self.elements("reopen-queue")
        self.assertEqual([layout[f"waiting-{i}"]["label"] for i in (1, 2, 3)],
                         ["1. LASER INFANTRY", "2. SCOUT PATROL", "3. LASER INFANTRY"])
        self.assertEqual(layout["option-0"]["native_id"], 66)
        self.assertEqual(layout["option-1"]["native_id"], 65)
        self.assertEqual(layout["waiting-4-focus"]["bounds"], [148, 640, 233, 654])
        self.assertEqual(self.elements("finish-map")["map-unit"]["label"], "LASER INFANTRY")

    def test_all_reported_bounds_are_viewport_pixels(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                locations = point["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                rows = locations["elements"]
                ids = {row["id"] for row in rows}
                self.assertEqual(len(ids), len(rows))
                for row in rows:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(row["parent"], ids | {None})


if __name__ == "__main__":
    unittest.main()
