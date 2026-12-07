"""Asset-free checks for the Classic worked-land to base-capture recording."""

from pathlib import Path
import unittest
from unittest.mock import Mock, call

from classic_smac_chained import lifecycle_original as lifecycle
from compare import read_json, validate_observations
from test_chained_scenarios_base_lifecycle_original import STEPS


ROOT = Path(__file__).resolve().parent


class ClassicLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(ROOT / "cases/classic-smac-chain-lifecycle.json")
        record = read_json(ROOT / "observations/smac-gog-classic-chain-lifecycle.json")
        cls.inputs = suite["cases"][0]["input"]
        cls.outputs = validate_observations(record, suite)

    def test_facilities_end_before_final_mineral_surplus(self):
        rt = Mock()
        lifecycle.fixture(rt, {**self.inputs, "aerospace_complex": True})
        expected_masks = ((1 << 7) | (1 << 8) | (1 << 29), 1 << 1, 1 << 1)
        for slot, mask in enumerate(expected_masks):
            address = lifecycle.BASE + slot * lifecycle.BASE_STRIDE + lifecycle.FACILITIES
            writes = [c for c in rt.write.call_args_list if c.args[0] == address]
            self.assertEqual(writes, [call(address, mask.to_bytes(8, "little"))])
        rt.read.side_effect = lambda _address, size: bytes(size)
        lifecycle.holdings(rt)
        address = lifecycle.BASE + lifecycle.FACILITIES
        self.assertEqual([c for c in rt.read.call_args_list if c.args[0] == address], [call(address, 8)])

    def test_population_minerals_and_plunder_persist_through_capture(self):
        self.assertEqual(len(self.outputs), 768)
        for case_id, output in self.outputs.items():
            with self.subTest(case=case_id):
                chain = output["checkpoints"]
                self.assertEqual(tuple(step["step"] for step in chain), STEPS)
                by = {entry["step"]: entry for entry in chain}
                self.assertEqual(by["stockpile_entry"]["mineral_surplus"], by["minerals"]["surplus"])
                self.assertEqual(by["growth"]["population"], by["happiness"]["population"])
                before, after = by["plunder_quote"], by["captured"]
                self.assertEqual(before["population"], by["growth"]["population"])
                self.assertEqual(before["position"], after["position"])
                self.assertEqual(after["position"], [12, 8])
                self.assertEqual((before["owner"], after["owner"]), (2, 1))
                self.assertEqual(after["captor_credits"] - before["captor_credits"], before["credits"])
                self.assertEqual(before["defender_credits"] - after["defender_credits"], before["credits"])
                self.assertEqual((after["defender_bases"], after["captor_bases"]), (1, 2))

    def test_worked_farm_and_orbitals_propagate_to_capture_price(self):
        def outcomes(case_id):
            by = {s["step"]: s for s in self.outputs[case_id]["checkpoints"]}
            return (by["tile_nutrients"]["units"], by["satellites"]["orbital_intake"][0],
                    by["nutrients"]["food_surplus"], by["growth"]["population"],
                    by["plunder_quote"]["credits"], by["captured"]["captor_credits"])

        self.assertEqual(outcomes("life-0-arid-arid-5-110"), (0, 3, -1, 2, 249, 272))
        self.assertEqual(outcomes("life-0-arid-farm-5-110"), (3, 3, 2, 3, 373, 396))
        self.assertEqual(outcomes("life-0-arid-farm-0-110"), (3, 0, -1, 2, 249, 272))

    def test_stockpile_and_capture_each_change_their_own_checkpoint(self):
        probe = self.outputs["life-2-rainy-borehole-5-111"]["checkpoints"]
        military = self.outputs["life-2-rainy-borehole-5-110"]["checkpoints"]
        unqueued = self.outputs["life-2-rainy-borehole-5-101"]["checkpoints"]
        self.assertEqual(probe[:-1], military[:-1])
        self.assertEqual(probe[:9], unqueued[:9])
        self.assertEqual((probe[8]["economy"], probe[9]["economy"], unqueued[9]["economy"]), (9, 15, 9))
        self.assertEqual((probe[-1]["facilities"], military[-1]["facilities"]), ([7, 8, 29], [29]))
        self.assertEqual((probe[-1]["population"], military[-1]["population"]), (5, 4))
