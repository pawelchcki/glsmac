"""Check the original Ascent partial payment and the same-base turn limit."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry
from test_transcendence_projects import CASES as VOICE_CASES, RECORD as VOICE_RECORD, balance


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/transcendence-partial-payment.json"
RECORD = UI / "observations/smacx-gog-2.0-transcendence-partial-payment.json"


class TranscendencePartialPaymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.case, = read_json(CASES)["cases"]
        output, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = output["trace"]
        cls.partial = {point["id"]: point for point in cls.trace}
        cls.geometry = list(walk_geometry(output, ("rectangle",)))

    def test_original_repeat_and_reproduced_voice_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual((reference["kind"], reference["executable_sha256"], reference["contract"]),
                         ("original-executable", EXECUTABLE_SHA256, self.case["algorithm"]))
        self.assertEqual(list(self.partial), self.case["input"]["checkpoints"])
        short = validate_observations(read_json(VOICE_RECORD), read_json(VOICE_CASES))["original-transcendence-shortfall"]
        self.assertEqual(self.trace[:24], short["trace"][:24])
        self.assertTrue(all(len(point["world"]["players"]) == 7 for point in self.trace))

    def test_original_field_and_refusal_locations_are_indexed(self):
        for checkpoint, value in (("ascent-payment-default", [284, 370, 324, 390]),
                                  ("ascent-second-payment-refused", [181, 404, 841, 424])):
            with self.subTest(checkpoint=checkpoint):
                self.assertTrue(any(observed == checkpoint and space == VIEWPORT_SPACE and bounds == value
                                    for _, _, _, observed, space, bounds in self.geometry))

    def test_partial_amount_caps_on_confirmation_and_preserves_the_unpaid_project(self):
        default = self.partial["ascent-payment-default"]
        typed = self.partial["ascent-payment-edited"]
        paid = self.partial["ascent-partly-paid"]
        self.assertEqual(default["paint"]["range"], [0, 12466])
        self.assertEqual((default["paint"]["value"], typed["paint"]["value"]), (12466, 13000))
        self.assertEqual((balance(default), balance(typed), balance(paid)), (12466, 12466, 0))
        self.assertEqual([point["world"]["bases"][0]["raw_minerals"] for point in (default, typed, paid)], [1, 1, 390])
        self.assertEqual(paid["world"]["bases"][0]["project_id"], -102)
        selection, = (row for row in default["paint"]["elements"] if row["id"] == "input-selection")
        self.assertTrue(selection["selected"])
        self.assertEqual(selection["bounds"], [284, 370, 324, 390])
        self.assertNotIn("input-selection", {row["id"] for row in typed["paint"]["elements"]})

    def test_original_rejects_a_second_payment_after_requoting(self):
        paid = self.partial["ascent-partly-paid"]
        remaining = self.partial["ascent-remaining-quote"]
        refused = self.partial["ascent-second-payment-refused"]
        restored = self.partial["ascent-restored-after-refusal"]
        self.assertEqual((remaining["paint"]["price"], remaining["paint"]["treasury"]), (9680, 0))
        self.assertIn('ONLY ONE "HURRY" PAYMENT PER TURN', refused["paint"]["message"]["label"])
        self.assertEqual(refused["paint"]["ok"]["bounds"], [181, 404, 841, 424])
        self.assertEqual((balance(restored), restored["world"], restored["diplomacy"]),
                         (0, paid["world"], paid["diplomacy"]))
