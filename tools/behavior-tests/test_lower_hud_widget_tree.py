"""Check lower HUD reference registration and paint without Wine or game assets."""

from collections import Counter
from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import lower_hud_widget_tree_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'


class LowerHudWidgetTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = compare.read_json(DIRECTORY / 'cases/lower-hud-widget-tree.json')
        cls.path = DIRECTORY / 'observations/smacx-gog-2.0-lower-hud-widget-tree.json'
        cls.record = compare.read_json(cls.path)
        cls.output, = compare.validate_observations(cls.record, suite).values()
        cls.layout = {node['id']: node for node in cls.output['widgets']}

    def test_frozen_complete_registry_keeps_nested_and_offscreen_entries(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '18e27363bc7220150c7a3850339cd295a3766e18c0657d0ab24b0ecbeb793bf9')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        self.assertEqual(self.layout['lower-hud']['kind'], 'main-interface')
        self.assertEqual(self.layout['lower-hud']['parent'], None)
        self.assertEqual(self.layout['lower-hud']['viewport_bounds'], [0, 511, 1024, 768])
        kinds = Counter(node['kind'] for node in self.output['widgets'])
        self.assertEqual(sum(kinds.values()), 97)
        self.assertEqual(kinds['flat-button'], 86)
        offscreen = {node['id']: node['viewport_bounds'] for node in self.output['widgets']
                     if node['viewport_bounds'][3] > 768}
        self.assertEqual(offscreen, {'lower-hud/child-36': [886, 868, 1024, 1024],
                                     'lower-hud/child-36/child-0': [896, 985, 1017, 1003],
                                     'lower-hud/child-56': [0, 854, 139, 1022]})
        for point in self.output['trace']:
            self.assertEqual(len(point['registry_order']), 97)
            self.assertEqual(len(point['locally_visible']), 10)
            self.assertEqual(len(point['subtree_visible']), 8)
            self.assertTrue(offscreen.keys().isdisjoint(point['subtree_visible']))

    def test_map_swap_uses_persistent_sibling_rectangles_and_changed_registry_order(self):
        initial, detail, restored = self.output['trace']
        direct = lambda p: [name for name in p['registry_order'] if self.layout[name]['parent'] == 'lower-hud']
        self.assertEqual([len(direct(point)) for point in (initial, detail, restored)], [92] * 3)
        self.assertEqual([direct(point)[0] for point in (initial, detail, restored)],
                         ['world-map', 'detail-map', 'world-map'])
        self.assertEqual(direct(detail)[:3], ['detail-map', 'detail-map-control', 'world-map'])
        self.assertEqual(direct(restored)[:3], ['world-map', 'world-map-control', 'detail-map'])
        self.assertEqual(initial['surface_paint'], restored['surface_paint'])
        self.assertNotEqual(initial['registry_order'], restored['registry_order'])
        for surface in ('world-map', 'detail-map'):
            self.assertEqual(self.layout[surface]['parent'], 'lower-hud')
            self.assertEqual(self.layout[surface]['local_bounds'], [780, 88, 1019, 207])
            self.assertEqual(self.layout[surface]['viewport_bounds'], [780, 599, 1019, 718])
        self.assertEqual(initial['surface_paint'], {'id': 'world-map', 'measurement': 'viewport-frame-pixels',
                                                    'bounds': [827, 679, 965, 716]})
        self.assertEqual(detail['surface_paint'], {'id': 'detail-map', 'measurement': 'grid-line-pixels',
                                                   'bounds': [780, 599, 1019, 718]})
        self.assertEqual(initial['painted_controls'], detail['painted_controls'])
        self.assertEqual(detail['painted_controls'], restored['painted_controls'])
        self.assertEqual(detail['painted_controls']['detail-map-control'], [960, 725, 1014, 757])
        self.assertEqual(detail['turn_complete_paint'], {'text': 'TURN COMPLETE', 'bounds': [783, 572, 1016, 595]})
        self.assertNotIn('turn-complete', self.layout)

    def test_rejects_missing_registry_entry_reversed_view_visibility_and_fabricated_paint(self):
        output = deepcopy(self.output)
        output['trace'][1]['registry_order'].remove('lower-hud/child-36')
        with self.assertRaisesRegex(ProtocolError, 'registry membership'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][2]['subtree_visible'].append('detail-map')
        with self.assertRaisesRegex(ProtocolError, 'native visibility'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['surface_paint']['bounds'][1] += 1
        with self.assertRaisesRegex(ProtocolError, 'grid paint'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][2]['painted_controls']['menu'][2] -= 1
        with self.assertRaisesRegex(ProtocolError, 'rendered button'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
