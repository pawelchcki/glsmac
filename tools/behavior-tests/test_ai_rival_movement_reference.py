from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_rival_movement_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-movement.json'
PRIOR = DIRECTORY / 'observations/smacx-gog-2.0-ai-first-round-order.json'
ROUTES = {
    2: [(1, 3), (3, 3)],
    3: [(12, 8), (14, 8)],
    4: [(37, 53), (39, 53)],
    5: [(32, 20), (34, 20), (35, 19)],
    6: [(9, 13), (11, 13)],
    7: [(14, 60), (16, 60)],
}


class AIRivalMovementReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        points = validate_reference_output(output, case['input'])
        self.before, self.after = [point['state'] for point in points]
        self.events = self.after['rival_movement_trace']['events']
        prior, = read_json(PRIOR)['observations']
        self.prior = [point['state'] for point in prior['output']['checkpoints']]

    def test_repeat_backed_all_player_endpoints_match_independent_world(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-rival-movement-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.before, self.prior[0])
        before = {key: value for key, value in self.prior[1].items() if key != 'turn_trace'}
        after = {key: value for key, value in self.after.items() if key != 'rival_movement_trace'}
        self.assertEqual(after, before)

    def test_substeps_and_movement_spent_for_every_rival_starting_vehicle(self):
        self.assertEqual(len(self.events), 85)
        actions = [event for event in self.events if event['kind'].startswith('unit-action-')]
        self.assertEqual(len(actions), 14)
        for slot, route in ROUTES.items():
            owner = f'player:{slot}'
            entries = [e for e in actions if e['owner'] == owner and e['kind'] == 'unit-action-entry']
            returns = [e for e in actions if e['owner'] == owner and e['kind'] == 'unit-action-return']
            initial, = [unit for unit in self.before['units'] if unit['owner'] == owner]
            self.assertEqual([(e['x'], e['y']) for e in entries], route[:-1])
            self.assertEqual([(e['x'], e['y']) for e in returns], route[1:])
            self.assertEqual([e['movement_spent_thirds'] for e in entries], [0, 3][:len(entries)])
            self.assertEqual([e['movement_spent_thirds'] for e in returns], [3, 6][:len(returns)])
            self.assertEqual({(e['turn'], e['active'], e['unit'], e['order_code']) for e in entries + returns},
                             {(1, slot, initial['id'], 0)})

    def test_raw_coordinate_writes_keep_temporary_values_and_match_spartan_baseline(self):
        writes = [event for event in self.events if event['kind'] == 'position-write']
        self.assertEqual(len(writes), 56)
        phases = {'faction-upkeep', 'enemy-turn'}
        prior = self.prior[1]['turn_trace']['events']
        self.assertEqual([e for e in self.events if e['kind'] in phases], [e for e in prior if e['kind'] in phases])
        old_spartan = [(e['x'], e['y']) for e in prior if e['kind'] == 'position-write']
        self.assertEqual([(e['x'], e['y']) for e in writes if e['active'] == 5], old_spartan)
        for offset in range(0, len(writes), 8):
            step = writes[offset:offset+8]
            self.assertEqual([e['write'] for e in step], ['lift-x', 'lift-y', 'drop-x', 'drop-y'] * 2)
            self.assertTrue(all(e['x'] < 0 or e['y'] < 0 for e in step[:-1]))
            self.assertEqual((step[3]['x'], step[3]['y']), (-2, -2))
            self.assertEqual({e['order_code'] for e in step}, {24})
            self.assertEqual(len({(e['unit'], e['movement_spent_thirds']) for e in step}), 1)
            self.assertTrue(contract.on_map(step[-1], self.after['map']))

    def raw_events(self):
        rows = []
        for event in self.events:
            if event['kind'] in ('faction-upkeep', 'enemy-turn'):
                rows.append(event)
                continue
            row = dict(kind=event['kind'], turn=event['turn'], active=event['active'], owner=event['active'],
                       slot=event['active'] - 1, design=event['design_id'], x=event['x'], y=event['y'],
                       order=event['order_code'], spent=event['movement_spent_thirds'])
            if 'write' in event:
                row['write'] = event['write']
            rows.append(row)
        return rows

    def test_guard_rejects_wrong_actor_axis_and_action_boundaries(self):
        rows = self.raw_events()
        actors = {owner: (owner - 1, 320 if owner == 5 else 2) for owner in range(1, 8)}
        self.assertEqual(contract.normalize_events(rows, self.before, self.after, actors), self.events)
        changed = deepcopy(rows)
        changed[2]['slot'] = 6
        with self.assertRaisesRegex(ProtocolError, 'native actor'):
            contract.normalize_events(changed, self.before, self.after, actors)
        changed = deepcopy(rows)
        changed[3]['y'] += 1
        with self.assertRaisesRegex(ProtocolError, 'unobserved axis'):
            contract.normalize_events(changed, self.before, self.after, actors)
        with self.assertRaisesRegex(ProtocolError, 'action boundaries'):
            contract.normalize_events(rows[:4] + rows[5:], self.before, self.after, actors)


if __name__ == '__main__':
    unittest.main()
