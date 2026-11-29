from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_reinforcement_contract as contract, ai_turn_order_win as executable
from state_trace import ai_university_physics_completion_contract as previous
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-reinforcement.json'


class HiveReinforcementReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        self.case, = suite['cases']
        output = validate_observations(self.record, suite)[self.case['id']]
        validate_reference_output(output, self.case['input'])
        self.points = output['checkpoints']
        self.before, self.after = [point['state'] for point in self.points]
        self.trace = self.after['hive_reinforcement']

    def test_repeat_two_retains_the_frozen_all_player_campaign(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['prior_physics_record_sha256'], sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        baseline = validate_observations(read_json(contract.PREFIX_RECORD), read_json(previous.CASES))
        states = {row['id']: row['state'] for row in baseline[contract.PREFIX_CASE]['checkpoints']}
        for point in self.points:
            state = point['state']
            physical = {key: val for key, val in state.items() if key not in {'reinforcement_locations', 'hive_reinforcement'}}
            self.assertEqual(physical, states[point['id']])
            self.assertEqual({row['id'] for row in state['players']}, contract.guard.bloom.ROSTER)
            self.assertEqual((len(state['bases']), state['terrain']['tile_count']), (7, 1600))
        self.assertEqual(contract.normalize(self.points, self.case['input']['fixture'], self.trace['events']), self.trace)

    def test_original_production_appends_a_capital_scout_and_returns_colony_pod(self):
        events = self.trace['events']
        production = events[:4]
        self.assertEqual([row['kind'] for row in production],
                         ['production-entry', 'vehicle-create-entry', 'vehicle-create-return', 'production-return'])
        self.assertEqual([(row['project_id'], row['minerals']) for row in production], [(2, 8), (2, 0), (2, 0), (0, 0)])
        self.assertEqual([row['units'] for row in production[1:3]], [7, 8])
        self.assertEqual(production[2]['vehicle'],
                         {'slot': 7, 'prototype_id': 2, 'tile': [1, 3], 'order': 0, 'spent': 0, 'damage': 0, 'home': 1})
        self.assertEqual(production[3]['result'], 0)
        self.assertEqual(self.trace['capital'], 'base:player:2:1:3:0')

    def test_new_scout_acts_first_and_both_hold_the_capital(self):
        trigger = self.trace['events'][4]
        self.assertEqual(trigger['kind'], 'hive-dispatch-entry')
        self.assertEqual([(row['slot'], row['order'], row['spent']) for row in trigger['scouts']], [(1, 24, 0), (7, 24, 0)])
        self.assertEqual([(row['slot'], row['order'], row['spent'], row['tile']) for row in self.trace['events'][5:]],
                         [(7, 24, 0, [1, 3]), (7, 2, 3, [1, 3]), (1, 24, 0, [1, 3]), (1, 2, 3, [1, 3])])
        scouts = contract.hive_scouts(self.after)
        self.assertEqual([(row['native_slot'], row['home_native_slot']) for row in scouts], [(1, -1), (7, 1)])
        for row in scouts:
            bounds = self.after['reinforcement_locations']['units'][row['id']]
            self.assertEqual(bounds, {'tile': [1, 3], 'visibility_mask': 4})
        paint = self.after['capital_guard_presentation']['elements']
        self.assertEqual(paint['gaia-city']['bounds'], [488, 331, 569, 342])
        self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])
        self.assertEqual(paint['mission-year']['label'], 'MISSION YEAR 2105')

    def test_guard_rejects_false_home_or_action_order(self):
        fixture = self.case['input']['fixture']
        wrong = deepcopy(self.trace['events'])
        wrong[2]['vehicle']['home'] = 0
        with self.assertRaisesRegex(ProtocolError, 'same idle capital Scout'):
            contract.normalize(self.points, fixture, wrong)
        wrong = deepcopy(self.trace['events'])
        wrong[5:] = wrong[7:9] + wrong[5:7]
        with self.assertRaisesRegex(ProtocolError, 'act before the resident Scout'):
            contract.normalize(self.points, fixture, wrong)
