"""Check Social Engineering widget and paint evidence without Wine or game assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import social_widget_tree_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'
OBSERVATIONS = DIRECTORY / 'observations'


def read_trace(name):
    path = OBSERVATIONS / f'smacx-gog-2.0-{name}.json'
    suite = compare.read_json(DIRECTORY / 'cases' / f'{name}.json')
    record = compare.read_json(path)
    return path, record, list(compare.validate_observations(record, suite).values())


class SocialWidgetTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.record, outputs = read_trace('social-engineering-widget-tree')
        cls.output, = outputs

    def test_native_dialog_registry_and_draft_selection_restore_after_cancel(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '7e18a6e519571ee5275cba870cd6b9a9a9b93a4c4c87013b53ddaffa349bf675')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        initial, opened, preview, canceled, reopened = self.output['trace']
        self.assertEqual([len(point['widgets']) for point in self.output['trace']], [1, 19, 19, 1, 19])
        self.assertEqual([point['map_registry_index'] for point in self.output['trace']], [2, 0, 0, 1, 0])
        self.assertEqual([sum(row['subtree_visible'] for row in point['widgets']) for point in self.output['trace']],
                         [0, 19, 19, 0, 19])
        self.assertEqual(initial['widgets'][0]['viewport_bounds'], [111, 201, 944, 555])
        self.assertEqual(opened['widgets'][1]['id'], 'ok')
        self.assertEqual(preview['widgets'][1]['id'], 'police-state')
        self.assertEqual(opened['widgets'], reopened['widgets'])
        self.assertEqual([point['draft']['models'][0] for point in (opened, preview, reopened)], [0, 1, 0])
        self.assertEqual([point['selected_policies'][0] for point in (opened, preview, reopened)],
                         ['frontier', 'police-state', 'frontier'])
        self.assertIsNone(canceled['paint'])
        self.assertIsNone(canceled['draft'])
        for point in (opened, preview, reopened):
            self.assertEqual(len(point['paint']['buttons']), 18)
            self.assertEqual(point['paint']['buttons']['police-state']['bounds'], [288, 230, 434, 250])
        self.assertEqual([point['paint']['buttons']['police-state']['highlighted'] for point in (opened, preview, reopened)],
                         [False, True, False])

    def test_allocation_registry_separates_retained_locks_and_temporary_arrows(self):
        points = self.output['trace']
        self.assertEqual([point['allocation_owner_entry_count'] for point in points], [97, 103, 103, 97, 103])
        self.assertEqual([len(point['allocation_widgets']) for point in points], [3, 9, 9, 3, 9])
        for point in points:
            self.assertTrue(point['allocation_owner']['subtree_visible'])
            for row in point['allocation_widgets']:
                self.assertEqual(row['parent'], 'lower-hud')
                self.assertEqual(row['subtree_visible'], point['action'] in contract.OPEN)
        open_ = points[1]
        native = {row['id']: row for row in open_['allocation_widgets']}
        self.assertEqual(native['economy-lock']['viewport_bounds'], [14, 739, 38, 753])
        self.assertEqual(native['economy-lock']['registry_index'], 2)
        self.assertEqual(native['economy-increase']['viewport_bounds'], [236, 709, 256, 729])
        self.assertEqual(native['economy-increase']['registry_index'], 7)
        self.assertEqual({row['id']: row['registry_index'] for row in points[3]['allocation_widgets']},
                         {'labs-lock': 7, 'psych-lock': 8, 'economy-lock': 9})
        paint = open_['paint']['allocation']
        self.assertEqual([paint[name]['caption']['text'] for name in contract.ALLOCATIONS],
                         ['ECONOMY 50%', 'PSYCH 0%', 'LABS 50%'])
        self.assertEqual([paint[name]['bar_fill'] for name in contract.ALLOCATIONS],
                         [[38, 739, 148, 753], None, [540, 739, 650, 753]])
        self.assertEqual(open_['paint']['caption'], {'text': 'SOCIAL ENGINEERING', 'bounds': [435, 586, 586, 596]})

    def test_draft_agrees_with_standalone_original_politics_case(self):
        _, _, recorded = read_trace('social-engineering-politics')
        _, funded = recorded
        independently = [funded['checkpoints'][index]['draft'] for index in (0, 1, 2, 5, 6)]
        self.assertEqual([point['draft'] for point in self.output['trace']], independently)

    def test_incomplete_registry_wrong_selection_and_fabricated_allocation_paint_fail(self):
        output = deepcopy(self.output)
        output['trace'][3]['allocation_widgets'].pop()
        with self.assertRaisesRegex(ProtocolError, 'registered controls are incomplete'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][2]['paint']['buttons']['police-state']['highlighted'] = False
        with self.assertRaisesRegex(ProtocolError, 'painted selection differs'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['paint']['allocation']['labs']['increase'][2] -= 1
        with self.assertRaisesRegex(ProtocolError, 'allocation paint differs'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
