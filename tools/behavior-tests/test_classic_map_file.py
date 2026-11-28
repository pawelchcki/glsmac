from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicMapFileTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-map-file.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-map-file.json')
        case, = self.suite['cases']
        self.out = validate_observations(self.record, self.suite)[case['id']]
        self.trace = {step['action']['id']: step for step in self.out['trace']}
        self.assertEqual([step['action'] for step in self.out['trace']], case['input']['actions'])

    def view(self, step):
        return self.trace[step]['locations']

    def test_repeat_pinned_source_and_independent_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_map_file.v1')
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.out['prefix'], prefix['output'])
        self.assertEqual(len(self.trace), 23)
        for step in self.trace.values():
            self.assertEqual(step['locations']['space'], 'viewport-pixels-top-left')
            self.assertEqual(step['locations']['size'], [1024, 768])

    def test_windows_save_dialog_controls_and_canceled_filename(self):
        initial = self.view('save-map')['dialog']
        draft = self.view('save-draft')['dialog']
        self.assertEqual(initial, self.view('save-map2')['dialog'])
        self.assertEqual(initial['frame'], [3, 29, 423, 268])
        self.assertEqual(set(initial['controls']), {'directory', 'list', 'filename', 'filter'})
        self.assertEqual(len(initial['toolbar']), 5)
        self.assertEqual([entry['name'] for entry in initial['entries']],
                         ['PLANET.MP', 'PLANETX.MP', 'XPLANET.MP', 'XPLANETX.MP'])
        self.assertEqual(initial['filename']['label'], 'UNTITLED.MP')
        self.assertIsNotNone(initial['selection'])
        self.assertEqual(draft['filename']['label'], 'TRCLOC.MP')
        self.assertIsNone(draft['selection'])
        self.assertEqual(self.trace['save-cancel']['private_file_profiles'], {})
        self.assertEqual(self.view('save-cancel')['editor']['unit']['label'], 'SCOUT PATROL')

    def test_game_load_list_and_confirm_clears_rendered_unit_panes(self):
        selector = self.view('load-map')['dialog']
        self.assertEqual(selector, self.view('load-map2')['dialog'])
        self.assertEqual(selector['frame'], [354, 154, 670, 546])
        self.assertEqual([item['name'] for item in selector['entries'] if item['selected']], ['TRCLOC.MP'])
        self.assertEqual(len(selector['entries']), 6)
        self.assertEqual(selector['filename']['label'], 'TRCLOC.MP')
        before = self.view('load-cancel')['editor']
        after = self.view('load-ok')['editor']
        self.assertEqual(before['unit']['label'], 'SCOUT PATROL')
        self.assertNotIn('unit', after)
        for element in ('unit_pane', 'stack_pane', 'mission_year'):
            self.assertEqual(before[element], after[element])
        self.assertEqual(after['mission_year']['label'], 'MISSION YEAR 2101')

    def test_actual_private_map_outputs_and_bounded_resave(self):
        first = self.trace['save-ok']['private_file_profiles']['TRCLOC.MP']
        self.assertEqual(first, {'version': 5, 'width': 80, 'height': 80, 'tiles': 3200, 'bytes': 143667})
        self.assertEqual(self.trace['load-ok']['private_file_profiles'], {'TRCLOC.MP': first})
        self.assertEqual(self.trace['resave-ok']['private_file_profiles'], {'TRCLOC.MP': first, 'TRCLOC2.MP': first})
        self.assertFalse(self.out['exact_resave'])
        self.assertTrue(self.out['same_first_four_tile_bytes'])


if __name__ == '__main__':
    unittest.main()
