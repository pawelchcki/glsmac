from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hurry_energy_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-hurry-energy.json'
MORGAN, SPARTA = 'player:4', 'player:5'
OWNERS = [f'player:{slot}' for slot in range(1, 8)]


class AIHurryEnergyReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.first, self.before, self.after = [point['state'] for point in self.points]
        self.events = self.after['hurry_energy_trace']['events']

    def test_two_repeat_backed_runs_match_the_independent_opening_world(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-hurry-energy-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        baseline = read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-later-opening-turns.json')
        earlier = baseline['observations'][0]['output']['checkpoints'][:3]
        extra = {'energy_credits', 'hurry_energy_trace'}
        world = [{'id': point['id'], 'after_action': point['after_action'],
                  'state': {key: value for key, value in point['state'].items() if key not in extra}}
                 for point in self.points]
        self.assertEqual(world, earlier)

    def test_morgan_and_sparta_have_distinct_native_mineral_outcomes(self):
        spending = {
            MORGAN: (37, 53, 256, 'synthmetal-sentinels', 111, 104, 106, 8),
            SPARTA: (32, 20, 320, 'scout-rover', 11, 10, 11, 6),
        }
        self.assertEqual(len(self.events), 25)
        self.assertEqual({event['owner'] for event in self.events if event['kind'] == 'hurry-debit'}, set(spending))
        for owner, (x, y, project, name, start, spent, settled, minerals) in spending.items():
            entry, mineral_write, debit, returned, collection = [e for e in self.events if e['owner'] == owner]
            route = [entry, mineral_write, debit, returned, collection]
            self.assertEqual([event['kind'] for event in route], [
                'hurry-entry', 'hurry-minerals', 'hurry-debit', 'hurry-return', 'base-collection',
            ])
            self.assertEqual({event['base'] for event in route}, {f'base:{owner}:{x}:{y}:0'})
            self.assertEqual({event['turn'] for event in route}, {2})
            self.assertEqual([event['project'] for event in route], [{'id': project, 'name': name}] * 5)
            self.assertEqual([event['minerals'] for event in route], [6, minerals, minerals, minerals, minerals])
            self.assertEqual([event['credits'] for event in route], [start, start, spent, spent, settled])
            self.assertEqual((mineral_write['before'], mineral_write['delta']), (6, minerals - 6))
            self.assertEqual((debit['before'], debit['delta']), (start, spent - start))
            self.assertEqual((collection['before'], collection['delta']), (spent, settled - spent))

    def test_collections_reconcile_every_treasury_even_with_a_zero_net_change(self):
        collections = [event for event in self.events if event['kind'] == 'base-collection']
        self.assertEqual([event['owner'] for event in collections], OWNERS[1:] + OWNERS[:1])
        self.assertEqual([event['delta'] for event in collections], [1, 1, 2, 1, 1, 1, 1])
        self.assertEqual([event['turn'] for event in collections], [2] * 6 + [3])
        self.assertEqual([self.first['energy_credits'][owner] for owner in OWNERS], [11, 10, 10, 110, 10, 10, 10])
        self.assertEqual([self.before['energy_credits'][owner] for owner in OWNERS], [12, 10, 11, 111, 11, 11, 11])
        self.assertEqual([self.after['energy_credits'][owner] for owner in OWNERS], [13, 11, 12, 106, 11, 12, 12])
        for state in (self.first, self.before, self.after):
            self.assertEqual(set(state['energy_credits']), set(OWNERS))
        for event in collections:
            self.assertEqual(event['credits'], self.after['energy_credits'][event['owner']])

    def raw_events(self):
        bases = {base['id']: base for base in self.before['bases']}
        rows = []
        for event in self.events:
            base = bases[event['base']]
            row = dict(kind=event['kind'], turn=event['turn'], owner=int(event['owner'].split(':')[1]),
                       x=base['x'], y=base['y'], project=event['project']['id'], minerals=event['minerals'],
                       credits=event['credits'])
            if 'before' in event:
                row['before'] = event['before']
            rows.append(row)
        return rows

    def test_guard_rejects_missing_debit_wrong_stock_and_forged_credit_before(self):
        rows = self.raw_events()
        self.assertEqual(contract.normalize_events(rows, self.before, self.after), self.events)
        debit = next(i for i, row in enumerate(rows) if row['kind'] == 'hurry-debit')
        with self.assertRaisesRegex(ProtocolError, 'ordered calls and stores'):
            contract.normalize_events(rows[:debit] + rows[debit+1:], self.before, self.after)
        changed = deepcopy(rows)
        changed[debit]['before'] = 120
        with self.assertRaisesRegex(ProtocolError, 'treasury sequence'):
            contract.normalize_events(changed, self.before, self.after)
        changed = deepcopy(rows)
        changed[debit]['minerals'] = 6
        with self.assertRaisesRegex(ProtocolError, 'unpaired credit or mineral change'):
            contract.normalize_events(changed, self.before, self.after)


if __name__ == '__main__':
    unittest.main()
