from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
BASE_NAMES = 'SHOW BASE NAMES.'


class ClassicMapPreferencesTests(unittest.TestCase):
    def setUp(self):
        self.cases = read_json(UI / 'cases/classic-map-preferences.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-map-preferences.json')
        self.output, = validate_observations(self.record, self.cases).values()
        self.trace = {step['action']['id']: step['locations'] for step in self.output['trace']}

    def test_original_classic_prefix_and_case_identity(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_map_preferences.v1')
        before, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        case, = self.cases['cases']
        self.assertEqual(self.output['prefix'], before['output'])
        self.assertEqual(case['input']['landing_prefix'], before['id'])
        self.assertEqual([step['action'] for step in self.output['trace']],
                         [{'id': 'initial'}, *case['input']['actions']])
        for view in self.trace.values():
            self.assertEqual(view['space'], 'viewport-pixels-top-left')
            self.assertEqual(view['size'], case['input']['viewport'])

    def test_original_warning_pages_have_all_seventeen_rows_and_switch_locations(self):
        opened = self.trace['warning-open']
        more = self.trace['warning-more']
        self.assertEqual(self.trace['warning-back'], opened)
        self.assertEqual((opened['view'], more['view']), ('warning-1', 'warning-2'))
        self.assertEqual((len(opened['rows']), len(more['rows'])), (13, 4))
        self.assertEqual(len({row['label'] for row in opened['rows'] + more['rows']}), 17)
        self.assertEqual([row['label'] for row in more['rows']],
                         ['STOP FOR STARVATION.', 'STOP FOR MINERAL SHORTAGES.',
                          'STOP FOR ENERGY SHORTAGES.', 'STOP FOR RANDOM EVENTS.'])
        self.assertTrue(all(row['checked'] for row in more['rows']))
        self.assertEqual(opened['page_switch'], {'MORE': {'painted_bounds': [418, 510, 632, 530], 'highlighted': False}})
        self.assertEqual(more['page_switch'], {'BACK': {'painted_bounds': [418, 510, 632, 530], 'highlighted': False}})
        self.assertEqual(opened['frame'], [185, 150, 885, 540])
        self.assertEqual(opened['controls'], more['controls'])

    def test_map_tab_tracks_other_rows_and_the_actual_checkbox_paint(self):
        expected = {'map-options': True, 'draft-off': False, 'reopen': True,
                    'draft-off-again': False, 'reopen-off': False, 'draft-on': True}
        other_rows = [row for row in self.trace['map-options']['rows'] if row['label'] != BASE_NAMES]
        for name, answer in expected.items():
            point = self.trace[name]
            self.assertEqual(point['view'], 'map')
            self.assertEqual(point['page_switch'], {})
            self.assertEqual(len(point['rows']), 8)
            self.assertEqual(len(point['controls']), 10)
            self.assertTrue(point['controls']['MAP PREFERENCES']['highlighted'])
            self.assertEqual([row for row in point['rows'] if row['label'] != BASE_NAMES], other_rows)
            option, = [row for row in point['rows'] if row['label'] == BASE_NAMES]
            self.assertEqual(option['checked'], answer)
            self.assertEqual(option['label_bounds'], [442, 263, 570, 275])
            self.assertEqual(option['checkbox_bounds'], [418, 259, 436, 277] if answer else [419, 260, 435, 276])

    def test_cancel_keeps_label_and_commit_changes_original_map_paint(self):
        initial = self.trace['initial']
        self.assertEqual(initial['base_label'], {'label': "GAIA'S LANDING", 'bounds': [0, 0, 81, 11],
                                                 'space': 'initial-base-label-origin-top-left'})
        self.assertEqual(self.trace['cancel'], initial)
        self.assertEqual(self.trace['commit-off'], {**initial, 'base_label': None})
        self.assertEqual(self.trace['commit-on'], initial)


if __name__ == '__main__':
    unittest.main()
