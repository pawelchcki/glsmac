from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_rival_infrastructure_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-infrastructure.json'
FARM_MAP = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-pods.json'


class AIRivalInfrastructureReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.states = {point['state']['turn']: point['state'] for point in self.points}
        self.trace = self.states[7]['rival_infrastructure']
        self.events = self.trace['events']
        self.by_turn = defaultdict(list)
        for event in self.events:
            self.by_turn[event['turn']].append(event)

    def test_two_runs_bind_only_the_declared_source_bonus_and_all_seven_players(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-rival-infrastructure-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], read_json(FARM_MAP)['reference']['map_sha256'])
        for field in ('adapter_sha256', 'peace_input_sha256'):
            self.assertRegex(metadata[field], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['source_bonus'], {'faction': 'PEACE', 'starting_unit_id': 1, 'technology': 'Ecology'})
        self.assertEqual(self.states[1]['research']['player:7']['owned_tech_ids'], [0, 6])
        self.assertEqual(list(self.states), list(range(1, 8)))
        for state in self.states.values():
            self.assertEqual({p['id'] for p in state['players']}, contract.ROSTER)
            self.assertEqual(set(state['research']), contract.ROSTER)
            self.assertEqual({u['owner'] for u in state['units']}, contract.ROSTER)
            self.assertEqual({b['owner'] for b in state['bases']}, contract.ROSTER)
        self.assertEqual(len(self.events), 34)

    def test_the_original_road_assignment_completes_and_adds_only_one_native_bit(self):
        events = self.by_turn[2]
        self.assertEqual(list(self.by_turn), [2, 3, 4, 5, 6])
        self.assertEqual([event['kind'] for event in events],
                         ['unit-action-entry', 'ai-assignment', 'enemy-move-return', 'terraform-entry',
                          'work-order-write', 'work-order-clear', 'terraform-return', 'unit-action-return'])
        self.assertEqual([event['order_code'] for event in events], [0, 9, 9, 9, 9, 0, 0, 0])
        self.assertEqual((events[3]['action'], events[6]['result']), (5, 1))
        before = self.states[2]['former_work_tile']['items']
        after = self.states[3]['former_work_tile']['items']
        self.assertEqual((before, after, before ^ after), (0x20109402, 0x20109406, 4))
        self.assertEqual(self.trace['actions'][0], {'id': 5, 'name': 'Road', 'item_bit': 4})

    def test_solar_work_keeps_prior_tile_items_and_completes_after_four_work_turns(self):
        work = [event for event in self.events if event['kind'] == 'terraform-return' and event['action'] == 3]
        self.assertEqual([(r['turn'], r['result'], r['work_counter'], r['movement_spent_thirds']) for r in work],
                         [(3, 0, 2, 3), (4, 0, 4, 3), (5, 0, 6, 3), (6, 1, 0, 3)])
        self.assertEqual([r['tile_items'] for r in work], [0x20109406] * 3 + [0x20109446])
        self.assertEqual([(r['turn'], r['order_code']) for r in self.events if r['kind'] == 'ai-assignment'], [(2, 9), (3, 7)])
        self.assertEqual(self.trace['actions'][1], {'id': 3, 'name': 'Solar Collector', 'item_bit': 64})
        tile = self.states[7]['former_work_tile']
        self.assertEqual((tile['x'], tile['y'], tile['territory_owner_slot'], tile['items']), (15, 59, 7, 0x20109446))
        self.assertEqual(tile['items'] & (0x8000 | 0x40 | 4), 0x8044)
        observed = [next(u for u in state['units'] if u['id'] == self.trace['unit']) for state in self.states.values()]
        self.assertEqual([(u['x'], u['y']) for u in observed], [(14, 60)] + [(15, 59)] * 6)
        self.assertEqual((observed[-1]['order_code'], observed[-1]['work_counter']), (0, 0))

    def raw_rows(self):
        rows = []
        projection = {'order': 'order_code', 'work': 'work_counter', 'spent': 'movement_spent_thirds', 'items': 'tile_items'}
        for event in self.events:
            row = dict(kind=event['kind'], turn=event['turn'], active=7, owner=7, slot=7, home=-1, design=1, x=15, y=59)
            row.update({field: event[name] for field, name in projection.items()})
            row.update({field: event[field] for field in ('action', 'mode', 'result') if field in event})
            rows.append(row)
        return rows

    def test_guards_reject_forged_order_owner_work_and_tile_completion(self):
        rows = self.raw_rows()
        self.assertEqual(contract.normalize(rows, self.points, self.trace['actions']), self.trace)
        for index, key, value, message in ((1, 'order', 8, 'owned assignment'),
                                          (1, 'owner', 2, 'verified slot'),
                                          (-2, 'work', 2, 'exact added bit'),
                                          (-2, 'items', 0x20109442, 'exact added bit')):
            with self.subTest(key=key):
                corrupt = deepcopy(rows)
                corrupt[index][key] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(corrupt, self.points, self.trace['actions'])
        with self.assertRaisesRegex(ProtocolError, 'call order changed'):
            contract.normalize(rows[:1] + rows[2:], self.points, self.trace['actions'])


if __name__ == '__main__':
    unittest.main()
