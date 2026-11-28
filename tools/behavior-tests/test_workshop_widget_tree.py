"""Validate original Workshop widget positions without Wine or original assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import workshop_widget_tree_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'


class WorkshopWidgetEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = compare.read_json(DIRECTORY / 'cases/design-workshop-widget-tree.json')
        cls.path = DIRECTORY / 'observations/smacx-gog-2.0-design-workshop-widget-tree.json'
        cls.record = compare.read_json(cls.path)
        cls.output, = compare.validate_observations(cls.record, suite).values()

    def test_frozen_original_registry_is_retained_across_modal_lifecycle(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'dc119822341482b5d00568646ad47054e128470f777eabc6b03f32bd83c7fc9a')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        points = self.output['trace']
        self.assertEqual([point['modal_state'] for point in points], [0, 1, 0, 1, 0])
        self.assertEqual([len(point['widgets']) for point in points], [10] * 5)
        self.assertEqual([sum(row['subtree_visible'] for row in point['widgets']) for point in points], [0, 8, 0, 8, 0])
        self.assertEqual(points[0]['widgets'], points[2]['widgets'])
        self.assertEqual(points[1]['widgets'], points[3]['widgets'])
        self.assertEqual(points[0]['widgets'], points[4]['widgets'])

    def test_hidden_ordinal_children_and_painted_buttons_get_distinct_evidence(self):
        point = self.output['trace'][1]
        root, *children = point['widgets']
        self.assertEqual(root['viewport_bounds'], [216, 168, 839, 555])
        self.assertEqual(root['child_count'], 9)
        self.assertEqual([child['registry_index'] for child in children], list(range(9)))
        for index, viewport in ((5, [567, 489, 672, 509]), (7, [351, 489, 456, 509])):
            hidden = children[index]
            self.assertEqual(hidden['id'], f'workshop/child-{index}')
            self.assertEqual(hidden['parent'], 'workshop')
            self.assertEqual(hidden['kind'], 'flat-button')
            self.assertFalse(hidden['local_visible'])
            self.assertEqual(hidden['viewport_bounds'], viewport)
            self.assertNotIn(hidden['id'], point['painted_button_bounds'])
        self.assertEqual(len(point['painted_button_bounds']), 7)
        self.assertEqual(point['painted_button_bounds']['done'], [243, 515, 348, 535])
        self.assertEqual(point['painted_button_bounds']['apply'], [243, 489, 348, 509])

    def test_rejects_omitted_hidden_child_wrong_geometry_and_wrong_paint(self):
        output = deepcopy(self.output)
        output['trace'][0]['widgets'].pop(6)
        with self.assertRaisesRegex(ProtocolError, 'registry order or membership'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['widgets'][6]['viewport_bounds'][2] += 1
        with self.assertRaisesRegex(ProtocolError, 'viewport translation'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][3]['painted_button_bounds']['cancel'][1] += 1
        with self.assertRaisesRegex(ProtocolError, 'painted button differs'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
