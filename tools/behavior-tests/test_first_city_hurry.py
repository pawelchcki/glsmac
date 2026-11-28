"""Verify witnessed original Formers Hurry quote, cancellation, and partial payment."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import first_city_hurry_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/first-city-hurry.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-first-city-hurry.json"


class OriginalFirstCityHurryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}
        cls.repeat = record["repeat"]

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_original_repeat_and_measurement_count(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 10)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 78)

    def test_stock_quote_offers_partial_payment_with_full_cost_visible(self):
        quote = self.points["open-hurry"]
        self.assertEqual(quote["render"], {"available_energy": 11, "full_cost_energy": 32, "selected": 0})
        geometry = self.elements("open-hurry")
        self.assertEqual(geometry["dialog"]["bounds"], [200, 300, 823, 469])
        self.assertEqual(geometry["title"]["label"], "OPERATIONS DIRECTOR")
        self.assertEqual(geometry["title"]["bounds"], [428, 313, 592, 323])
        self.assertEqual([row["label"] for row in geometry.values() if row["role"] == "option"],
                         ["NEVER MIND.", "MAKE PARTIAL PAYMENT."])
        self.assertEqual(geometry["choice-1"]["bounds"], [212, 409, 809, 429])
        self.assertEqual(geometry["ok"]["bounds"], [212, 439, 809, 459])

    def test_cancel_and_focus_do_not_spend_or_transfer_minerals(self):
        canceled = self.points["cancel-hurry"]
        self.assertEqual(canceled["modal_state"], 0)
        self.assertEqual(canceled["render"], self.points["open-base"]["render"])
        self.assertEqual(self.elements("open-hurry"), self.elements("reopen-hurry"))
        self.assertEqual(self.points["highlight-partial"]["render"]["selected"], 1)
        self.assertTrue(self.elements("highlight-partial")["choice-1"]["selected"])
        for action in ("open-hurry", "cancel-hurry", "reopen-hurry", "highlight-partial", "type-payment"):
            point = self.points[action]
            self.assertEqual(point["energy"], contract.BASELINE_ENERGY)
            self.assertEqual((point["project_id"], point["raw_minerals"]), (1, 9))

    def test_payment_dialog_measures_the_selected_default_and_edit(self):
        initial = self.elements("open-payment")
        typed = self.elements("type-payment")
        self.assertEqual(initial["dialog"]["bounds"], [199, 329, 825, 440])
        self.assertEqual(initial["title"]["label"], "ENTER PAYMENT AMOUNT (0-11)")
        self.assertEqual(initial["payment-panel"]["bounds"], [208, 366, 814, 398])
        self.assertEqual(initial["input-selection"]["bounds"], [284, 370, 300, 390])
        self.assertEqual(initial["payment-value"]["label"], "11")
        self.assertNotIn("input-selection", typed)
        self.assertEqual(typed["payment-value"]["label"], "10")
        self.assertEqual(typed["payment-value"]["bounds"], [285, 374, 299, 386])
        self.assertEqual(typed["ok"]["bounds"], [211, 410, 508, 430])
        self.assertEqual(typed["cancel"]["bounds"], [514, 410, 811, 430])

    def test_confirm_spends_player_credits_and_advances_formers(self):
        before = self.points["open-base"]
        after = self.points["confirm-payment"]
        self.assertEqual(before["render"]["turns"], 7)
        self.assertEqual(after["render"]["turns"], 5)
        self.assertEqual((before["energy"]["1"], after["energy"]["1"]), (11, 1))
        self.assertEqual({i: after["energy"][i] for i in "234567"},
                         {i: before["energy"][i] for i in "234567"})
        self.assertEqual((after["project_id"], after["raw_minerals"]), (1, 11))
        self.assertEqual((self.points["close-base"]["project_id"], self.points["close-base"]["raw_minerals"]), (1, 11))
        expected = deepcopy(self.output["initial_world"])
        city, = [r for r in expected["bases"] if r["owner"] == 1]
        city["raw_minerals"] = 11
        self.assertEqual(expected, self.output["paid_world"])

    def test_rejects_an_extra_debit_or_an_out_of_panel_field(self):
        for change in ("extra-debit", "out-of-panel"):
            with self.subTest(change=change):
                output = deepcopy(self.output)
                points = {point["action"]: point for point in output["trace"]}
                if change == "extra-debit":
                    points["confirm-payment"]["energy"]["2"] -= 1
                else:
                    field = next(e for e in points["open-payment"]["locations"]["elements"] if e["id"] == "payment-value")
                    field["bounds"] = [1, 1, 20, 20]
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
