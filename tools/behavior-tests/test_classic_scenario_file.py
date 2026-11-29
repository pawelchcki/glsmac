from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicScenarioFileTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-scenario-file.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-scenario-file.json')
        self.case, = self.suite['cases']
        self.out = validate_observations(self.record, self.suite)[self.case['id']]
        self.points = {item['action']['id']: item for item in self.out['trace']}

    def view(self, point):
        return self.points[point]['locations']

    def dialog(self, point):
        return self.view(point)['dialog']

    def test_repeated_original_and_independent_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_scenario_file.v1')
        self.assertEqual([row['action'] for row in self.out['trace']], self.case['input']['actions'])
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.out['prefix'], prefix['output'])
        self.assertEqual(len(self.points), 47)
        for row in self.points.values():
            self.assertEqual((row['locations']['space'], row['locations']['size']),
                             ('viewport-pixels-top-left', [1024, 768]))

    def test_actual_save_selection_typing_and_private_file_creation(self):
        save = self.dialog('save-open')
        self.assertEqual(save, self.dialog('save-open-again'))
        self.assertEqual(save['title']['label'], 'SAVE')
        self.assertEqual(save['frame'], [354, 154, 670, 546])
        self.assertEqual([entry['name'] for entry in save['entries']], ['..', 'ALPHA CENTAURI SCENARIOS'])
        self.assertEqual([entry['name'] for entry in save['entries'] if entry['selected']], ['..'])
        self.assertIsNotNone(save['filename']['selection'])
        typed = self.dialog('save-name')['filename']
        self.assertEqual(typed, self.dialog('save-name-again')['filename'])
        self.assertEqual(typed['name'], 'TRCSTUDY.SC')
        self.assertIsNone(typed['selection'])
        self.assertEqual(self.points['cancel-save']['action']['file'], 'absent')
        self.assertEqual(self.points['confirm-save']['file_profile'],
                         {'format': 'classic-original-scenario', 'version': 86})

    def test_load_cancel_preserves_live_settings_and_ok_restores_both_saved_values(self):
        load = self.dialog('load-open')
        self.assertEqual(load, self.dialog('load-open-again'))
        self.assertEqual(load['title']['label'], 'LOAD')
        self.assertEqual([entry['name'] for entry in load['entries']],
                         ['..', 'ALPHA CENTAURI SCENARIOS', 'TRCSTUDY.SC'])
        self.assertEqual([entry['name'] for entry in load['entries'] if entry['selected']], ['TRCSTUDY.SC'])
        self.assertEqual(load['filename']['name'], 'TRCSTUDY.SC')
        self.assertEqual(self.dialog('canceled-victory'), self.dialog('initial-victory'))
        self.assertEqual(self.dialog('canceled-count'), self.dialog('initial-count'))
        self.assertEqual(self.dialog('loaded-victory'), self.dialog('before-reset-flag'))
        self.assertEqual(self.dialog('loaded-count'), self.dialog('before-reset-count'))
        self.assertEqual([row['index'] for row in self.dialog('loaded-victory')['rows'] if row['checked']], [10])
        self.assertEqual(self.dialog('loaded-count')['rows'][0]['entry']['value'], 234)
        self.assertEqual(self.points['cancel-load']['file_profile'], self.points['confirm-load']['file_profile'])
        self.assertEqual(self.view('confirm-load')['selected_unit']['label'], 'SCOUT PATROL')
        self.assertEqual(self.view('confirm-load')['campaign_year']['label'], 'MISSION YEAR 2101')
        before = self.view('confirm-save')['editor']['side_buttons']
        after = self.view('confirm-load')['editor_toolbar']['side_buttons']
        self.assertIsNotNone(before['terrain'])
        self.assertIsNone(after['terrain'])
        self.assertEqual((after['map'], after['information']), (before['map'], before['information']))


if __name__ == '__main__':
    unittest.main()
