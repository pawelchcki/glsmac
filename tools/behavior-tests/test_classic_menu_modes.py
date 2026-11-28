from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
HEADERS = ('game', 'hq', 'network', 'map', 'action', 'terraform', 'scenario', 'edit-map', 'help')


class ClassicMenuModesTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-menu-modes.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-menu-modes.json')
        self.outputs = validate_observations(self.record, self.suite)
        self.detailed, self.switch = ({step['action']['id']: step['locations'] for step in output['trace']}
                                      for output in self.outputs.values())

    def test_pinned_classic_landing_repeats_and_case_inputs(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_menu_modes.v1')
        prior, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        for case in self.suite['cases']:
            output = self.outputs[case['id']]
            self.assertEqual(output['prefix'], prior['output'])
            self.assertEqual(case['input']['landing_prefix'], prior['id'])
            self.assertEqual([step['action'] for step in output['trace']], case['input']['actions'])
            self.assertTrue(all(step['locations']['size'] == case['input']['viewport'] and
                                step['locations']['space'] == 'viewport-pixels-top-left' for step in output['trace']))
        self.assertEqual((len(self.detailed), len(self.switch)), (12, 3))

    def test_every_detailed_category_and_visible_row_location(self):
        for index, header in enumerate(HEADERS):
            point = self.detailed[f'detailed-{header}']
            self.assertEqual([item['label'] for item in point['headers']],
                             [name.replace('-', ' ').upper() for name in HEADERS])
            self.assertEqual([item['index'] for item in point['headers'] if item['active']], [index])
            child = point['child']
            self.assertEqual(child['parent_index'], index)
            rows = child['rows']
            self.assertGreater(len(rows), 0)
            self.assertEqual([row['index'] for row in rows], list(range(len(rows))))
            left, top, right, bottom = child['bounds']
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
            for ix, row in enumerate(rows):
                self.assertEqual(row['bounds'], [left, top + ix * 20, right, top + (ix + 1) * 20])
                if 'label' in row:
                    self.assertIsNotNone(row['glyph_bounds'])
        self.assertEqual(len(self.detailed['detailed-map']['child']['rows']), 24)
        self.assertIsNone(self.detailed['hide-child']['child'])
        closed = self.detailed['close-root']
        self.assertEqual(closed['view'], 'map')
        first = self.outputs[self.suite['cases'][0]['id']]['prefix']['trace'][-1]['locations']
        self.assertEqual({key: value for key, value in closed.items() if key != 'view'}, first)

    def test_actual_game_command_shows_measured_simple_menu_announcement(self):
        self.assertEqual(self.switch['root-detailed'], self.detailed['root-detailed'])
        self.assertEqual(self.switch['detailed-game'], self.detailed['detailed-game'])
        row = self.switch['detailed-game']['child']['rows'][0]
        self.assertEqual(row['label'], 'SWITCH TO SIMPLE MENUS')
        self.assertEqual(row['bounds'], [140, 362, 421, 382])
        note = self.switch['switch-simple']
        self.assertEqual(note['title'], {'label': 'SIMPLE MENUS', 'bounds': [459, 266, 565, 276]})
        self.assertEqual(note['prompt']['label'], 'SWITCHING TO SIMPLIFIED MENUS FOR MAP, ACTION, AND TERRAFORM.')
        self.assertEqual(note['frame'], [205, 259, 819, 316])
        self.assertEqual(note['ok']['bounds'], [211, 322, 811, 342])
        self.assertEqual(len(note['backdrop_menu']['headers']), 9)
        self.assertIsNone(note['backdrop_menu']['child'])


if __name__ == '__main__':
    unittest.main()
