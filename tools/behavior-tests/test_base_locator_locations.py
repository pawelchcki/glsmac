from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name('ui')


class BaseLocatorLocationsTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/base-locator-locations.json')
        self.record = read_json(UI / 'observations/smacx-gog-2.0-base-locator-locations.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {point['action']['id']: point for point in self.output['trace']}

    def test_complete_original_route_and_world_identity(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], 'ui.base_locator_locations.v1')
        self.assertEqual(self.record['reference']['executable_sha256'], EXECUTABLE_SHA256)
        case, = self.suite['cases']
        self.assertEqual(self.output['space'], 'viewport-pixels-top-left')
        self.assertEqual(self.output['size'], case['input']['viewport'])
        self.assertEqual([point['action'] for point in self.trace.values()],
                         [{'id': 'initial'}, *case['input']['actions']])
        world = self.output['world']
        self.assertEqual(world['turn'], 1)
        self.assertEqual([row['id'] for row in world['players']], list(range(1, 8)))
        for kind in ('units', 'bases'):
            self.assertEqual(sorted(record['owner'] for record in world[kind]), list(range(1, 8)))
        owner, = [base for base in world['bases'] if base['owner'] == 1]
        self.assertEqual((owner['x'], owner['y']), (19, 67))
        for point in self.trace.values():
            self.assertEqual(point['base'], self.trace['initial']['base'])
            self.assertEqual(point['base']['tile'], [owner['x'], owner['y']])
            self.assertEqual(point['camera']['zoom_factor'], 0)
            self.assertEqual(point['modal_flag'], int(point['view'] == 'locator'))

    def test_all_locator_buttons_and_single_original_row_measured(self):
        control_bounds = {
            'sort-name': [151, 324, 266, 344], 'sort-size': [272, 324, 387, 344],
            'sort-distance': [393, 324, 508, 344], 'zoom': [514, 324, 629, 344],
            'ok': [635, 324, 750, 344], 'cancel': [756, 324, 871, 344],
        }
        for name, point in self.trace.items():
            if point['view'] != 'locator':
                continue
            self.assertEqual(point['paint']['title'], {'text': 'SELECT BASE TO FIND', 'bounds': [433, 266, 586, 276]})
            self.assertEqual({key: value['bounds'] for key, value in point['paint']['buttons'].items()}, control_bounds)
            row, = point['paint']['rows']
            self.assertEqual(row['bounds'], [151, 293, 871, 309])
            self.assertTrue(row['selected'])
            self.assertEqual(row['name'], {'text': "GAIA'S LANDING", 'bounds': [158, 295, 258, 308]})
            expected = 'DISTANCE: 0, SIZE: 1' if name == 'sort-size' else 'DISTANCE: 0'
            self.assertEqual(row['range_label']['text'], expected)
        for step in self.trace.values():
            action = step['action']
            if 'control' not in action:
                continue
            x, y = action['click']
            left, top, right, bottom = control_bounds[action['control']]
            self.assertTrue(left <= x < right and top <= y < bottom)

    def test_zoom_cancel_and_ok_have_distinct_window_and_camera_results(self):
        initial_camera = self.trace['initial']['camera']
        away_camera = self.trace['pan']['camera']
        self.assertEqual(initial_camera['target_tile_xy'], [19, 67])
        self.assertEqual(away_camera['target_tile_xy'], [29, 57])
        self.assertEqual([self.trace[point]['camera'] for point in ('zoom', 'city-closed', 'ok')], [initial_camera] * 3)
        for point in ('open', 'sort-size', 'sort-distance', 'sort-name', 'pan-again', 'open-for-cancel', 'cancel', 'open-for-ok'):
            self.assertEqual(self.trace[point]['camera'], away_camera)
        city = self.trace['zoom']
        self.assertEqual(city['view'], 'city')
        self.assertEqual(city['paint']['base_title'], "GAIA'S LANDING")
        self.assertTrue(city['city_widgets'][0]['subtree_visible'])
        self.assertGreaterEqual(len(city['paint']['elements']), 30)
        for name in ('city-closed', 'cancel', 'ok'):
            self.assertEqual(self.trace[name]['view'], 'map')
            self.assertNotIn('city_widgets', self.trace[name])
        self.assertEqual(self.trace['ok']['paint']['base_glyph_bounds'], self.trace['initial']['paint']['base_glyph_bounds'])
        self.assertIsNone(self.trace['cancel']['paint']['base_glyph_bounds'])


if __name__ == '__main__':
    unittest.main()
