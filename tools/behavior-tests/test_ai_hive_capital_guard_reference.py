from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_capital_guard_contract as contract, ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-capital-guard.json'


class HiveCapitalGuardReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.traces, self.fixtures = [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            self.rows.append({'output': output})
            self.points.append(points)
            self.traces.append(points[-1]['state']['capital_guard_trace'])
            self.fixtures.append(case['input']['fixture'])

    def test_repeat_two_varies_only_vendetta_and_retains_all_player_state(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], bilateral_flags=24), self.fixtures[1])
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            held, prepared, resolved = [row['state'] for row in points]
            start = held['capital_guard_native']['relations']
            staged = prepared['capital_guard_native']['relations']
            self.assertEqual({key for key in start if start[key] != staged[key]}, {'1:2', '2:1'})
            self.assertEqual([staged[key] for key in ('1:2', '2:1')], [fixture['bilateral_flags']] * 2)
            self.assertEqual({row['id'] for row in resolved['players']}, contract.bloom.ROSTER)
            self.assertEqual((len(resolved['bases']), len(resolved['units']), resolved['terrain']['tile_count']),
                             (7, 7, 1600))
        contract.compare_cases(self.rows)

    def test_original_vendetta_retains_the_scout_and_the_preexisting_queue(self):
        control, vendetta = [row['events'] for row in self.traces]
        self.assertEqual([row['kind'] for row in control],
                         ['production-entry', 'production-return', 'selection-entry', 'selection-return',
                          'commit-entry', 'commit-return', 'scout-action-entry', 'scout-action-return'])
        self.assertEqual([row['kind'] for row in vendetta],
                         ['production-entry', 'production-return', 'scout-action-entry', 'scout-action-return'])
        self.assertEqual(control[:2], vendetta[:2])
        self.assertEqual(control[-2], vendetta[-2])
        self.assertEqual((control[-1]['tile'], control[-1]['order'], control[-1]['spent']), ([3, 3], 0, 3))
        self.assertEqual((vendetta[-1]['tile'], vendetta[-1]['order'], vendetta[-1]['spent']), ([1, 3], 2, 3))
        self.assertEqual([trace['hive_successor_project'] for trace in self.traces], [0, 2])
        self.assertEqual([points[-1]['state']['research']['player:3']['owned_tech_ids'] for points in self.points],
                         [[2, 3], [0, 2]])

    def test_viewport_elements_are_local_and_hive_actor_visibility_is_native(self):
        for points in self.points:
            held, _, result = [row['state'] for row in points]
            for state, year in ((held, 2101), (result, 2102)):
                native = state['capital_guard_native']
                self.assertEqual(native['camera'], {'zoom_factor': 0, 'target_tile': [19, 67]})
                self.assertEqual(native['unit_visibility']['player:2'] & 2, 0)
                paint = state['capital_guard_presentation']['elements']
                self.assertEqual(paint['gaia-city']['bounds'], [488, 331, 569, 342])
                self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])
                self.assertEqual(paint['mission-year']['label'], f'MISSION YEAR {year}')
            self.assertEqual(result['capital_guard_native']['tiles']['hive_scout'][1:3],
                             [contract.player_actor(result, 'player:2')[axis] for axis in ('x', 'y')])

    def test_guard_rejects_a_synthetic_queue_event_or_an_unrelated_mutation(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(trace['events'])
        events.insert(2, self.traces[0]['events'][2])
        with self.assertRaisesRegex(ProtocolError, 'scoped production or Scout action chronology'):
            contract.normalize(points, fixture, events)
        wrong = deepcopy(points)
        wrong[1]['state']['capital_guard_native']['relations']['1:3'] ^= 16
        with self.assertRaisesRegex(ProtocolError, 'more than the declared bilateral words'):
            contract.normalize(wrong, fixture, trace['events'])
        pair = deepcopy(self.rows)
        pair[1]['output']['checkpoints'][-1]['state']['units'][4]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'beyond the verified Hive and University differences'):
            contract.compare_cases(pair)
