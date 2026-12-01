"""Verify original compact preference readback after Quit and starting a new game."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-preferences-restart.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-preferences-restart.json'


class CrossfirePreferencesRestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        case, = cases['cases']
        cls.spec = case['input']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point['id']: point for point in cls.output['trace']}

    def test_two_pinned_original_sessions_and_seven_player_opening(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_preferences_restart.v1')
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        world = self.output['world']
        self.assertEqual([player['id'] for player in world['players']], list(range(1, 8)))
        self.assertEqual((len(world['bases']), len(world['units'])), (7, 7))
        ids = [step['id'] for step in self.spec['before_quit']]
        ids.extend(['quit-default', 'quit-selected', 'cold-title'])
        ids.extend(step['id'] for step in self.spec['after_restart'])
        self.assertEqual(list(self.trace), ids)

    def test_quit_focus_and_old_process_exit(self):
        default = self.trace['quit-default']['quit']
        selected = self.trace['quit-selected']['quit']
        for scene, index in ((default, 0), (selected, 1)):
            self.assertEqual(scene['question'], {'label': 'DO YOU REALLY WANT TO QUIT?',
                                                'bounds': [358, 125, 508, 139]})
            self.assertEqual([n for n, row in enumerate(scene['rows']) if row['selected']], [index])
            self.assertEqual([row['label'] for row in scene['rows']], ['OOPS, NO, WAIT!', 'YES, THAT’S AN ORDER MISTER!'])
            self.assertEqual(scene['ok']['label'], 'OK')
        self.assertEqual(self.output['quit_exit_status'], 1)
        self.assertTrue(self.trace['cold-title']['start_game']['selected'])

    def test_original_cold_title_and_new_game_have_distinct_native_state(self):
        names_on = {'initial-map', 'game-preferences', 'map-preferences', 'names-draft-off',
                    'new-game-map', 'new-game-preferences', 'new-game-map-preferences', 'closed-map'}
        for phase, step in self.trace.items():
            self.assertEqual(step['committed'], {'pause_at_end': False, 'show_base_names': phase in names_on})
        self.assertIsNone(self.trace['names-applied-off']['map']['base_label'])
        self.assertIsNone(self.trace['names-applied-off']['map']['production_label'])
        initial = self.trace['initial-map']['map']
        for phase in ('new-game-map', 'closed-map'):
            rebuilt = self.trace[phase]['map']
            self.assertEqual(rebuilt['base_label'], initial['base_label'])
            self.assertEqual(rebuilt['production_label'], initial['production_label'])
        for phase, expected in (('names-draft-off', False), ('new-game-map-preferences', True)):
            row, = (row for row in self.trace[phase]['panel']['rows'] if row['label'] == 'SHOW BASE NAMES.')
            self.assertIs(row['checked'], expected)
