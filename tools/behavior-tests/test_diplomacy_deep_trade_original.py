"""Asset-free trade quote, eligibility, acceptance and state-change witnesses."""

from collections import Counter
import unittest

from diplomacy_deep import trade_original
from diplomacy_deep.record_checks import RecordChecks
from generate_diplomacy_deep_trade import build_suite


class TradeTests(RecordChecks, unittest.TestCase):
    adapter = trade_original
    generate = staticmethod(build_suite)
    input_hash = "17377338973ea72208a579a1a3061e602cc923edcfca51de2bae55646af5fd29"
    output_hash = "5064a2e32590b90b7483b155a721bba17cad9514492897a36daf82838b41be99"

    def test_currency_units_and_loan_ledger(self):
        self.assertEqual(Counter(c["input"]["mode"] for c in self.suite["cases"]),
                         {"energy": 638, "purchase": 576, "exchange": 426, "maps": 420, "exchange_gate": 192})
        for case in self.suite["cases"]:
            if case["input"]["mode"] in ("energy", "purchase"):
                self.assertEqual(sum(self.outputs[case["id"]]["energy"]), sum(case["input"]["energy"]))
        declined = self.outputs["loan-505-2-0-0"]
        accepted = self.outputs["loan-505-2-1-0"]
        self.assertEqual(declined["events"], [{"dialog": "ENERGYLOAN2", "numbers": [168, 3, 100]}])
        self.assertEqual(accepted["events"], declined["events"] + [{"console_refresh": 1}])
        self.assertEqual((accepted["energy"], accepted["balance"], accepted["payment"]), ([168, 337], [300, 0], [3, 0]))
        self.assertEqual((declined["energy"], declined["balance"], declined["payment"]), ([0, 505], [0, 0], [0, 0]))
        self.assertEqual(self.outputs["loan-29-2-1-0"]["returned"], 0)
        self.assertEqual(self.outputs["loan-30-2-1-0"]["returned"], 1)
        self.assertEqual(self.outputs["elig-3-6-0-0-MORGAN"]["balance"], [42, 0])
        self.assertEqual(self.outputs["elig-3-6-0-0-OTHER"]["balance"], [0, 0])

    def test_gift_vs_loan(self):
        loan = self.outputs["gift-50-4-3-1-3"]
        gift = self.outputs["gift-51-4-3-1-3"]
        self.assertEqual((loan["energy"], loan["patience"]), ([25, 50], 1))
        self.assertEqual((gift["energy"], gift["patience"]), ([76, 0], 3))
        self.assertEqual(gift["events"], [{"console_refresh": 1}, {"dialog": "ENERGYFREEBIE0", "numbers": [-1] * 3}])

    def test_posted_technology_price_and_cash_gate(self):
        for key, value in (("price-400-4-1-1-0", 2125), ("price-400-4-1-1-1", 550),
                           ("price-400-124-1-1-1", 150)):
            self.assertEqual(self.outputs[key]["events"][0]["numbers"], [value, -1, -1])
        self.assertEqual(self.outputs["cash-99-4-3-19"]["events"], [])
        self.assertEqual(self.outputs["cash-99-5-3-19"]["events"][0]["dialog"], "BUYTECHHIGH0")
        self.assertEqual(self.outputs["cash-100-4-3-19"]["events"][0]["dialog"], "BUYTECH0")
        self.assertEqual(self.outputs["offer-10-1-UNIV"]["returned"], 0)
        self.assertEqual(self.outputs["offer-10-1-OTHER"]["returned"], 1)

    def test_exchange_rank_and_first_hostility_gate(self):
        enabled = self.outputs["analysis-1-7-0"]
        self.assertEqual(enabled, {"offered": [[63, 19], [32, 19]], "wanted": [[0, 164], [-1, 0], [-1, 0], [-1, 0]]})
        self.assertEqual(self.outputs["analysis-1-7-1"], {"offered": [[-1, 0]] * 2, "wanted": [[-1, 0]] * 4})
        for tail, expected in (("17-0-2-0-0-OTHER", "continue"), ("18-0-2-0-0-OTHER", "refusal"),
                               ("18-1-2-0-0-OTHER", "continue"), ("17-0-2-0-1-OTHER", "refusal"),
                               ("17-0-2-0-1-UNIV", "continue"), ("0-0-32-0-0-UNIV", "refusal")):
            self.assertEqual(self.outputs[f"exchange-gate-{tail}"]["hostility_gate"], expected)

    def test_map_trade_updates_tile_observers(self):
        traded = self.outputs["maps-1-2-4-1"]
        self.assertEqual(traded["history"], [28, 30])
        self.assertEqual(traded["map_trade_flag"], 1)
        self.assertEqual([t["visible"] for t in traded["tiles"]], [0, 6, 6, 6, 254])
        self.assertEqual(traded["tiles"][1]["known"], [4369, 12835, 17476, 34952, 4368, 8736, 17472])
        refused = self.outputs["maps-1-2-5-1"]
        self.assertEqual((refused["history"], refused["patience"]), ([8, 16], 1))
        self.assertEqual([t["visible"] for t in refused["tiles"]], [0, 2, 4, 6, 254])

    def test_fixture_rejection(self):
        self.reject_changes("purchase", (("offered", 89), ("owners", 1), ("weights", [0]),
                                         ("high_price", 1), ("counter", True), ("rival", "MORGAN")))
        self.reject_changes("exchange", (("rows", [{}]), ("rows", [{}] * 9), ("no_trade", 0)))
        self.reject_changes("maps", (("tiles", []), ("tiles", [{"items": -1}]), ("history", [-1, 0])))
        self.reject_changes("energy", (("energy", [0, False]), ("commerce", [0]), ("balance", [0, -1]),
                                       ("choice", 2), ("counter", 5), ("seed", -1)))
        self.reject_changes("exchange_gate", (("rival", None), ("captured", 4), ("hostility", False)))
