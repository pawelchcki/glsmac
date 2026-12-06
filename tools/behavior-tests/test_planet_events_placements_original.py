"""Asset-free checks for the placement cases in the stack/sensor suite."""

from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from generate_planet_events_placements import cases
from planet_events.placements import validate
from protocol import ProtocolError, canonical

ROOT = Path(__file__).parent


class PlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/planet-events-stacks.json")
        cls.inputs = [c for c in cls.suite["cases"] if c["input"]["operation"] == "placement"]
        record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-stacks.json")
        cls.observed = validate_observations(record, cls.suite)

    def test_generator_and_validation(self):
        self.assertEqual(self.inputs, cases())
        values = [validate(c["input"]) for c in self.inputs]
        self.assertEqual(Counter(d["mode"] for d in values), {"availability": 760, "site": 516})
        self.assertEqual(len(values), len(set(map(canonical, values))))
        for mode, field, invalid in (("availability", "action", 19), ("availability", "owner", 0),
                                     ("availability", "known", True), ("site", "items", 1),
                                     ("site", "sensor", []), ("site", "tile_owner", 0)):
            d = next(v for v in values if v["mode"] == mode)
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                validate(d | {field: invalid})

    def test_action_and_medium(self):
        for case_id, land, sea in (("sensor-land0-sea1-known1", True, False),
                                   ("bunker-land-2-sea-1-known3", False, True),
                                   ("raise-weather3-rule0", True, True),
                                   ("raise-weather3-rule1", False, False),
                                   ("aquifer-weather3-rule1", True, True)):
            self.assertEqual(self.observed["placement-" + case_id], {"land_available": land, "sea_available": sea})

    def test_real_sensor_spacing_and_terraform_selections(self):
        for pos, permitted in (("none", True), ("adjacent", False), ("two_away", False), ("far", True)):
            o = self.observed[f"placement-survey-own1-ring-1-{pos}-rain0-rock0"]
            self.assertEqual(o, {"former_choice_code": 4, "good_sensor": permitted})
        self.assertEqual(self.observed["placement-site-band1-items0-known0"]["former_choice_code"], 0)
        self.assertEqual(self.observed["placement-site-band1-items0-known1"]["former_choice_code"], 20)


if __name__ == "__main__":
    unittest.main()
