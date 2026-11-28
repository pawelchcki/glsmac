from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicFirstTurnWarningTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-first-turn-warning.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-first-turn-warning.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {step['action']['id']: step['locations'] for step in self.output['trace']}

    def test_two_fresh_classic_run_observations_match_prior_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_first_turn_warning.v1')
        case, = self.suite['cases']
        old, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.output['prefix'], old['output'])
        self.assertEqual(case['input']['landing_prefix'], old['id'])
        self.assertEqual([step['action'] for step in self.output['trace']],
                         [{'id': 'initial'}, *case['input']['actions']])

    def test_warning_choices_and_default_focus_are_measured(self):
        first = self.trace['warning-open']
        self.assertEqual(first, self.trace['warning-reopen'])
        self.assertEqual(first['title'], {'label': 'OPERATIONS DIRECTOR', 'bounds': [428, 266, 592, 276]})
        self.assertEqual([line['bounds'] for line in first['prompt']], [[273, 293, 749, 308], [273, 313, 393, 325]])
        self.assertEqual(first['choices']['cancel']['bounds'], [272, 340, 749, 360])
        self.assertEqual(first['choices']['yes']['bounds'], [272, 362, 749, 382])
        self.assertEqual(first['ok']['bounds'], [272, 392, 749, 412])
        self.assertTrue(first['choices']['cancel']['selected'])
        self.assertFalse(first['choices']['yes']['selected'])
        second = self.trace['warning-choose-yes']
        self.assertFalse(second['choices']['cancel']['selected'])
        self.assertTrue(second['choices']['yes']['selected'])
        self.assertEqual(second['ok'], first['ok'])

    def test_default_refusal_preserves_year_and_yes_advances_once(self):
        original = self.trace['initial']
        self.assertEqual(self.trace['warning-default-decline'], original)
        after = self.trace['warning-confirm']
        self.assertEqual((original['year'], after['year']), (2101, 2102))
        self.assertEqual(after['campaign_year'], {'label': 'MISSION YEAR 2102', 'bounds': [789, 729, 889, 738]})
        self.assertEqual(after['turn_complete'], original['turn_complete'])
        self.assertEqual(after['scout'], original['scout'])


if __name__ == '__main__':
    unittest.main()
