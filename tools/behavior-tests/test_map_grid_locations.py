from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name('ui')


def measured_points(item, visible_region, hidden_region):
    left, top, right, bottom = visible_region
    hidden_left, hidden_top, hidden_right, hidden_bottom = hidden_region
    points = set()
    previous_y = top - 1
    for y, spans in item['row_spans']:
        if not previous_y < y < bottom or not spans:
            raise AssertionError('grid spans must use ascending nonempty rows')
        previous_right = left - 1
        for start, end in spans:
            if not previous_right < start < end <= right:
                raise AssertionError('grid spans must be in range and separated')
            for x in range(start, end):
                if hidden_left <= x < hidden_right and hidden_top <= y < hidden_bottom:
                    raise AssertionError('grid span includes the excluded moving Scout')
                points.add((x, y))
            previous_right = end
        previous_y = y
    return points


class MapGridLocationsTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/map-grid-locations.json')
        self.record = read_json(UI / 'observations/smacx-gog-2.0-map-grid-locations.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {point['action']['id']: point for point in self.output['trace']}

    def test_original_route_covers_map_and_base_grid_control_rows(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], 'ui.map_grid_locations.v1')
        self.assertEqual(self.record['reference']['executable_sha256'], EXECUTABLE_SHA256)
        case, = self.suite['cases']
        inputs = case['input']
        self.assertEqual(self.output['size'], inputs['viewport'])
        self.assertEqual(self.output['space'], 'viewport-pixels-top-left')
        self.assertEqual([point['action'] for point in self.trace.values()], [{'id': 'baseline'}, *inputs['actions']])
        menu = self.trace['map-cascade']
        self.assertEqual(menu['menu']['headers'][3]['label'], 'MAP')
        self.assertEqual(menu['menu']['child']['parent_index'], 3)
        self.assertEqual([(row['label'].replace('_', ' '), row['bounds'], row['right_glyph_bounds'])
                          for row in menu['grid_controls']],
                         [('TOGGLE MAP GRID', [140, 201, 453, 221], [399, 205, 440, 217]),
                          ('TOGGLE BASE GRID', [140, 221, 453, 241], [358, 225, 438, 237])])

    def test_original_camera_and_all_player_world_stay_at_initial_state(self):
        world = self.output['world']
        self.assertEqual(world['turn'], 1)
        self.assertEqual([row['id'] for row in world['players']], list(range(1, 8)))
        for label in ('bases', 'units'):
            self.assertEqual(sorted(row['owner'] for row in world[label]), list(range(1, 8)))
        camera = self.trace['baseline']['camera']
        self.assertEqual(camera['zoom_factor'], 0)
        self.assertEqual(camera['target_tile_xy'], [19, 67])
        self.assertEqual(camera['top_left_tile_xy'], [8, 54])
        for point in self.trace.values():
            if 'camera' in point:
                self.assertEqual(point['camera'], camera)

    def test_every_measured_pixel_in_each_overlay_is_represented_by_its_spans(self):
        cases = {
            'baseline': (0, 0), 'menu-closed': (0, 0), 'map-grid-only': (1820, 0),
            'both-grids': (1820, 477), 'base-grid-only': (473, 473), 'grids-restored': (0, 0),
        }
        visible = self.output['map_paint_region']
        hidden = self.output['scout_animation_region']
        self.assertEqual(visible, [0, 0, 1024, 510])
        self.assertEqual(hidden, [490, 260, 522, 312])
        for mode, counts in cases.items():
            paint = self.trace[mode]['paint']
            layers = {}
            for layer, count in zip(('changed', 'red'), counts, strict=True):
                observed = paint[layer]
                points = measured_points(observed, visible, hidden)
                self.assertEqual(observed['pixel_count'], count)
                self.assertEqual(len(points), count)
                expected_bounds = None
                if points:
                    xs, ys = zip(*points, strict=True)
                    expected_bounds = [min(xs), min(ys), max(xs) + 1, max(ys) + 1]
                self.assertEqual(observed['bounds'], expected_bounds)
                layers[layer] = points
            self.assertTrue(layers['red'].issubset(layers['changed']))

    def test_base_grid_layers_over_the_map_grid_and_both_toggle_off(self):
        normal = self.trace['map-grid-only']['paint']
        combined = self.trace['both-grids']['paint']
        base = self.trace['base-grid-only']['paint']
        self.assertEqual(normal['changed']['bounds'], [338, 216, 720, 384])
        self.assertEqual(combined['changed']['bounds'], normal['changed']['bounds'])
        self.assertEqual(combined['red']['bounds'], [338, 216, 720, 336])
        self.assertEqual(base['changed'], base['red'])
        self.assertEqual(base['red']['bounds'], combined['red']['bounds'])
        self.assertEqual(self.trace['grids-restored']['paint'], self.trace['baseline']['paint'])


if __name__ == '__main__':
    unittest.main()
