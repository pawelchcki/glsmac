from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicMapRockinessTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(UI / 'cases/classic-map-rockiness.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-map-rockiness.json')
        case, = suite['cases']
        self.out = validate_observations(self.record, suite)[case['id']]
        self.points = {step['action']['id']: step for step in self.out['trace']}
        self.assertEqual([step['action'] for step in self.out['trace']], case['input']['actions'])

    def test_repeated_pinned_original_and_authored_map(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_map_rockiness.v1')
        self.assertRegex(self.record['reference']['map_sha256'], '^[0-9a-f]{64}$')
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.out['prefix'], prefix['output'])
        self.assertEqual(len(self.points), 37)
        for row in self.points.values():
            self.assertEqual((row['locations']['space'], row['locations']['size']),
                             ('viewport-pixels-top-left', [1024, 768]))

    def test_load_and_complete_rockiness_tool_geometry(self):
        default = self.points['load-list']['locations']['dialog']
        focus = self.points['load-selected']['locations']['dialog']
        self.assertEqual(default['initial_focus']['glyph']['label'], 'PLANET.MP')
        self.assertEqual(default['target']['glyph']['label'], 'TRCLOC.MP')
        self.assertEqual([row['name'] for row in focus['entries'] if row['selected']], ['TRCLOC.MP'])
        tool = self.points['rocky-tool']['locations']['tool']
        self.assertEqual(tool['tool']['label'], 'EDITING: ROCKINESS')
        self.assertEqual([(item['row'], item['column']) for item in tool['tools']],
                         [(row, column) for row in range(5) for column in range(5)])
        for item in tool['tools']:
            left, top, right, bottom = item['paint']
            self.assertTrue(269 <= left < right <= 489 and 583 <= top < bottom <= 678)

    def test_place_remove_and_observed_undo_redo_tile_readbacks(self):
        points = ('target', 'after-place', 'after-undo', 'after-redo', 'after-remove')
        tiles = [self.points[point]['locations']['tile'] for point in points]
        self.assertEqual([value['conditions']['label'] for value in tiles],
                         ['FLAT & ARID', 'ROLLING & ARID', 'ROLLING & ARID', 'ROLLING & ARID', 'FLAT & ARID'])
        self.assertEqual([tile['position'] for tile in tiles], ['selected-map-tile'] * len(tiles))
        self.assertEqual([tile['elevation'] for tile in tiles], ['same-displayed-elevation'] * len(tiles))
        self.assertEqual(tiles[0], tiles[-1])
        self.assertEqual(tiles[1], tiles[2])
        self.assertEqual(tiles[1], tiles[3])

    def test_original_exports_change_exactly_one_selected_rockiness_field_and_restore_it(self):
        rolling = self.points['save-rolling-ok']['rockiness']
        flat = self.points['save-flat-ok']['rockiness']
        self.assertEqual(rolling['map'], {'version': 5, 'width': 80, 'height': 80, 'tiles': 3200, 'bytes': 143667})
        self.assertEqual(flat['map'], rolling['map'])
        self.assertEqual(rolling['changed_tiles'], 1)
        self.assertEqual(rolling['changed_selection'], [{'tile': 'selected-map-tile', 'before': 0, 'after': 1}])
        self.assertEqual(flat['changed_tiles'], 0)
        self.assertEqual(flat['changed_selection'], [])


if __name__ == '__main__':
    unittest.main()
