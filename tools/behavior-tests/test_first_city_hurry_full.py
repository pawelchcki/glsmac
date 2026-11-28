"""Check the original full-price Hurry locations, payment and repeated click."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


def evidence(name):
    suite = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{name}.json")
    output, = validate_observations(record, suite).values()
    return suite, record, output


def elements(point):
    return {item["id"]: item for item in point["locations"]["elements"]}


class FirstCityHurryFullTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.record, cls.output = evidence("first-city-hurry-full")
        cls.points = {point["id"]: point for point in cls.output["trace"]}

    def test_two_original_runs_and_seven_faction_baseline(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.first_city_hurry_full.v1")
        self.assertEqual(self.suite["cases"][0]["input"]["fixture"]["gaian_starting_bonus"], "ENERGY, 100")
        self.assertEqual(len(self.points), 9)
        _, _, partial = evidence("first-city-hurry")
        self.assertEqual(self.output["initial_world"], partial["initial_world"])
        before = self.points["initial-map"]["energy"]
        self.assertEqual(before, {**partial["trace"][0]["energy"], "1": 111})

    def test_quote_measures_all_actions_and_updates_only_focus(self):
        opened = self.points["open-quote"]
        focused = self.points["focus-full-payment"]
        self.assertEqual(opened["locations"], self.points["reopen-quote"]["locations"])
        self.assertEqual(opened["render"], {"full_cost_energy": 32, "available_energy": 111, "selected": 0})
        self.assertEqual(focused["render"], {**opened["render"], "selected": 1})
        original = elements(opened)
        moved = elements(focused)
        self.assertEqual(original["dialog"]["bounds"], [200, 289, 823, 480])
        self.assertEqual(original["ok"]["bounds"], [212, 450, 809, 470])
        for index, (label, top) in enumerate(zip(
            ("NEVER MIND.", "SPEND 32 ENERGY CREDITS.", "MAKE PARTIAL PAYMENT."), (376, 398, 420), strict=True,
        )):
            name = f"option-{index}"
            self.assertEqual(original[name]["label"], label)
            self.assertEqual(original[name]["bounds"], [212, top, 809, top + 20])
            self.assertEqual(original[name]["selected"], index == 0)
            self.assertEqual(moved[name], {**original[name], "selected": index == 1})

    def test_full_payment_changes_only_gaian_credits_and_minerals(self):
        before = self.points["open-base"]
        paid = self.points["confirm-full-payment"]
        self.assertEqual((before["raw_minerals"], paid["raw_minerals"]), (9, 16))
        self.assertEqual((before["render"]["turns"], paid["render"]["turns"]), (7, 0))
        self.assertEqual(paid["energy"], {**before["energy"], "1": 79})
        self.assertEqual((before["render"]["credits"], paid["render"]["credits"]), (111, 79))
        self.assertEqual(elements(before)["credits"]["bounds"], [228, 474, 247, 483])
        self.assertEqual(elements(paid)["credits"]["bounds"], [228, 474, 240, 483])
        expected = deepcopy(self.output["initial_world"])
        city, = [row for row in expected["bases"] if row["owner"] == 1]
        city["raw_minerals"] = 16
        self.assertEqual(self.output["funded_world"], expected)
        self.assertEqual(expected["turn"], 1)

    def test_cancel_and_reclick_leave_the_observed_transaction_state_unchanged(self):
        def controls(point):
            return {key: point[key] for key in ("modal_state", "locations", "render", "energy", "project_id", "raw_minerals")}

        self.assertEqual(controls(self.points["cancel-quote"]), controls(self.points["open-base"]))
        funded = self.points["confirm-full-payment"]
        again = self.points["click-hurry-after-funding"]
        self.assertEqual(controls(again), controls(funded))
        left, top, right, bottom = elements(funded)["hurry"]["bounds"]
        x, y = again["action"]
        self.assertTrue(left <= x < right and top <= y < bottom)
        self.assertEqual(again["modal_state"], 0)
        final = self.points["close-base"]
        self.assertEqual((final["screen"], final["project_id"], final["energy"], final["raw_minerals"]),
                         ("map", 1, funded["energy"], 16))
