from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_psi_attack_contract as contract
from state_trace import ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-hive-psi-attack.json'
ARID_REFERENCE = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-attack.json'


class AIHivePsiAttackReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.points = [validate_reference_output(outputs[case['id']], case['input']) for case in suite['cases']]
        self.fixtures = [case['input']['fixture'] for case in suite['cases']]
        self.traces = [points[-1]['state']['ai_psi_attack'] for points in self.points]

    def test_reference_is_twice_recorded_and_bound_to_original_sources(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(reference['map_sha256'], read_json(ARID_REFERENCE)['reference']['map_sha256'])
        self.assertRegex(reference['hive_source_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(reference['profile'], 'ai-hive-psi-attack-v1')

    def test_source_grant_and_exact_prepared_damage_are_the_only_pair_inputs(self):
        shallow, severe = self.fixtures
        self.assertEqual(shallow['source_bonus'], {'faction': 'HIVE', 'starting_unit_id': 8})
        self.assertEqual((shallow['defender_damage'], severe['defender_damage']), (6, 9))
        self.assertEqual(dict(shallow, defender_damage=9), severe)
        contract.compare_cases([{'output': {'checkpoints': points}} for points in self.points])
        for points in self.points:
            held, prepared, resolved = points
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']}, contract.PLAYERS)
                self.assertEqual({b['owner'] for b in state['bases']}, contract.PLAYERS)
                self.assertEqual(len(state['encounter']['relations']), 56)
            unit = contract.actor(held['state'], contract.ATTACKER)
            self.assertEqual((unit['prototype_id'], contract.xy(unit)), (8, [1, 3]))
            tiles = prepared['state']['encounter']['tiles']
            self.assertEqual([(row['x'], row['y'], row['occupant'], row['items'] & 2) for row in tiles],
                             [(1, 5, 2, 2), (2, 6, 1, 2)])
            self.assertEqual(resolved['state']['turn'], 2)

    def test_stock_opening_matches_independent_original_scout_encounter_before_staging(self):
        old = read_json(ARID_REFERENCE)['observations'][0]['output']['checkpoints'][0]['state']
        held = self.points[0][0]['state']
        for field in ('turn', 'map', 'players', 'research', 'bases'):
            with self.subTest(field=field):
                self.assertEqual(held[field], old[field])
        stock = [{key: value for key, value in u.items() if key != 'native_slot'} for u in old['units']]
        observed = [{key: value for key, value in u.items() if key != 'native_slot'}
                    for u in held['units'] if u['id'] != contract.ATTACKER]
        self.assertEqual(observed, stock)

    def test_psi_computations_precede_optional_commitment_and_removal(self):
        for index, (points, fixture, trace) in enumerate(zip(self.points, self.fixtures, self.traces, strict=True)):
            events = trace['events']
            self.assertEqual(contract.normalize(points, fixture, trace['definitions'], events), trace)
            self.assertEqual(trace['committed'], bool(index))
            self.assertEqual(trace['definitions']['8']['weapon'], {'id': 15, 'name': 'Psi Attack', 'value': -1})
            self.assertEqual(trace['definitions']['8']['armor'], {'id': 9, 'name': 'Psi Defense', 'value': -1})
            self.assertEqual(len(events), 18 if index else 12)
            returns = [event for event in events if event['kind'] == 'battle-compute-return']
            self.assertEqual([(r['offense'], r['defense']) for r in returns], [(672, 448)] * (4 if index else 2))
            self.assertEqual([r['option'] for r in events if r['kind'] == 'battle-fight'], [0, 1] if index else [0])
            units = points[-1]['state']['units']
            active = contract.actor(points[-1]['state'], contract.ATTACKER)
            tiles = points[-1]['state']['encounter']['tiles']
            self.assertEqual([row['items'] & 2 for row in tiles], [2, 0] if index else [0, 2])
            self.assertEqual((contract.xy(active), active['damage']), ([1, 5], 3) if index else ([1, 3], 0))
            removed = [event['unit'] for event in events if event['kind'] == 'vehicle-remove']
            if index:
                self.assertEqual([(r['owner'], r['x'], r['y'], r['damage']) for r in removed], [(1, 2, 6, 13)])
                self.assertNotIn(contract.DEFENDER, {r['id'] for r in units})
            else:
                self.assertEqual(removed, [])
                scout = contract.actor(points[-1]['state'], contract.DEFENDER)
                self.assertEqual((contract.xy(scout), scout['damage']), ([2, 6], 5))

    def test_guard_rejects_missing_return_wrong_owner_and_contaminated_pair(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        for key, mutate, pattern in (
            ('return', lambda events: events.pop(3), 'chronology'),
            ('owner', lambda events: events[3]['attacker'].update(owner=3), 'strength return'),
            ('target', lambda events: events[1].update(target=[3, 5]), 'selected|selection'),
            ('removal', lambda events: events[11]['unit'].update(damage=12), 'removal event'),
        ):
            with self.subTest(key=key):
                events = deepcopy(trace['events'])
                mutate(events)
                with self.assertRaisesRegex(ProtocolError, pattern):
                    contract.normalize(points, fixture, trace['definitions'], events)
        contaminated = deepcopy(points)
        contaminated[1]['state']['research']['player:7']['accumulated'] += 1
        rows = [{'output': {'checkpoints': points}} for points in (self.points[0], contaminated)]
        with self.assertRaisesRegex(ProtocolError, 'beyond the declared Scout damage'):
            contract.compare_cases(rows)


if __name__ == '__main__':
    unittest.main()
