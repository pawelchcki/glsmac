"""Validate the recorded original map GUI registry without Wine or game assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import map_widget_tree_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'
OBSERVATIONS = DIRECTORY / 'observations'


def read_trace(name):
    path = OBSERVATIONS / f'smacx-gog-2.0-{name}.json'
    suite = compare.read_json(DIRECTORY / 'cases' / f'{name}.json')
    record = compare.read_json(path)
    output, = compare.validate_observations(record, suite).values()
    return path, record, output


class MapWidgetTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.record, cls.output = read_trace('map-widget-tree')
        cls.layout = {node['id']: node for node in cls.output['widgets']}

    def test_frozen_record_retains_complete_registry_and_stable_named_roots(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '8b4eccaf52c1b9eaa6fc8a0808b3c628c9ed6d7861ce47e784c21629dee0d5ee')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        points = self.output['trace']
        self.assertEqual([len(point['registry_order']) for point in points], [81, 81, 81, 81, 81, 92, 90])
        self.assertEqual([len(point['subtree_visible']) for point in points], [2, 30, 2, 9, 2, 7, 2])
        self.assertEqual([point['modal_state'] for point in points], [0, 1, 0, 1, 0, 1, 0])
        self.assertEqual(self.layout['map']['viewport_bounds'], [0, 0, 1024, 555])
        self.assertEqual(self.layout['map']['kind'], 'map-main-window')
        for name in contract.KNOWN_WINDOWS:
            self.assertEqual(self.layout[name]['parent'], 'map')

    def test_map_order_changes_and_report_registrations_are_added_and_removed(self):
        points = self.output['trace']
        direct = [[name for name in point['registry_order'] if self.layout[name]['parent'] == 'map'] for point in points]
        self.assertEqual([len(children) for children in direct], [10] * 7)
        self.assertEqual([children.index('workshop') for children in direct], [5, 5, 5, 0, 1, 2, 2])
        self.assertEqual([children.index('base-operations') for children in direct], [3, 3, 3, 4, 4, 0, 1])
        self.assertEqual(self.layout['map/child-1']['viewport_bounds'], [160, 485, 864, 541])
        self.assertIn('map/child-1', points[0]['subtree_visible'])
        self.assertNotIn('map/child-1', points[3]['subtree_visible'])
        self.assertIn('map/child-1', points[4]['subtree_visible'])
        before, opened, closed = (set(point['registry_order']) for point in points[4:])
        self.assertEqual(len(opened - before), 11)
        self.assertTrue(all(name.startswith('base-operations/') for name in opened - before))
        self.assertEqual(opened - closed, {'base-operations/child-7', 'base-operations/child-8'})
        self.assertEqual(len(closed - before), 9)
        self.assertEqual(self.layout['base-operations']['viewport_bounds'], [164, 3, 892, 556])
        self.assertEqual(points[5]['render_checks']['screen-label'],
                         {'text': 'GAIAN BASE OPERATIONS', 'bounds': [427, 13, 596, 24]})

    def test_open_dialog_registry_projection_agrees_with_independent_observations(self):
        for name, case, index in (('preferences', 'preferences-widget-tree', 1),
                                  ('workshop', 'design-workshop-widget-tree', 3)):
            with self.subTest(dialog=name):
                _, _, standalone = read_trace(case)
                expected = standalone['trace'][1]
                point = self.output['trace'][index]

                def qualify(identity):
                    return identity if identity == name or identity.startswith(f'{name}/') else f'{name}/{identity}'

                actual = [identity for identity in point['registry_order']
                          if identity == name or identity.startswith(f'{name}/')]
                self.assertEqual(actual, [qualify(node['id']) for node in expected['widgets']])
                for node in expected['widgets']:
                    entry = self.layout[qualify(node['id'])]
                    self.assertEqual(entry['local_bounds'], node['local_bounds'])
                    self.assertEqual(entry['viewport_bounds'], node['viewport_bounds'])
                    self.assertEqual(entry['kind'], node['kind'])
                    expected_parent = qualify(node['parent']) if node['parent'] else 'map'
                    self.assertEqual(entry['parent'], expected_parent)
                    self.assertEqual(entry['id'] in point['subtree_visible'], node['subtree_visible'])
                self.assertEqual(point['render_checks'], {qualify(identity): rect
                                                          for identity, rect in expected['painted_button_bounds'].items()})

    def test_rejects_missing_registration_bad_translation_and_fake_native_visibility(self):
        output = deepcopy(self.output)
        output['trace'][5]['registry_order'].remove('base-operations/child-8')
        with self.assertRaisesRegex(ProtocolError, 'checkpoint registration membership'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['widgets'][0]['local_bounds'][3] -= 1
        with self.assertRaisesRegex(ProtocolError, 'native parent translation'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][0]['subtree_visible'].append('base-operations')
        with self.assertRaisesRegex(ProtocolError, 'ancestry or modal visibility'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
