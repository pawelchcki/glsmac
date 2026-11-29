from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_guard_second_contract as contract, ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-guard-second.json'


class HiveGuardSecondReferenceTests(unittest.TestCase):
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
            self.traces.append(points[-1]['state']['second_guard_trace'])
            self.fixtures.append(case['input']['fixture'])

    def test_repeat_two_matches_the_previous_trace_and_retains_all_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(metadata['prefix_record_sha256'], hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        old = validate_observations(read_json(contract.PREFIX_RECORD), read_json(contract.prior.CASES))
        self.assertEqual(dict(self.fixtures[0], bilateral_flags=24, prefix_case=self.fixtures[1]['prefix_case']),
                         self.fixtures[1])
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            first, final = [row['state'] for row in points]
            self.assertEqual(first, old[fixture['prefix_case']]['checkpoints'][-1]['state'])
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            self.assertEqual({row['id'] for row in final['players']}, contract.prior.bloom.ROSTER)
            self.assertEqual((len(final['bases']), len(final['units']), final['second_round_terrain']['tile_count']),
                             (7, 7, 1600))
        contract.compare_cases(self.rows)

    def test_guarded_scout_runs_a_second_action_with_the_existing_order(self):
        control, vendetta = [trace['events'] for trace in self.traces]
        self.assertEqual([event['kind'] for event in vendetta],
                         ['hive-upkeep-entry', 'production-entry', 'production-return', 'hive-dispatch-entry',
                          'scout-action-entry', 'scout-action-return'])
        self.assertEqual([(event['tile'], event['order'], event['spent']) for event in (vendetta[0], *vendetta[-3:])],
                         [([1, 3], 2, 3), ([1, 3], 2, 0), ([1, 3], 2, 0), ([1, 3], 2, 3)])
        self.assertEqual([(event['tile'], event['order'], event['spent']) for event in (control[0], *control[-3:])],
                         [([3, 3], 0, 3), ([3, 3], 24, 0), ([3, 3], 24, 0), ([4, 2], 0, 3)])
        self.assertEqual([trace['capital_minerals'] for trace in self.traces], [6, 7])

    def test_control_observes_nested_queue_commit_and_a_later_retention_commit(self):
        control = self.traces[0]['events']
        decision = ['selection-entry', 'selection-return', 'commit-entry', 'commit-return']
        self.assertEqual([row['kind'] for row in control[1:-3]],
                         ['production-entry', *decision, 'production-return', *decision])
        self.assertEqual([row['project_id'] for row in control[1:7]], [0, 0, 0, 0, 2, 2])
        self.assertEqual([row['minerals'] for row in control[1:7]], [6, 7, 7, 7, 6, 6])
        self.assertEqual([(row['project_id'], row['minerals']) for row in control[7:11]], [(2, 6)] * 4)
        for points in self.points:
            state = points[-1]['state']
            native = state['capital_guard_native']
            paint = state['capital_guard_presentation']['elements']
            self.assertEqual(native['unit_visibility']['player:2'], 4)
            self.assertEqual(native['camera']['target_tile'], [19, 67])
            self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])
            self.assertEqual(paint['mission-year']['label'], 'MISSION YEAR 2103')

    def test_guard_rejects_moved_call_boundaries_and_unrelated_configuration(self):
        points, fixture, trace = self.points[0], self.fixtures[0], self.traces[0]
        events = deepcopy(trace['events'])
        events[2], events[6] = events[6], events[2]
        with self.assertRaisesRegex(ProtocolError, 'source call chronology'):
            contract.normalize(points, fixture, events)
        events = deepcopy(trace['events'])
        events[-2]['order'] = 0
        with self.assertRaisesRegex(ProtocolError, 'guarded position, order or spent movement'):
            contract.normalize(points, fixture, events)
        pair = deepcopy(self.rows)
        pair[1]['output']['checkpoints'][-1]['state']['capital_guard_native']['relations']['7:1'] ^= 16
        with self.assertRaisesRegex(ProtocolError, 'unrelated world or directed relationship'):
            contract.compare_cases(pair)
