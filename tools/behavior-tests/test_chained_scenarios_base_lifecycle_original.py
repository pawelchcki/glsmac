"""Asset-free checks on the persistent base lifecycle recording."""

from hashlib import sha256
from pathlib import Path
import unittest

from chained_scenarios import base_lifecycle_original as adapter
from compare import read_json, validate_observations
from generate_chained_scenarios_base_lifecycle import suite
from protocol import ProtocolError


ROOT = Path(__file__).resolve().parent
STEPS = ("tile_nutrients", "tile_minerals", "tile_energy", "satellites", "worked_land",
         "nutrients", "minerals", "specialists", "stockpile_entry", "stockpile_exit",
         "psych", "growth", "happiness", "plunder_quote", "captured")


class BaseLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/chained-scenarios-base-lifecycle.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-chained-scenarios-base-lifecycle.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def checkpoints(self, case):
        return {s["step"]: s for s in self.outputs["life-" + case]["checkpoints"]}

    def test_generated_inputs_and_adapter_provenance(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(len(self.outputs), 768)
        self.assertEqual(self.record["reference"]["adapter_sha256"], sha256(Path(adapter.__file__).read_bytes()).hexdigest())
        for case in self.suite["cases"]:
            adapter.validate_case(case)
        case = self.suite["cases"][0]
        for field, value in (("stockpile", 1), ("population", False), ("seed", -1),
                             ("land", "unknown"), ("background", "sea"), ("surplus", 42)):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, input={**case["input"], field: value}))

    def test_checkpoint_order_and_base_identity(self):
        for case_id, out in self.outputs.items():
            with self.subTest(case=case_id):
                chain = out["checkpoints"]
                self.assertEqual(tuple(c["step"] for c in chain), STEPS)
                by = {c["step"]: c for c in chain}
                before, after = by["plunder_quote"], by["captured"]
                self.assertEqual((before["owner"], after["owner"]), (2, 1))
                self.assertEqual(before["position"], [12, 8])
                self.assertEqual(after["position"], before["position"])
                self.assertEqual(before["population"], by["growth"]["population"])
                self.assertEqual(by["stockpile_entry"]["mineral_surplus"], by["minerals"]["surplus"])
                self.assertEqual(after["captor_credits"] - before["captor_credits"], before["credits"])
                self.assertEqual(before["defender_credits"] - after["defender_credits"], before["credits"])

    def test_terrain_and_satellites_change_starvation_and_capture_spoils(self):
        def outcomes(case):
            d = self.checkpoints(case)
            return (d["tile_nutrients"]["units"], d["satellites"]["orbital_intake"][0],
                    d["nutrients"]["food_surplus"], d["growth"]["population"],
                    d["plunder_quote"]["credits"], d["captured"]["captor_credits"])
        self.assertEqual(outcomes("0-arid-arid-5-110"), (0, 3, -1, 2, 249, 272))
        self.assertEqual(outcomes("0-arid-farm-5-110"), (3, 3, 2, 3, 373, 396))
        self.assertEqual(outcomes("0-arid-farm-0-110"), (3, 0, -1, 2, 249, 272))

    def test_growth_and_happiness_transitions(self):
        growth = self.checkpoints("1-rainy-arid-0-000")
        self.assertEqual(growth["growth"]["events"][0]["event"], "growth_recalculation")
        age = growth["happiness"]
        self.assertEqual((age["population"], age["talents"], age["drones"], age["golden_age"],
                          age["popups"]), (4, 3, 0, True, ["GOLDENAGE"]))
        riot = self.checkpoints("0-rainy-arid-0-000")["happiness"]
        self.assertEqual((riot["population"], riot["talents"], riot["drones"], riot["riot_handler"],
                          riot["drone_riot"]), (3, 0, 3, True, True))

    def test_stockpile_and_capture_controls(self):
        probe = self.checkpoints("2-rainy-borehole-5-111")
        ordinary = self.checkpoints("2-rainy-borehole-5-101")
        military = self.checkpoints("2-rainy-borehole-5-110")
        self.assertEqual((probe["stockpile_entry"]["economy"], probe["stockpile_exit"]["economy"],
                          ordinary["stockpile_exit"]["economy"]), (9, 15, 9))
        self.assertEqual(probe["worked_land"]["jobs"], [1, 1])
        self.assertEqual(probe["captured"]["facilities"], [7, 8, 29])
        self.assertEqual(military["captured"]["facilities"], [29])
        self.assertEqual((probe["captured"]["population"], military["captured"]["population"]), (5, 4))
