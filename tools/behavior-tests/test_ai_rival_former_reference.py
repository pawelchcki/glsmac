from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_rival_former_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-former.json'
HIVE = 'player:2'
FOREST = {'id': 4, 'name': 'Forest', 'item_bit': 0x200000}
OWNERS = {f'player:{slot}' for slot in range(1, 8)}


class AIRivalFormerReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        self.case, = suite['cases']
        output = validate_observations(self.record, suite)[self.case['id']]
        self.points = validate_reference_output(output, self.case['input'])
        self.history = [point['state'] for point in self.points]
        self.trace = self.history[-1]['rival_former_work']
        self.events = self.trace['events']

    def test_two_runs_of_the_declared_source_fixture_and_full_opening_roster(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-rival-former-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertRegex(metadata['hive_input_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.case['input']['fixture']['source_bonus'],
                         {'faction': 'HIVE', 'starting_unit_id': 1, 'technology': 'Ecology'})
        baseline, = read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-first-round-order.json')['observations']
        initial = baseline['output']['checkpoints'][0]['state']
        self.assertEqual(self.history[0]['map'], initial['map'])
        self.assertEqual(self.history[0]['players'], initial['players'])
        self.assertEqual([state['turn'] for state in self.history], list(range(1, 8)))
        for state in self.history:
            self.assertEqual({player['id'] for player in state['players']}, OWNERS)
            self.assertEqual(set(state['research']), OWNERS)
            self.assertEqual({unit['owner'] for unit in state['units']}, OWNERS)
            self.assertEqual({base['owner'] for base in state['bases']}, OWNERS)
        self.assertEqual(self.history[0]['research'][HIVE]['owned_tech_ids'], [6, 43])

    def test_original_actor_arrives_at_the_tile_before_its_ai_assignment(self):
        self.assertEqual(self.trace['action'], FOREST)
        self.assertEqual(len(self.events), 26)
        self.assertEqual({(event['owner'], event['unit'], tuple(event['tile'])) for event in self.events},
                         {(HIVE, self.trace['unit'], (1, 1))})
        states = []
        for state in self.history:
            former, = [unit for unit in state['units'] if unit['id'] == self.trace['unit']]
            self.assertEqual((former['owner'], former['prototype'], former['prototype_id'], former['home_base']),
                             (HIVE, 'formers', 1, None))
            states.append((former['x'], former['y'], former['order_code'], former['work_counter']))
        self.assertEqual(states[:3], [(1, 3, 0, 0), (1, 1, 0, 0), (1, 1, 0, 0)])
        self.assertEqual(states[3:], [(1, 1, 8, 2), (1, 1, 8, 4), (1, 1, 8, 6), (1, 1, 0, 0)])
        selected, = [event for event in self.events if event['kind'] == 'ai-assignment']
        self.assertEqual((selected['turn'], selected['order_code'], selected['work_counter'],
                          selected['movement_spent_thirds']), (3, 8, 0, 0))
        self.assertEqual([event['kind'] for event in self.events[:4]],
                         ['unit-action-entry', 'ai-assignment', 'enemy-move-return', 'terraform-entry'])

    def test_original_work_returns_and_exact_forest_bit_match_settled_tile(self):
        starts = [event for event in self.events if event['kind'] == 'terraform-entry']
        done = [event for event in self.events if event['kind'] == 'terraform-return']
        self.assertEqual([event['turn'] for event in starts], [3, 4, 5, 6])
        self.assertEqual([(event['action'], event['mode']) for event in starts], [(4, 1)] * 4)
        self.assertEqual([event['work_counter'] for event in starts], [0, 2, 4, 6])
        self.assertEqual([event['work_counter'] for event in done], [2, 4, 6, 0])
        self.assertEqual([event['result'] for event in done], [0, 0, 0, 1])
        self.assertEqual([event['movement_spent_thirds'] for event in done], [3] * 4)
        self.assertEqual([event['tile_items'] for event in starts], [0x101006] * 4)
        self.assertEqual([event['tile_items'] for event in done], [0x101006] * 3 + [0x301006])
        cleared, = [event for event in self.events if event['kind'] == 'work-order-clear']
        self.assertEqual((cleared['order_code'], cleared['work_counter'], cleared['tile_items']), (0, 0, 0x101006))
        before, after = [state['former_work_tile'] for state in self.history[-2:]]
        self.assertEqual(before['items'] ^ after['items'], FOREST['item_bit'])
        self.assertEqual(after['items'], done[-1]['tile_items'])

    def raw(self):
        former, = [unit for unit in self.history[0]['units'] if unit['id'] == self.trace['unit']]
        rows = []
        for event in self.events:
            x, y = event['tile']
            row = dict(kind=event['kind'], turn=event['turn'], active=2, owner=2, slot=former['native_slot'],
                       design=1, x=x, y=y, order=event['order_code'], work=event['work_counter'],
                       spent=event['movement_spent_thirds'], items=event['tile_items'], home=former['home_native_slot'])
            row.update({key: event[key] for key in ('action', 'mode', 'result') if key in event})
            rows.append(row)
        return rows

    def test_guard_rejects_missing_assignment_and_unrelated_tile_changes(self):
        rows = self.raw()
        self.assertEqual(contract.normalize(rows, self.points, FOREST), self.trace)
        with self.assertRaisesRegex(ProtocolError, 'assignment, work or completion'):
            contract.normalize(rows[:1] + rows[2:], self.points, FOREST)
        changed = deepcopy(rows)
        changed[-2]['items'] ^= 0x10
        with self.assertRaisesRegex(ProtocolError, 'Forest-bit change'):
            contract.normalize(changed, self.points, FOREST)
        changed = deepcopy(rows)
        changed[1]['owner'] = 5
        with self.assertRaisesRegex(ProtocolError, 'owned fixture unit or tile'):
            contract.normalize(changed, self.points, FOREST)


if __name__ == '__main__':
    unittest.main()
