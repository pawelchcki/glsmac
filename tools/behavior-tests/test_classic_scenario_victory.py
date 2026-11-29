from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicScenarioVictoryTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-scenario-victory.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-scenario-victory.json')
        self.case, = self.suite['cases']
        self.out = validate_observations(self.record, self.suite)[self.case['id']]
        self.points = {item['action']['id']: item['locations'] for item in self.out['trace']}

    def dialog(self, point):
        return self.points[point]['dialog']

    def test_pinned_repeats_and_exact_independent_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_scenario_victory.v1')
        self.assertEqual([row['action'] for row in self.out['trace']], self.case['input']['actions'])
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.out['prefix'], prefix['output'])
        self.assertEqual(len(self.points), 38)
        for step, row in self.points.items():
            self.assertEqual((row['space'], row['size']), ('viewport-pixels-top-left', [1024, 768]))
            if row['view'] in ('victory', 'parameters'):
                self.assertEqual(row['campaign_year']['label'], 'MISSION YEAR 2101', step)

    def test_all_victory_controls_and_actual_cancel_commit_restore(self):
        baseline = self.dialog('victory')
        self.assertEqual(baseline, self.dialog('reopen'))
        self.assertEqual(baseline, self.dialog('restored'))
        self.assertEqual(baseline['title']['label'], 'SCENARIO VICTORY CONDITIONS')
        self.assertEqual([row['index'] for row in baseline['rows']], list(range(13)))
        for row in baseline['rows']:
            left, top, right, bottom = row['checkbox']['bounds']
            self.assertLess(right, row['label']['bounds'][0])
            self.assertTrue(198 <= left < right <= 220 and 187 <= top < bottom <= 471)
            self.assertFalse(row['checked'])
        for step, selected in [('draft-tech', [10]), ('draft-score', [10, 12]),
                               ('draft-project', [3]), ('draft-tech2', [3, 10]), ('persist', [3, 10]),
                               ('restore-project', [10]), ('restore-tech', [])]:
            self.assertEqual([row['index'] for row in self.dialog(step)['rows'] if row['checked']], selected)

    def test_complete_parameter_fields_and_original_objective_count(self):
        baseline = self.dialog('parameters')
        self.assertEqual(baseline, self.dialog('reopen-parameters'))
        self.assertEqual(baseline, self.dialog('restored-parameters'))
        self.assertEqual(baseline['title']['label'], 'SCENARIO PARAMETERS')
        self.assertEqual([item['entry'].get('value') for item in baseline['rows']],
                         [9999, 9999, 0, 0, 2100, 2600, None])
        for row in baseline['rows']:
            self.assertLessEqual(row['label']['bounds'][2], row['entry']['bounds'][0])
            self.assertIsNotNone(row['entry']['selection'])
        for step, value in [('draft-count', 123), ('draft-count2', 234), ('persist-parameters', 234), ('restore-count', 9999)]:
            current = self.dialog(step)
            self.assertEqual(current['rows'][0]['entry']['value'], value)
            self.assertEqual(current['rows'][1:], baseline['rows'][1:])
            self.assertEqual(current['rows'][0]['entry']['selection'] is not None, step == 'persist-parameters')


if __name__ == '__main__':
    unittest.main()
