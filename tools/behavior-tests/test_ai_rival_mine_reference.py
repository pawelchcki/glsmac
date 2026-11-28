from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_rival_mine_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-mine.json'
FARM_MAP = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-pods.json'
HIVE_SOURCE = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-former.json'


class AIRivalMineReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.states = {point['state']['turn']: point['state'] for point in self.points}
        self.trace = self.states[11]['rival_mine']
        self.events = self.trace['events']

    def test_two_repeats_bind_the_prior_map_and_hive_source_with_all_players(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-rival-mine-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], read_json(FARM_MAP)['reference']['map_sha256'])
        self.assertEqual(metadata['hive_input_sha256'], read_json(HIVE_SOURCE)['reference']['hive_input_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['source_bonus'], {'faction': 'HIVE', 'starting_unit_id': 1, 'technology': 'Ecology'})
        self.assertEqual(list(self.states), list(range(1, 12)))
        for state in self.states.values():
            self.assertEqual({player['id'] for player in state['players']}, contract.ROSTER)
            self.assertEqual(set(state['research']), contract.ROSTER)
            self.assertEqual({entity['owner'] for entity in state['units']}, contract.ROSTER)
            self.assertEqual({entity['owner'] for entity in state['bases']}, contract.ROSTER)

    def test_actual_original_arrival_and_road_precede_the_mine_assignment(self):
        unit_id = self.trace['unit']
        units = [next(unit for unit in world['units'] if unit['id'] == unit_id) for world in self.states.values()]
        self.assertEqual([(unit['x'], unit['y']) for unit in units], [(1, 3)] + [(2, 2)] * 10)
        self.assertEqual({(unit['owner'], unit['native_slot'], unit['prototype_id'], unit['home_native_slot']) for unit in units},
                         {('player:2', 2, 1, -1)})
        self.assertEqual([self.states[turn]['former_work_tile']['items'] for turn in (2, 3)], [0x20109402, 0x20109406])
        assignments = [event for event in self.events if event['kind'] == 'ai-assignment']
        self.assertEqual([(event['turn'], event['order_code'], event['tile']) for event in assignments], [(3, 6, [2, 2])])
        self.assertEqual(self.trace['action'], {'id': 2, 'name': 'Mine', 'item_bit': 16})

    def test_eight_native_work_calls_add_only_the_mine_bit(self):
        self.assertEqual(len(self.events), 50)
        work = [event for event in self.events if event['kind'] == 'terraform-return']
        self.assertEqual([(r['turn'], r['result'], r['work_counter']) for r in work],
                         [(turn, 0, 2 * (turn - 2)) for turn in range(3, 10)] + [(10, 1, 0)])
        self.assertEqual([row['movement_spent_thirds'] for row in work], [3] * 8)
        self.assertEqual([row['tile_items'] for row in work], [0x20109406] * 7 + [0x20109416])
        cleared = [event for event in self.events if event['kind'] == 'work-order-clear']
        self.assertEqual([(r['turn'], r['work_counter'], r['order_code'], r['tile_items']) for r in cleared],
                         [(10, 0, 0, 0x20109406)])
        tile = self.states[11]['former_work_tile']
        self.assertEqual((tile['x'], tile['y'], tile['territory_owner_slot'], tile['items']), (2, 2, 2, 0x20109416))
        self.assertEqual(tile['items'] & (0x8000 | 0x10 | 4), 0x8014)

    def raw_rows(self):
        rows = []
        projection = {'order': 'order_code', 'work': 'work_counter', 'spent': 'movement_spent_thirds', 'items': 'tile_items'}
        for event in self.events:
            row = dict(kind=event['kind'], turn=event['turn'], active=2, owner=2, slot=2, home=-1, design=1, x=2, y=2)
            row.update({field: event[name] for field, name in projection.items()})
            row.update({field: event[field] for field in ('action', 'mode', 'result') if field in event})
            rows.append(row)
        return rows

    def test_rejects_wrong_owner_order_count_or_completion_with_added_tile_bits(self):
        rows = self.raw_rows()
        self.assertEqual(contract.normalize(rows, self.points, self.trace['action']), self.trace)
        for index, key, value, message in ((1, 'owner', 7, 'verified slot'),
                                          (1, 'order', 9, 'verified assignment'),
                                          (5, 'work', 4, 'exact added bit'),
                                          (-2, 'items', 0x20109456, 'exact added bit')):
            with self.subTest(key=key):
                corrupt = deepcopy(rows)
                corrupt[index][key] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(corrupt, self.points, self.trace['action'])
        with self.assertRaisesRegex(ProtocolError, 'call order changed'):
            contract.normalize(rows[:1] + rows[2:], self.points, self.trace['action'])


if __name__ == '__main__':
    unittest.main()
