from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicScenarioRulesTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-scenario-rules.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-scenario-rules.json')
        case, = self.suite['cases']
        self.out = validate_observations(self.record, self.suite)[case['id']]
        self.points = {step['action']['id']: step['locations'] for step in self.out['trace']}
        self.assertEqual([step['action'] for step in self.out['trace']], case['input']['actions'])

    def test_pinned_repeat_and_preserved_original_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_scenario_rules.v1')
        before, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.out['prefix'], before['output'])
        self.assertEqual(len(self.points), 29)
        for state in self.points.values():
            self.assertEqual((state['space'], state['size']), ('viewport-pixels-top-left', [1024, 768]))

    def test_all_rule_locations_and_separate_cancel_and_ok(self):
        first = self.points['rules']['dialog']
        self.assertEqual(first, self.points['reopen']['dialog'])
        self.assertEqual(first['title']['label'], 'SPECIAL SCENARIO RULES')
        self.assertEqual([row['index'] for row in first['rows']], list(range(15)))
        for row in first['rows']:
            self.assertFalse(row['checked'])
            self.assertLessEqual(row['checkbox']['bounds'][2], row['plate_bounds'][0])
        for phase, marks in [('draft-pod-deny', [1]), ('draft-both', [1, 14]),
                              ('choose-pod-deny', [1]), ('choose-both', [1, 14]), ('persist', [1, 14])]:
            rules = self.points[phase]['dialog']['rows']
            self.assertEqual([row['index'] for row in rules if row['checked']], marks)
        selected = self.points['persist']['dialog']['rows']
        self.assertEqual([row['label']['label'] for row in selected if row['checked']],
                         ['NO COLONY PODS CAN BE BUILT.', 'NO SOCIAL ENGINEERING'])

    def test_hq_and_all_production_slots_under_original_restrictions(self):
        stock = self.points['stock-hq']['menu']['child']['rows']
        restricted = self.points['restricted-hq']['menu']['child']['rows']
        self.assertEqual(stock[0]['label'], 'SOCIAL ENGINEERING...')
        self.assertEqual([(row.get('label'), row.get('tone')) for row in restricted],
                         [(row.get('label'), row.get('tone')) for row in stock[1:]])
        picker = self.points['production']
        self.assertEqual(len(picker['cards']), 20)
        self.assertEqual(picker['selected_index'], 1)
        self.assertEqual([card['option']['label'] for card in picker['cards'] if card['option']],
                         ['SCOUT PATROL', 'FORMERS', 'STOCKPILE ENERGY', 'THE WEATHER PARADIGM'])
        self.assertEqual(self.points['city-open'], self.points['production-cancel'])
        self.assertEqual(self.points['production-cancel']['project']['label'], 'FORMERS')
        self.assertEqual(len(self.points['production-cancel']['queue_rows']), 8)
        self.assertEqual(self.points['map'], self.points['city-close'])


if __name__ == '__main__':
    unittest.main()
