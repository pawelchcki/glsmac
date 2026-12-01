"""Asset-free checks for the original Hive Crawler and nutrient upkeep."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_supply_crawler_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-supply-crawler.json'


class OriginalSupplyCrawlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(REFERENCE)
        outputs = validate_observations(cls.record, suite)
        cls.routes = {}
        for case in suite['cases']:
            fixture = case['input']['fixture']
            points = outputs[case['id']]['checkpoints']
            cls.routes[fixture['initial_home_slot']] = (fixture, points, points[-1]['state']['supply_crawler_trace'])

    def test_independent_repeats_preserve_all_seven_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['map_sha256'],
                         '8019d86073c0bc370b110dc19524c8a567a47d628ab4f734c08d5d70e60f1c29')
        self.assertEqual(self.record['reference']['hive_source_sha256'],
                         'c0e8ce5aeb07db2c44c7c73863333cc0d286590cdc0686257c467e8a963ddd6c')
        for home, (fixture, points, result) in self.routes.items():
            with self.subTest(home=home):
                self.assertEqual(contract.normalize(points, fixture, result['events']), result)
                for point in points:
                    state = point['state']
                    self.assertEqual({player['id'] for player in state['players']}, contract.ROSTER)
                    self.assertEqual((len(state['units']), len(state['bases'])), (8, 7))

    def test_only_the_declared_home_differs_before_the_first_turn(self):
        unbound, home = (self.routes[slot] for slot in (-1, 1))
        self.assertEqual(dict(unbound[0], initial_home_slot=1), home[0])
        self.assertEqual(unbound[1][0], home[1][0])
        staged = deepcopy(unbound[1][1])
        staged['state']['units'][2].update(home_native_slot=1, home_base=contract.HIVE_HOME)
        self.assertEqual(staged, home[1][1])

    def test_actual_route_and_convoy_assignment_order(self):
        for home, (_, _, result) in self.routes.items():
            with self.subTest(home=home):
                events = result['events']
                self.assertEqual(len(events), 56)
                movement = [([e['actor']['x'], e['actor']['y']], e['actor']['spent']) for e in events
                            if e['kind'] == 'crawler-position-write' and min(e['actor']['x'], e['actor']['y']) >= 0]
                self.assertEqual(movement, [([3, 3], 3), ([5, 3], 3)])
                entry = events[result['assignment_write_index']]
                self.assertEqual((entry['turn'], entry['active'], entry['kind']), (3, 2, 'crawler-order-write'))
                actor = entry['actor']
                self.assertEqual((actor['order'], actor['adjacent_order_bytes'], actor['home']), (3, [0, 0], home))
                self.assertEqual(result['settled_orders'], [0, 24, 0, 3, 3])

    def test_home_convoy_adds_three_nutrients_at_next_upkeep(self):
        cold, supplied = (self.routes[slot][-1]['hive_resources'] for slot in (-1, 1))
        self.assertEqual({name: totals for name, totals in cold.items() if name != 'year-5'},
                         {name: totals for name, totals in supplied.items() if name != 'year-5'})
        self.assertEqual(cold['year-5'],
                         {'raw_intake': 5, 'adjusted_intake': 5, 'surplus': 3, 'nutrients_stored': 12, 'minerals_stored': 17})
        self.assertEqual(supplied['year-5'],
                         {'raw_intake': 5, 'adjusted_intake': 8, 'surplus': 6, 'nutrients_stored': 15, 'minerals_stored': 17})
        expected, observed = (deepcopy(self.routes[slot][1][-1]['state']) for slot in (-1, 1))
        for state in (expected, observed):
            state.pop('supply_crawler_trace')
        expected['units'][2].update(home_native_slot=1, home_base=contract.HIVE_HOME)
        expected['bases'][1]['resources']['nutrients'] = 15
        expected['hive_resources'].update(nutrient_intake_2=8, nutrient_surplus=6, nutrients_stored=15)
        self.assertEqual(expected, observed)

    def test_measured_map_and_native_resource_tile(self):
        for _, points, _ in self.routes.values():
            state = points[-1]['state']
            self.assertEqual(state['presentation']['native']['camera'][:3], [0, 19, 67])
            paint = state['presentation']['paint']['elements']
            self.assertEqual(paint['mission-year']['label'], 'MISSION YEAR 2105')
            self.assertEqual(paint['gaia-city']['bounds'], [488, 331, 569, 342])
            self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])
            worked = state['terrain']['route_tiles'][-1]
            self.assertEqual((worked[1:3], worked[9] & 0x20008002), ([5, 3], 0x20008002))

    def test_rejects_invented_home_fixture_or_wrong_convoy_order(self):
        fixture, points, result = self.routes[1]
        changed = deepcopy(points)
        changed[1]['state']['units'][2]['home_native_slot'] = 3
        with self.assertRaisesRegex(ProtocolError, 'changed another actor'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(result['events'])
        changed[39]['actor']['order'] = 2
        with self.assertRaisesRegex(ProtocolError, 'action, order, position or home'):
            contract.normalize(points, fixture, changed)

    def test_rejects_wrong_upkeep_or_missing_route_resource(self):
        fixture, points, result = self.routes[1]
        changed = deepcopy(points)
        changed[-1]['state']['hive_resources']['nutrient_intake_2'] = 5
        with self.assertRaisesRegex(ProtocolError, 'receiving base disagrees'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(points)
        changed[-1]['state']['terrain']['route_tiles'][-1][9] &= ~0x20000000
        with self.assertRaisesRegex(ProtocolError, 'farm/resource tiles or occupancy'):
            contract.normalize(changed, fixture, result['events'])


if __name__ == '__main__':
    unittest.main()
