from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicScenarioValuesTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-scenario-values.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-scenario-values.json')
        self.case, = self.suite['cases']
        self.output = validate_observations(self.record, self.suite)[self.case['id']]
        self.frame = {step['action']['id']: step['locations'] for step in self.output['trace']}

    def test_pinned_repeated_route_and_matched_prefix(self):
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_scenario_values.v1')
        self.assertEqual(self.record['repeat'], 2)
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.output['prefix'], prefix['output'])
        self.assertEqual([step['action'] for step in self.output['trace']], self.case['input']['actions'])
        self.assertEqual(len(self.frame), 35)
        for row in self.frame.values():
            self.assertEqual((row['space'], row['size']), ('viewport-pixels-top-left', [1024, 768]))

    def test_all_seven_faction_choices_and_treasuries(self):
        factions = ('GAIANS', 'HIVE', 'UNIVERSITY', 'MORGANITES', 'SPARTANS', 'BELIEVERS', 'PEACEKEEPERS')
        base = self.frame['energy']['dialog']
        selected = self.frame['hive-faction']['dialog']
        self.assertEqual(set(base['choices']), set(factions))
        for i, faction in enumerate(factions):
            choice = base['choices'][faction]
            self.assertEqual(choice['glyph']['label'], faction)
            self.assertEqual(choice['bounds'][1], 306 + 22 * i)
            self.assertEqual(choice['selected'], i == 0)
            self.assertEqual(selected['choices'][faction]['selected'], i == 1)
        leaders = self.frame['energy-final-gaia']['dialog']['leaders']
        self.assertEqual([(row['name'], row['reserve']) for row in leaders],
                         [('DEIRDRE', 42), ('YANG', 31), ('ZAKHAROV', 10), ('MORGAN', 110),
                          ('SANTIAGO', 10), ('MIRIAM', 10), ('LAL', 10)])
        for a, b in zip(leaders, leaders[1:]):
            self.assertLess(a['bounds'][2], b['bounds'][0])

    def test_reserve_edit_separates_selection_cancel_and_commit(self):
        original = self.frame['energy-gaia']
        draft = self.frame['gaia-draft']
        again = self.frame['energy-again-gaia']
        self.assertEqual(original, again)
        self.assertEqual(original['campaign'], draft['campaign'])
        self.assertEqual(draft['campaign'], self.frame['gaia-cancel']['campaign'])
        self.assertEqual(original['dialog']['value'], 'original-start')
        self.assertIsNotNone(original['dialog']['selection'])
        self.assertEqual(draft['dialog']['value'], 42)
        self.assertIsNone(draft['dialog']['selection'])
        self.assertEqual(self.frame['gaia-ok']['campaign']['reserve'], 42)
        hive = self.frame['hive-draft']['dialog']
        self.assertEqual((hive['title']['label'], hive['value']), ('SET HIVE ENERGY RESERVES', 31))
        self.assertEqual(hive['leaders'][1]['reserve'], 10)
        self.assertEqual(self.frame['hive-ok']['campaign'], self.frame['gaia-ok']['campaign'])

    def test_mission_year_cancel_then_apply_updates_hud_and_editor_readback(self):
        initial = self.frame['year']
        self.assertEqual(initial, self.frame['year-again'])
        self.assertEqual(self.frame['year-draft']['dialog']['value'], 2117)
        for name in ('year', 'year-draft', 'year-cancel', 'year-again-draft'):
            self.assertEqual(self.frame[name]['campaign']['year']['label'], 'MISSION YEAR 2101')
        for name in ('year-ok', 'year-final'):
            self.assertEqual(self.frame[name]['campaign']['year']['label'], 'MISSION YEAR 2117')
            self.assertEqual(self.frame[name]['campaign']['reserve'], 42)
        self.assertEqual(self.frame['year-final']['dialog']['value'], 2117)


if __name__ == '__main__':
    unittest.main()
