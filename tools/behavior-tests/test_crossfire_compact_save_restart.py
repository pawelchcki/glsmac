"""Verify compact original Save and Load state and measured filenames."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-compact-save-restart.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-compact-save-restart.json'


class CrossfireCompactSaveRestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        cls.case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point['id']: point for point in cls.output['trace']}

    def test_two_pinned_original_runs_and_same_seven_player_world(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_compact_save_restart.v1')
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual(len(self.trace), 17)
        self.assertEqual([player['id'] for player in self.output['world']['players']], list(range(1, 8)))
        self.assertEqual((len(self.output['world']['bases']), len(self.output['world']['units'])), (7, 7))
        self.assertEqual(self.output['quit_exit_status'], 1)

    def test_measured_original_save_and_load_selectors(self):
        name = self.case['input']['filename']
        self.assertEqual(self.output['save_filename'], name)
        initial = self.trace['save-open']['save']
        typed = self.trace['save-typed']['save']
        selected = self.trace['load-open']['load']
        self.assertEqual(initial['file_entries'], typed['file_entries'])
        self.assertEqual([item['label'] for item in initial['file_entries']], ['..', 'AUTO'])
        self.assertEqual(initial['field']['bounds'], [250, 294, 550, 314])
        self.assertTrue(initial['title_clipped'])
        self.assertEqual(typed['field']['text'], {'label': name, 'bounds': [255, 300, 353, 309]})
        self.assertEqual(selected['frame'], [249, 199, 569, 580])
        self.assertEqual(selected['title'], {'label': 'LOAD', 'bounds': [392, 211, 425, 222]})
        self.assertEqual(selected['selected_file'], {
            'label': name, 'bounds': [256, 278, 561, 294],
            'glyph_bounds': [282, 282, 380, 291], 'selected': True,
        })
        for view in (typed, selected):
            self.assertEqual([view['controls'][key]['label'] for key in ('ok', 'cancel')], ['OK', 'CANCEL'])

    def test_cold_original_load_retains_hidden_names_and_restores_the_saved_world(self):
        summary = self.trace['load-summary']['summary']
        self.assertEqual([summary[key]['label'] for key in ('difficulty', 'leader', 'year')], [
            'DIFFICULTY LEVEL: CITIZEN', 'LADY DEIRDRE OF THE GAIANS', 'MISSION YEAR 2101',
        ])
        self.assertEqual(summary['frame'], [163, 181, 636, 418])
        self.assertEqual(summary['portrait']['bounds'], [168, 213, 299, 370])
        self.assertEqual(summary['information_panel']['bounds'], [304, 213, 632, 256])
        self.assertEqual([summary['controls'][role]['label'] for role in ('ok', 'cancel')], ['OK', 'CANCEL'])
        self.assertEqual(self.trace['cold-title']['load_game']['bounds'], [557, 339, 665, 351])
        for phase in ('names-applied-off', 'save-written', 'quit-default', 'quit-selected', 'cold-title',
                      'loaded-map', 'loaded-game-preferences', 'loaded-map-preferences', 'closed-map'):
            self.assertEqual(self.trace[phase]['committed'], {'pause_at_end': False, 'show_base_names': False})
        for phase in ('loaded-map', 'closed-map'):
            self.assertIsNone(self.trace[phase]['map']['base_label'])
            self.assertIsNone(self.trace[phase]['map']['production_label'])
        checkbox, = [row for row in self.trace['loaded-map-preferences']['panel']['rows']
                     if row['label'] == 'SHOW BASE NAMES.']
        self.assertFalse(checkbox['checked'])
