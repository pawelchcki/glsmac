"""Verify the original compact Workshop notice with insufficient credits."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry
from ui.workshop_quote_locations_contract import contains


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-upgrade-insufficient.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-upgrade-insufficient.json'
FUNDED = UI / 'observations/smacx-gog-2.0-crossfire-workshop-upgrade.json'
LARGE = UI / 'observations/smacx-gog-2.0-design-workshop-queued-upgrade-shortfall.json'
NOTICE = ('shortfall', 'down', 'reopen-shortfall')
GAME_FIELDS = ('world', 'cities', 'energy', 'editor', 'prototypes')


class CrossfireWorkshopUpgradeInsufficientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.out, = validate_observations(cls.record, suite).values()
        cls.spec = suite['cases'][0]['input']
        cls.trace = {row['id']: row for row in cls.out['trace']}
        cls.funded = read_json(FUNDED)
        cls.funded_trace = {row['id']: row for row in cls.funded['observations'][0]['output']['trace']}

    def native(self, phase):
        return self.trace[phase]['native']

    def elements(self, phase):
        return {row['id']: row for row in self.trace[phase]['paint']['elements']}

    def assert_control_hit(self, phase, control, action):
        x, y = action
        left, top, right, bottom = self.elements(phase)[control]['bounds']
        self.assertTrue(left <= x < right and top <= y < bottom)

    def test_low_credit_source_and_matched_native_opening(self):
        reference = self.record['reference']
        large = read_json(LARGE)['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(reference['engine_version'], 'wine-11.20')
        self.assertEqual(reference['gaian_source'], large['gaian_source'])
        self.assertEqual(reference['funded_reference_sha256'], sha256(FUNDED.read_bytes()).hexdigest())
        self.assertEqual(reference['map_sha256'], self.funded['reference']['map_sha256'])
        self.assertEqual(self.out['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        prefix = self.out['matched_prefix']
        self.assertEqual(prefix, list(self.funded_trace)[:17])
        self.assertEqual(prefix[-1], self.spec['prefix_through'])
        anchors = ('map', 'hold-turn', 'built-design')
        self.assertEqual(list(self.trace), [*anchors, *(step['id'] for step in self.spec['steps'])])
        for phase, low in zip(anchors, (11, 12, 12), strict=True):
            opened = self.native(phase)
            self.assertEqual(opened['energy']['1'], low)
            recovered = dict(opened, energy=dict(opened['energy']))
            recovered['energy']['1'] += 100
            self.assertEqual(recovered, self.funded_trace[phase]['native'])
        self.assertEqual([player['id'] for player in self.native('map')['world']['players']], list(range(1, 8)))

    def test_single_measured_notice_response_and_down_stability(self):
        first = self.trace['shortfall']['paint']
        for phase in NOTICE:
            self.assertEqual(self.trace[phase]['paint'], first)
        self.assertEqual((first['space'], first['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual((first['cost_energy'], first['available_energy'], first['responses']), (40, 12, ['OK']))
        items = self.elements('shortfall')
        self.assertEqual({name: row['bounds'] for name, row in items.items()}, {
            'notice': [133, 195, 667, 404],
            'notice-inset': [140, 202, 660, 399],
            'notice-heading': [146, 208, 654, 232],
            'notice-title': [316, 215, 480, 225],
            'notice-portrait': [147, 236, 347, 356],
            'notice-body': [350, 236, 654, 313],
            'notice-line-0': [356, 242, 611, 256],
            'notice-line-1': [357, 259, 612, 273],
            'notice-line-2': [356, 276, 628, 290],
            'notice-line-3': [356, 293, 559, 307],
            'notice-ok': [152, 369, 646, 389],
            'notice-ok-label': [389, 373, 408, 385],
        })
        self.assertEqual([row['id'] for row in items.values() if row['role'] in ('option', 'button')], ['notice-ok'])
        self.assertEqual(items['notice-title']['label'], 'OPERATIONS DIRECTOR')
        self.assertIn('WOULD COST 40 ENERGY CREDITS', items['notice-line-2']['label'])
        self.assertEqual(items['notice-line-3']['label'], 'WE HAVE ONLY 12 CREDITS IN RESERVE.')
        self.assertEqual(self.spec['steps'][1]['action'], 'Down')
        for item in items.values():
            self.assertTrue(contains([0, 0, 800, 600], item['bounds']))
            if item['parent']:
                self.assertTrue(contains(items[item['parent']]['bounds'], item['bounds']))

    def test_both_dismissals_preserve_draft_full_world_and_queue(self):
        steps = {step['id']: step for step in self.spec['steps']}
        self.assertEqual(steps['dismiss']['action'], 'Return')
        self.assertEqual(steps['dismiss-again']['action'], 'notice-ok')
        self.assert_control_hit('built-design', 'upgrade', steps['shortfall']['action'])
        self.assert_control_hit('dismiss', 'upgrade', steps['reopen-shortfall']['action'])
        before = self.native('built-design')
        for phase in NOTICE:
            self.assertEqual(self.native(phase), dict(before, modal_state=2))
        for phase in ('dismiss', 'dismiss-again'):
            self.assertEqual(self.native(phase), before)
            self.assertEqual(self.trace[phase]['paint']['preview'], self.trace['built-design']['paint']['preview'])
        game = {name: before[name] for name in GAME_FIELDS}
        for phase in ('return-map', 'city-after-failure', 'offers-after-failure'):
            self.assertEqual({name: self.native(phase)[name] for name in GAME_FIELDS}, game)
        self.assertEqual(before['energy']['1'], 12)
        self.assertTrue(all(city['waiting'] == [] for city in before['cities']))
        self.assertEqual(before['cities'][0]['current'], 66)
        self.assertEqual(before['world']['bases'][0]['raw_minerals'], 0)
        unit = next(unit for unit in before['world']['units'] if unit['runtime_id'] == 7)
        self.assertEqual((unit['prototype_id'], unit['owner'], unit['home_base_id'], unit['x'], unit['y']),
                         (66, 1, 0, 19, 67))

    def test_original_city_still_offers_both_designs(self):
        shown = self.trace['offers-after-failure']['paint']
        self.assertEqual(shown['picker']['selected_index'], 0)
        self.assertEqual(shown['picker']['options'][:2],
                         [{'id': 66, 'label': 'Laser Infantry'}, {'id': 65, 'label': 'Laser Squad'}])
        self.assertEqual(self.elements('city-after-failure')['project-name']['label'], 'LASER INFANTRY')
        options = self.elements('offers-after-failure')
        self.assertTrue(options['production-66']['selected'])
        self.assertFalse(options['production-65']['selected'])
        self.assert_control_hit('city-after-failure', 'city-change', self.spec['steps'][-1]['action'])

    def test_location_index_preserves_notice_rectangles(self):
        rows = list(walk_geometry(self.out, {'rectangle'}))
        for phase in NOTICE:
            scopes = [row[4] for row in rows if row[3] == phase]
            self.assertEqual(scopes, [VIEWPORT_SPACE] * 12)


if __name__ == '__main__':
    unittest.main()
