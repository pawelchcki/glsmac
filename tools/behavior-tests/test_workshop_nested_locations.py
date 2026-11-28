"""Original painted bounds for the nested Workshop and its persistent strips."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import workshop_nested_locations_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'


class WorkshopNestedLocationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = 'design-workshop-nested-locations'
        cases = compare.read_json(DIRECTORY / 'cases' / f'{name}.json')
        cls.path = DIRECTORY / 'observations' / f'smacx-gog-2.0-{name}.json'
        cls.record = compare.read_json(cls.path)
        cls.output, = compare.validate_observations(cls.record, cases).values()

    def test_original_viewport_and_nested_control_lifetimes(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'e06711e60d53cee4a689a903c4523ed3cbf7b703608843743c2a2fc37f0b5498')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        initial, workshop, nested, returned, closed = self.output['trace']
        self.assertEqual([len(point['weapon_picker']) for point in self.output['trace']], [0, 0, 20, 0, 0])
        for point in (initial, closed):
            self.assertEqual((point['roster'], point['presets']), ([], []))
        for point in (workshop, nested, returned):
            self.assertEqual([cell['bounds'] for cell in point['roster']],
                             [cell['bounds'] for cell in workshop['roster']])
            self.assertEqual(point['presets'], workshop['presets'])
        self.assertEqual(workshop['roster'][0]['bounds'], [27, 706, 97, 756])
        self.assertEqual(workshop['roster'][-1]['bounds'], [675, 706, 745, 756])
        self.assertEqual(workshop['presets'][0]['bounds'], [786, 598, 898, 619])
        self.assertEqual(workshop['presets'][-1]['bounds'], [901, 736, 1013, 757])

    def test_picker_retains_clipped_frame_and_glyph_geometry(self):
        _, _, nested, _, _ = self.output['trace']
        cells = nested['weapon_picker']
        self.assertEqual(cells[0]['bounds'], [243, 172, 348, 263])
        self.assertEqual([cell['bounds'][3] for cell in cells if cell['row'] == 3], [545, 544, 544, 544, 545])
        labels = [(cell['row'], cell['column'], cell['glyph_bounds']) for cell in cells if cell['glyph_bounds']]
        self.assertEqual(labels, [(0, 0, [255, 176, 336, 183]), (3, 2, [467, 458, 557, 465]),
                                  (3, 3, [577, 458, 659, 476])])
        self.assertEqual([(cell['row'], cell['column']) for cell in cells if cell['highlighted']], [(0, 0)])

    def test_missing_cell_retained_modal_and_out_of_bounds_glyph_are_rejected(self):
        output = deepcopy(self.output)
        output['trace'][2]['weapon_picker'].pop()
        with self.assertRaisesRegex(ProtocolError, 'Incomplete or reordered'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][3]['weapon_picker'] = output['trace'][2]['weapon_picker']
        with self.assertRaisesRegex(ProtocolError, 'outside its modal'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][2]['weapon_picker'][0]['glyph_bounds'][1] = 1
        with self.assertRaisesRegex(ProtocolError, 'glyph extent'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
