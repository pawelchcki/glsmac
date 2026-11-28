"""Verify immutable original difficulty evidence without game assets."""

import hashlib
from pathlib import Path
import unittest

import compare
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).parent / 'state_trace'


def read(name):
    suite = compare.read_json(DIRECTORY / 'cases' / f'{name}.json')
    evidence_path = DIRECTORY / 'observations' / f'smacx-gog-2.0-{name}.json'
    record = compare.read_json(evidence_path)
    case, = suite['cases']
    outputs = compare.validate_observations(record, suite)
    points = validate_reference_output(outputs[case['id']], case['input'])
    return evidence_path, record, case['input'], [point['state'] for point in points]


class AiDifficultyReferenceTests(unittest.TestCase):
    def test_transcend_preserves_the_declared_citizen_controls(self):
        path, alternate, target, states = read('ai-difficulty-opening')
        _, citizen, baseline, stock = read('ai-opening-turns')
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), '7e06af3c1b2b4ba16f003dd7d2c0e74e5847b89682e7b6b869120b7062f44198')
        self.assertEqual(alternate['repeat'], 2)
        for field in ('executable_sha256', 'assets_sha256', 'map_sha256', 'engine_version'):
            self.assertEqual(alternate['reference'][field], citizen['reference'][field])
        self.assertEqual(target['actions'], baseline['actions'][:3])
        alternate_fixture = dict(target['fixture'])
        citizen_fixture = dict(baseline['fixture'])
        self.assertEqual(alternate_fixture.pop('profile'), 'ai-difficulty-opening-v1')
        self.assertEqual(citizen_fixture.pop('profile'), 'ai-opening-turns-v1')
        self.assertEqual(alternate_fixture.pop('difficulty'), 'Transcend')
        self.assertEqual(citizen_fixture.pop('difficulty'), 'Citizen')
        self.assertEqual(alternate_fixture, citizen_fixture)
        self.assertEqual([state['turn'] for state in states], [1, 1, 2])
        self.assertEqual([state['rules']['difficulty_code'] for state in states], [5, 5, 5])
        human = {'player:1'}
        roster = {f'player:{number}' for number in range(1, 8)}
        for index, state in enumerate(states):
            with self.subTest(checkpoint=index):
                self.assertEqual(state['map'], stock[index]['map'])
                self.assertEqual(state['players'], stock[index]['players'])
                self.assertEqual({p['id'] for p in state['players'] if p['is_human']}, human)
                self.assertEqual(set(state['research']), roster)
                for group in ('units', 'bases'):
                    self.assertEqual({item['owner'] for item in state[group]}, roster)
                    self.assertEqual({item['id'] for item in state[group]},
                                     {item['id'] for item in states[0][group]})


    def test_transcend_first_round_retains_each_unit_and_differs_in_production(self):
        _, _, _, (initial, held, advanced) = read('ai-difficulty-opening')
        _, _, _, stock = read('ai-opening-turns')
        opponents = [f'player:{number}' for number in range(2, 8)]
        self.assertEqual(len(initial['units']), 14)
        self.assertEqual(len(stock[0]['units']), 7)
        roster = {player['id'] for player in initial['players']}
        self.assertEqual({unit['owner'] for unit in initial['units'] if unit['prototype'] == 'colony-pod'},
                         roster)
        self.assertEqual(sum(unit['prototype'] == 'colony-pod' for unit in initial['units']), len(roster))
        before_units = {unit['id']: unit for unit in held['units']}
        after_units = {unit['id']: unit for unit in advanced['units']}
        moved = [unit for identifier, unit in after_units.items()
                 if (unit['x'], unit['y']) != (before_units[identifier]['x'], before_units[identifier]['y'])]
        self.assertEqual(len(moved), 12)
        self.assertEqual({unit['owner'] for unit in moved}, set(opponents))
        self.assertTrue(all(unit['order_code'] == 2 for unit in held['units'] if unit['owner'] == 'player:1'))

        def bases_by_owner(state):
            return {base['owner']: base for base in state['bases']}

        beginning, ending = map(bases_by_owner, (initial, advanced))
        citizen_start, citizen_end = map(bases_by_owner, (stock[0], stock[2]))
        for faction in opponents:
            with self.subTest(opponent=faction):
                self.assertEqual(beginning[faction]['resources']['minerals'], 2)
                self.assertEqual(ending[faction]['resources']['minerals'], 3)
                self.assertEqual(citizen_start[faction]['resources']['minerals'], 5)
                self.assertEqual(citizen_end[faction]['resources']['minerals'], 6)
                self.assertEqual(citizen_end[faction]['project']['name'], 'colony-pod')
        self.assertEqual([ending[faction]['project']['name'] for faction in opponents],
                         ['scout-patrol', 'recycling-tanks', 'synthmetal-sentinels',
                          'scout-patrol', 'scout-patrol', 'recycling-tanks'])
        self.assertEqual(initial['research']['player:3']['owned_tech_ids'], [2])
        self.assertEqual(advanced['research']['player:3']['owned_tech_ids'], [0, 2])
        self.assertEqual(stock[2]['research']['player:3']['owned_tech_ids'], [2, 3])


if __name__ == '__main__':
    unittest.main()
