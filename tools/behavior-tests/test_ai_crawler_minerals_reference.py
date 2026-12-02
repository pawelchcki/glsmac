"""Asset-free checks for original mineral Crawler assignment and upkeep."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_crawler_minerals_contract as contract


OBSERVATIONS = contract.SOURCE.parent / 'observations'
REFERENCE = OBSERVATIONS / 'smacx-gog-2.0-ai-crawler-minerals.json'
NUTRIENTS = OBSERVATIONS / 'smacx-gog-2.0-ai-supply-crawler.json'


class OriginalCrawlerMineralsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        cls.record = read_json(REFERENCE)
        cls.fixture = case['input']['fixture']
        cls.points = validate_observations(cls.record, suite)[case['id']]['checkpoints']
        cls.result = cls.points[-1]['state']['crawler_minerals_trace']
        cls.events = cls.result['events']
        original = read_json(NUTRIENTS)
        earlier = validate_observations(original, read_json(contract.prior.CASES))
        cls.nutrient = earlier['hive-original-supply-crawler-home']['checkpoints']

    def test_live_repeat_provenance_and_all_players(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['map_sha256'],
                         '8019d86073c0bc370b110dc19524c8a567a47d628ab4f734c08d5d70e60f1c29')
        self.assertEqual(self.record['reference']['hive_source_sha256'],
                         'c0e8ce5aeb07db2c44c7c73863333cc0d286590cdc0686257c467e8a963ddd6c')
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events, self.result['mine']), self.result)
        for point in self.points:
            state = point['state']
            self.assertEqual({player['id'] for player in state['players']}, contract.prior.ROSTER)
            self.assertEqual((len(state['bases']), len(state['units']), state['terrain']['tile_count']), (7, 8, 1600))

    def test_arrival_matches_frozen_nutrient_path_and_only_tile_input_varies(self):
        for earlier, proposed in zip(self.nutrient[:4], self.points[:4], strict=True):
            before = deepcopy(proposed)
            before['state'].pop('convoy_resource')
            self.assertEqual(earlier, before)
        arrived, prepared = (self.points[i]['state'] for i in (3, 4))
        expected = deepcopy(arrived)
        expected['terrain']['route_tiles'][-1][9] = 0x00128412
        self.assertEqual(expected, prepared)
        self.assertEqual(self.result['mine'], {'id': 2, 'name': 'Mine', 'item_bit': 16})

    def test_distinct_selector_with_original_generic_convoy_order(self):
        self.assertEqual(len(self.events), 56)
        observed = self.result['first_mineral_selector_sample']
        self.assertEqual(observed, 40)
        returned = self.events[observed]
        self.assertEqual((returned['kind'], returned['actor']['convoy_selector']), ('crawler-action-return', 1))
        order = self.events[self.result['order_write_index']]
        self.assertEqual((order['kind'], order['turn'], order['actor']['order'], order['actor']['convoy_selector']),
                         ('crawler-order-write', 3, 3, 0))
        events = deepcopy(self.events)
        for event in events:
            if 'actor' in event:
                event['actor'].pop('convoy_selector')
        self.assertEqual(events, self.nutrient[-1]['state']['supply_crawler_trace']['events'])

    def test_mineral_upkeep_shifts_stock_without_a_new_worker_or_route(self):
        old_world = deepcopy(self.nutrient[-1]['state'])
        mined_world = deepcopy(self.points[-1]['state'])
        old_world.pop('supply_crawler_trace')
        mined_world.pop('crawler_minerals_trace')
        self.assertEqual(mined_world.pop('convoy_resource'), {'selector': 1})
        old_world['terrain']['route_tiles'][-1][9] = 0x00128412
        old_world['bases'][1]['resources'].update(minerals=20, nutrients=12)
        old_world['hive_resources'].update(mineral_intake_2=6, mineral_surplus=6, minerals_stored=20,
                                           nutrient_intake_2=5, nutrient_surplus=3, nutrients_stored=12)
        self.assertEqual(old_world, mined_world)
        result = self.result['hive_resources']
        self.assertEqual([result[year]['minerals_stored'] for year in ('year-3', 'year-4', 'year-5')], [11, 14, 20])

    def test_native_mine_and_glyph_bounds_remain_observable(self):
        last = self.points[-1]['state']
        tile = last['terrain']['route_tiles'][-1]
        self.assertEqual((tile[1:3], tile[3] >> 5, tile[9] & 0x20028010), ([5, 3], 3, 0x28010))
        view = last['presentation']
        self.assertEqual(view['native']['camera'][:3], [0, 19, 67])
        self.assertEqual(view['paint']['elements']['mission-year']['label'], 'MISSION YEAR 2105')
        self.assertEqual(view['paint']['elements']['turn-complete']['bounds'], [839, 579, 957, 589])

    def test_rejects_unrelated_fixture_write_or_missing_selector(self):
        points = deepcopy(self.points)
        points[4]['state']['units'][2]['home_native_slot'] = 3
        with self.assertRaisesRegex(ProtocolError, 'changed unrelated terrain'):
            contract.normalize(points, self.fixture, self.events, self.result['mine'])
        events = deepcopy(self.events)
        for event in events:
            if 'actor' in event:
                event['actor']['convoy_selector'] = 0
        with self.assertRaisesRegex(ProtocolError, 'did not select the verified mineral'):
            contract.normalize(self.points, self.fixture, events, self.result['mine'])

    def test_rejects_invented_resource_upkeep(self):
        points = deepcopy(self.points)
        points[-1]['state']['hive_resources']['mineral_intake_2'] = 3
        with self.assertRaisesRegex(ProtocolError, 'receiving base disagrees'):
            contract.normalize(points, self.fixture, self.events, self.result['mine'])


if __name__ == '__main__':
    unittest.main()
