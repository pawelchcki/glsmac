"""Check original native Preferences widget-tree evidence without Wine or assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import unittest

import compare
from protocol import ProtocolError
from ui import native_widget_tree as native, preferences_widget_tree_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'


class FixtureMemory:
    """Small in-memory image of a registered Win subtree."""

    def __init__(self):
        self.values = {}
        self.rects = {}

    def install(self, address, parent, visible, bounds, children=()):
        self.values[address + native.WIN_PARENT] = parent
        self.values[address + native.WIN_VISIBLE] = int(visible)
        self.values[address + native.WIN_CHILD_COUNT] = len(children)
        self.rects[address + native.WIN_RECT] = struct.pack('<iiii', *bounds)
        for index, child in enumerate(children):
            self.values[address + native.WIN_CHILDREN + index * 4] = child

    def word(self, address):
        return self.values[address]

    def read(self, address, size):
        return self.rects[address][:size]


class NativeWidgetReaderTests(unittest.TestCase):
    def fixture(self):
        memory = FixtureMemory()
        memory.install(0x2000, 0x1000, False, [10, 20, 110, 120], (0x3000, 0x5000))
        memory.install(0x3000, 0x2000, True, [5, 6, 55, 56], (0x4000,))
        memory.install(0x4000, 0x3000, True, [-2, 3, 8, 13])
        memory.install(0x5000, 0x2000, False, [6, 7, 16, 17])
        return memory

    @staticmethod
    def read(memory):
        return native.collect(memory, 0x2000, lambda address, _, __: ('fixture', 'dialog') if address == 0x2000 else None)

    def test_traverses_nested_and_hidden_children_in_array_order(self):
        rows = self.read(self.fixture())
        self.assertEqual([row['id'] for row in rows],
                         ['fixture', 'fixture/child-0', 'fixture/child-0/child-0', 'fixture/child-1'])
        self.assertEqual([row['parent'] for row in rows], [None, 'fixture', 'fixture/child-0', 'fixture'])
        self.assertEqual([row['registry_index'] for row in rows], [None, 0, 0, 1])
        self.assertEqual([row['local_visible'] for row in rows], [False, True, True, False])
        self.assertFalse(any(row['subtree_visible'] for row in rows))
        self.assertEqual(rows[2]['viewport_bounds'], [13, 29, 23, 39])
        self.assertEqual(set(rows[2]), contract.ENTRY_KEYS)

    def test_invalid_parent_duplicate_pointer_and_impossible_count_fail(self):
        invalid_fields = (
            (0x3000 + native.WIN_PARENT, 0x5000, 'registered parent'),
            (0x2000 + native.WIN_CHILDREN + 4, 0x3000, 'repeated original Win'),
            (0x2000 + native.WIN_CHILD_COUNT, native.WIN_CHILD_CAPACITY + 1, 'registry capacity'),
        )
        for address, value, error in invalid_fields:
            with self.subTest(error=error):
                memory = self.fixture()
                memory.values[address] = value
                with self.assertRaisesRegex(ProtocolError, error):
                    self.read(memory)


class PreferencesWidgetEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = compare.read_json(DIRECTORY / 'cases/preferences-widget-tree.json')
        cls.path = DIRECTORY / 'observations/smacx-gog-2.0-preferences-widget-tree.json'
        cls.record = compare.read_json(cls.path)
        cls.output, = compare.validate_observations(cls.record, suite).values()

    def test_frozen_original_repeat_and_modal_lifecycle(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'eb1befb6ee7707ec2197894721f62fb9a2fceabf4926f21323df58986758bbb7')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        points = self.output['trace']
        self.assertEqual([point['modal_state'] for point in points], [0, 1, 0, 1, 0])
        self.assertEqual([len(point['widgets']) for point in points], [35] * 5)
        self.assertEqual([sum(row['subtree_visible'] for row in point['widgets']) for point in points],
                         [0, 28, 0, 28, 0])
        self.assertEqual([sum(row['local_visible'] for row in point['widgets']) for point in points],
                         [19, 28, 27, 28, 27])
        self.assertEqual([len(point['painted_button_bounds']) for point in points], [0, 14, 0, 14, 0])
        self.assertEqual(points[1]['widgets'], points[3]['widgets'])
        self.assertEqual(points[2]['widgets'], points[4]['widgets'])

    def test_registered_hidden_lists_and_nested_scroll_arrows_have_bounds(self):
        point = self.output['trace'][1]
        rows = {row['id']: row for row in point['widgets']}
        self.assertEqual(rows[contract.ROOT]['local_bounds'], [162, 150, 940, 540])
        self.assertEqual(rows['audio-visual-checkbox-list']['viewport_bounds'], [418, 160, 875, 441])
        self.assertTrue(rows['audio-visual-checkbox-list']['local_visible'])
        self.assertEqual(rows['basic-checkbox-list']['viewport_bounds'], [418, 160, 875, 536])
        self.assertFalse(rows['basic-checkbox-list']['local_visible'])
        self.assertFalse(rows['more']['subtree_visible'])
        self.assertEqual(point['painted_button_bounds']['audio-visual-tab'], [195, 248, 409, 268])
        left, right = (rows[f'main-slider-{side}'] for side in ('left', 'right'))
        self.assertEqual([left['parent'], right['parent']], ['main-slider', 'main-slider'])
        self.assertEqual([left['registry_index'], right['registry_index']], [1, 0])
        self.assertEqual(left['local_bounds'], [0, 0, 20, 20])
        self.assertEqual(left['viewport_bounds'], [544, 438, 564, 458])
        self.assertEqual(right['local_bounds'], [308, 0, 328, 20])
        self.assertEqual(right['viewport_bounds'], [852, 438, 872, 458])

    def test_visibility_missing_children_and_fabricated_paint_are_rejected(self):
        output = deepcopy(self.output)
        output['trace'][2]['widgets'][2]['subtree_visible'] = True
        with self.assertRaisesRegex(ProtocolError, 'visibility disagrees'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['widgets'].pop()
        with self.assertRaisesRegex(ProtocolError, 'missing registered controls'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['painted_button_bounds']['ok'][0] += 1
        with self.assertRaisesRegex(ProtocolError, 'painted button disagrees'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
