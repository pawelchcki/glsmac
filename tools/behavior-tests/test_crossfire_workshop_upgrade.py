"""Verify the original compact Workshop Upgrade quote, Cancel and paid result."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import LOCAL, NATIVE, VIEWPORT_SPACE, walk_geometry
from ui.workshop_quote_locations_contract import contains


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-upgrade.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-upgrade.json'
LARGE = UI / 'observations/smacx-gog-2.0-design-workshop-upgrade.json'
LARGE_QUOTE = UI / 'observations/smacx-gog-2.0-workshop-upgrade-quote-locations.json'
WORLD_FIELDS = ('world', 'cities', 'energy', 'editor', 'prototypes')
OPTIONS = ('choice-cancel', 'choice-confirm')
QUOTES = {'quote': 0, 'quote-again': 0, 'focus-confirm': 1, 'focus-cancel': 0,
          'quote-for-paid': 0, 'focus-for-paid': 1}


class CrossfireWorkshopUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.out, = validate_observations(cls.record, suite).values()
        cls.steps = {row['id']: row for row in suite['cases'][0]['input']['steps']}
        cls.trace = {row['id']: row for row in cls.out['trace']}

    def native(self, phase):
        return self.trace[phase]['native']

    def elements(self, phase):
        return {row['id']: row for row in self.trace[phase]['paint']['elements']}

    def assert_control_hit(self, view, identity, successor):
        left, top, right, bottom = self.elements(view)[identity]['bounds']
        x, y = self.steps[successor]['action']
        self.assertTrue(left <= x < right and top <= y < bottom)

    def test_physical_viewport_source_profile_and_original_repeat(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(metadata['engine_version'], 'wine-11.20')
        self.assertEqual(self.out['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual(list(self.steps), list(self.trace))
        self.assertEqual(len(self.trace), 27)
        large = read_json(LARGE_QUOTE)['reference']
        self.assertEqual(metadata['gaian_source'], large['gaian_source'])
        self.assertEqual(metadata['map_sha256'], large['map_sha256'])
        standard = read_json(LARGE)['observations'][0]['output']['trace'][0]
        self.assertEqual(self.native('map')['world'], standard['world'])
        self.assertEqual(self.native('map')['energy'], standard['energy'])
        self.assertEqual([player['id'] for player in self.native('map')['world']['players']], list(range(1, 8)))

    def test_builds_one_ordinary_source_unit_after_guarded_minerals(self):
        original = self.native('city-done')
        staged = self.native('staged')
        self.assertEqual(original['world']['bases'][0]['raw_minerals'], 13)
        staged_copy = deepcopy(original)
        staged_copy['world']['bases'][0]['raw_minerals'] = 15
        self.assertEqual(staged, staged_copy)
        focus = self.trace['focus']['paint']['picker']
        self.assertEqual(focus['selected_index'], 0)
        self.assertEqual(focus['options'][:2], [{'id': 66, 'label': 'Laser Infantry'}, {'id': 65, 'label': 'Laser Squad'}])
        self.assert_control_hit('city', 'city-change', 'change')
        self.assert_control_hit('change', 'production-66', 'focus')
        self.assert_control_hit('choose-production', 'city-ok', 'city-done')
        source = self.native('hold-turn')
        self.assertEqual(source['world']['turn'], 2)
        self.assertEqual(source['energy']['1'], 112)
        self.assertEqual(source['world']['bases'][0]['raw_minerals'], 0)
        self.assertEqual(source['cities'][0]['current'], 66)
        self.assertTrue(all(city['waiting'] == [] for city in source['cities']))
        unit = next(unit for unit in source['world']['units'] if unit['runtime_id'] == 7)
        self.assertEqual((unit['owner'], unit['prototype_id'], unit['home_base_id'], unit['x'], unit['y']),
                         (1, 66, 0, 19, 67))
        self.assert_control_hit('reopen', 'roster-4', 'built-design')
        self.assertTrue(self.elements('built-design')['roster-4']['selected'])
        self.assertEqual(self.elements('built-design')['active-units']['label'], '1 ACTIVE')
        self.assertEqual(self.elements('built-design')['in-production']['label'], '1 IN PRODUCTION')

    def test_quote_position_choice_labels_and_focus(self):
        expected_bounds = {
            'quote': [134, 171, 665, 428],
            'quote-outline': [141, 178, 658, 423],
            'title-panel': [147, 184, 652, 208],
            'title': [316, 191, 480, 201],
            'illustration': [148, 212, 348, 332],
            'body-panel': [351, 212, 652, 289],
            'body-line-0': [358, 218, 606, 232],
            'body-line-1': [358, 235, 608, 249],
            'body-line-2': [358, 252, 615, 266],
            'body-line-3': [358, 269, 446, 282],
            'choice-cancel': [153, 343, 644, 362],
            'choice-cancel-label': [157, 347, 290, 360],
            'choice-confirm': [153, 365, 644, 384],
            'choice-confirm-label': [156, 369, 400, 383],
            'quote-ok': [153, 393, 644, 413],
            'quote-ok-label': [389, 397, 408, 409],
        }
        for phase, chosen in QUOTES.items():
            with self.subTest(phase=phase):
                paint = self.trace[phase]['paint']
                self.assertEqual((paint['size'], paint['space']), ([800, 600], VIEWPORT_SPACE))
                self.assertEqual((paint['cost_energy'], paint['available_energy'], paint['selected_index']),
                                 (40, 112, chosen))
                rows = self.elements(phase)
                self.assertEqual({name: row['bounds'] for name, row in rows.items() if name != 'quote-focus'},
                                 expected_bounds)
                self.assertEqual(rows['choice-cancel-label']['label'], "NO, WE CAN'T AFFORD THAT.")
                self.assertEqual(rows['choice-confirm-label']['label'], 'YES, WE NEED TO MODERNIZE OUR WEAPONRY.')
                self.assertEqual(rows['quote-ok-label']['label'], 'OK')
                self.assertEqual([name for name in OPTIONS if rows[name]['selected']], [OPTIONS[chosen]])
                self.assertEqual(rows['quote-focus']['parent'], OPTIONS[chosen])
                self.assertEqual(rows['quote-focus']['bounds'], expected_bounds[OPTIONS[chosen]])
                for record in rows.values():
                    self.assertTrue(contains([0, 0, 800, 600], record['bounds']))
                    if record['parent']:
                        self.assertTrue(contains(rows[record['parent']]['bounds'], record['bounds']))
        self.assert_control_hit('built-design', 'upgrade', 'quote')
        self.assert_control_hit('cancel', 'upgrade', 'quote-again')
        self.assert_control_hit('cancel-again', 'upgrade', 'quote-for-paid')

    def test_focus_and_decline_leave_all_players_and_original_draft_unchanged(self):
        baseline = self.native('built-design')
        for phase in (*QUOTES, 'cancel', 'cancel-again'):
            with self.subTest(phase=phase):
                point = self.native(phase)
                self.assertEqual(point, dict(baseline, modal_state=2 if phase in QUOTES else 1))
        self.assertEqual(self.trace['built-design']['paint']['preview'], self.trace['cancel']['paint']['preview'])
        self.assertEqual(self.trace['cancel']['paint']['preview'], self.trace['cancel-again']['paint']['preview'])

    def test_funded_result_preserves_actor_and_rival_state(self):
        baseline = self.native('built-design')
        state = deepcopy({key: baseline[key] for key in WORLD_FIELDS})
        state['world']['bases'][0]['project_id'] = 65
        state['cities'][0]['current'] = 65
        upgraded = next(unit for unit in state['world']['units'] if unit['runtime_id'] == 7)
        upgraded.update(prototype_id=65, prototype_name='Laser Squad')
        state['energy']['1'] -= 40
        state['prototypes'] = [row for row in state['prototypes'] if row['slot'] != 66]
        self.assertEqual(self.native('paid')['draft']['slot'], 65)
        self.assertEqual(self.trace['paid']['paint']['preview']['cost_minerals'], 24)
        self.assertEqual(self.elements('paid')['in-production']['label'], '0 IN PRODUCTION')
        self.assert_control_hit('paid', 'done', 'return-map')
        for phase in ('paid', 'return-map'):
            self.assertEqual({key: self.native(phase)[key] for key in WORLD_FIELDS}, state)
        self.assertIsNone(self.native('return-map')['draft'])

    def test_geometry_inventory_retains_painted_native_and_local_spaces(self):
        rows = list(walk_geometry(self.out, {'rectangle'}))
        self.assertTrue(rows)
        self.assertEqual({space for _, _, _, _, space, _ in rows}, {LOCAL, NATIVE, VIEWPORT_SPACE})
        quote = [row for row in rows if row[3] == 'quote']
        self.assertEqual(len(quote), 17)
        self.assertTrue(all(row[4] == VIEWPORT_SPACE for row in quote))


if __name__ == '__main__':
    unittest.main()
