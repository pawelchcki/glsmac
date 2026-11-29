"""Check the original compact Hurry quote and the canceled and paid drafts."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import walk_rectangles
from ui.first_city_hurry_contract import BASELINE_ENERGY, PAID_ENERGY
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-city-hurry.json"
OBSERVATIONS = UI / "observations"


class CrossfireCityHurryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-hurry.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_independent_runs_use_the_stock_compact_city(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_city_hurry.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(len(self.trace), 16)
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        previous, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-viewport.json")["observations"]
        self.assertEqual(self.output["initial_world"], previous["output"]["world"])
        self.assertEqual(self.trace["tutorial"]["tutorial"], previous["output"]["trace"][1]["paint"])
        self.assertEqual(self.output["initial_world"]["turn"], 1)
        self.assertEqual([p["id"] for p in self.output["initial_world"]["players"]], list(range(1, 8)))

    def test_quote_reopens_with_default_and_moves_focus(self):
        opened = self.trace["quote"]
        self.assertEqual(opened["render"], {"full_cost_energy": 32, "available_energy": 11, "selected": 0})
        for identity in ("quote-again", "reopen-quote"):
            self.assertEqual(self.trace[identity]["locations"], opened["locations"])
            self.assertEqual(self.trace[identity]["render"], opened["render"])
        for identity in ("partial", "partial-again"):
            expected = self.elements("quote")
            for index in (0, 1):
                expected[f"quote-choice-{index}"] = {**expected[f"quote-choice-{index}"], "selected": index == 1}
            self.assertEqual(self.elements(identity), expected)
            self.assertEqual(self.trace[identity]["render"], {**opened["render"], "selected": 1})
        geometry = self.elements("quote")
        self.assertEqual(geometry["quote"]["bounds"], [181, 214, 618, 385])
        self.assertEqual(geometry["quote-title"]["bounds"], [316, 234, 480, 244])
        self.assertEqual(geometry["quote-choice-0"]["label"], "NEVER MIND.")
        self.assertEqual(geometry["quote-choice-1"]["label"], "MAKE PARTIAL PAYMENT.")
        self.assertEqual(geometry["quote-ok"]["bounds"], [200, 350, 597, 370])

    def test_amount_default_edit_cancel_and_reopen(self):
        for identity, amount in (("amount", 11), ("typed", 10), ("amount-again", 11), ("typed-again", 10)):
            with self.subTest(checkpoint=identity):
                self.assertEqual(self.trace[identity]["render"], {"minimum": 0, "maximum": 11, "value": amount})
                fields = self.elements(identity)
                self.assertEqual(fields["payment"]["bounds"], [180, 242, 620, 358])
                self.assertEqual(fields["payment-field"]["bounds"], [196, 286, 602, 315])
                self.assertEqual(fields["payment-ok"]["bounds"], [199, 323, 397, 343])
                self.assertEqual(fields["payment-cancel"]["bounds"], [401, 323, 599, 343])
                self.assertEqual(fields["payment-value"]["label"], str(amount))
                self.assertEqual("payment-selection" in fields, amount == 11)
        self.assertEqual(self.elements("amount")["payment-selection"]["bounds"], [264, 290, 278, 307])
        self.assertEqual(self.elements("typed")["payment-value"]["bounds"], [265, 293, 277, 304])
        self.assertEqual(self.elements("amount"), self.elements("amount-again"))
        self.assertEqual(self.elements("typed"), self.elements("typed-again"))
        for phase in ("dismiss-quote", "cancel-amount"):
            for key in ("render", "native", "locations"):
                self.assertEqual(self.trace[phase][key], self.trace["city"][key])

    def test_confirmation_changes_only_the_observed_gaian_transaction(self):
        large, = read_json(OBSERVATIONS / "smacx-gog-2.0-first-city-hurry.json")["observations"]
        self.assertEqual(self.output["initial_world"], large["output"]["initial_world"])
        self.assertEqual(self.output["paid_world"], large["output"]["paid_world"])
        expected = deepcopy(self.output["initial_world"])
        base, = [base for base in expected["bases"] if base["owner"] == 1]
        self.assertEqual((base["x"], base["y"], base["raw_minerals"]), (19, 67, 9))
        base["raw_minerals"] = 11
        self.assertEqual(self.output["paid_world"], expected)
        queues = self.trace["map"]["native"]["queues"]
        self.assertEqual(sorted(queues), list("1234567"))
        self.assertTrue(all(queue["size"] == 0 and not queue["waiting"] for queue in queues.values()))
        for step in self.case["input"]["steps"]:
            with self.subTest(checkpoint=step["id"]):
                paid = step.get("paid", False)
                native = self.trace[step["id"]]["native"]
                self.assertEqual(native["queues"], queues)
                self.assertEqual(native["energy"], PAID_ENERGY if paid else BASELINE_ENERGY)
                self.assertEqual((native["project_id"], native["raw_minerals"]), (1, 11 if paid else 9))
                self.assertEqual(native["modal_state"], int(step["view"] in ("quote", "payment")))
                self.assertEqual(native["city_visible"], step["view"] != "map")
        self.assertEqual(self.trace["city"]["render"]["turns"], 7)
        self.assertEqual(self.trace["paid"]["render"]["turns"], 5)
        self.assertEqual(self.trace["paid"]["render"]["credits"], 1)
        before, after = self.elements("city"), self.elements("paid")
        self.assertEqual(before["hurry"]["bounds"], [139, 568, 237, 588])
        self.assertEqual(after["hurry"]["bounds"], before["hurry"]["bounds"])
        self.assertEqual(before["energy-amount"]["bounds"], [116, 318, 128, 327])
        self.assertEqual(after["energy-amount"]["bounds"], [116, 318, 121, 327])
        self.assertEqual(before["remaining-mineral-boxes"]["bounds"], [32, 526, 127, 559])
        self.assertEqual(after["remaining-mineral-boxes"]["bounds"], [60, 526, 127, 559])
        self.assertEqual(self.trace["close-city"]["render"], self.trace["map"]["render"])

    def test_measurements_fit_the_physical_viewport(self):
        rectangles = list(walk_rectangles(self.output))
        self.assertEqual(len(rectangles), 169)
        for _, _, _, space, (x1, y1, x2, y2) in rectangles:
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600)
        for point in self.trace.values():
            self.assertEqual(point["locations"]["size"], [800, 600])
            elements = self.elements(point["id"])
            self.assertEqual(len(elements), len(point["locations"]["elements"]))
            for entry in elements.values():
                if entry["parent"] is None:
                    continue
                left, top, right, bottom = entry["bounds"]
                x1, y1, x2, y2 = elements[entry["parent"]]["bounds"]
                self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, entry)

    def elements(self, identity):
        return {entry["id"]: entry for entry in self.trace[identity]["locations"]["elements"]}
