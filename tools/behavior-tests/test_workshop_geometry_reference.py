"""Original Workshop rectangle evidence and coordinate-space validation."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import workshop_geometry_contract as geometry


DIRECTORY = Path(__file__).parent / 'ui'


class WorkshopGeometryReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = compare.read_json(DIRECTORY / 'cases/design-workshop-geometry.json')
        cls.path = DIRECTORY / 'observations/smacx-gog-2.0-design-workshop-geometry.json'
        cls.record = compare.read_json(cls.path)
        outputs = compare.validate_observations(cls.record, suite)
        cls.output, = outputs.values()

    def test_geometry_binds_actual_open_close_and_reopen(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'bdfe7a143b733bb054ecd1c2579ab6411f3f7f340535d7a1fed8907ec8631645')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], geometry.ALGORITHM)
        geometry.validate_output(self.output)
        points = {point['action']: point for point in self.output['trace']}
        for action in ('initial', 'close', 'close-again'):
            self.assertIsNone(points[action]['window'])
            self.assertEqual(points[action]['controls'], {})
        for action in ('open', 'select-stock-formers', 'reopen'):
            with self.subTest(action=action):
                window, controls = (points[action][key] for key in ('window', 'controls'))
                self.assertEqual(window, {'client_bounds': [216, 168, 839, 555],
                                          'local_surface': [0, 0, 623, 387]})
                self.assertEqual(len(controls), 13)
                self.assertEqual(controls['weapon-slot']['client_bounds'], [246, 269, 345, 354])
                self.assertEqual(controls['weapon-slot']['painted_bounds'], [243, 266, 348, 357])
                self.assertEqual(controls['apply']['painted_bounds'], [243, 489, 348, 509])
                self.assertEqual(controls['cancel']['painted_bounds'], [675, 515, 780, 535])

    def test_incomplete_shifted_and_retained_hidden_geometry_is_rejected(self):
        output = deepcopy(self.output)
        del output['trace'][1]['controls']['retire']
        with self.assertRaisesRegex(ProtocolError, 'missing declared geometry'):
            geometry.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['controls']['armor']['painted_bounds'][0] += 1
        with self.assertRaisesRegex(ProtocolError, 'painted Workshop bounds disagree'):
            geometry.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][3]['window'] = output['trace'][1]['window']
        with self.assertRaisesRegex(ProtocolError, 'Closed Workshop'):
            geometry.validate_output(output)


if __name__ == '__main__':
    unittest.main()
