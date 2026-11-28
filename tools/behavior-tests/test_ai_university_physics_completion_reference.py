from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, ai_university_physics_completion_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-physics-completion.json'


def raw_events(trace):
    rows = []
    for event in trace['events']:
        research = event['research']
        kind = event['kind']
        row = {'kind': kind, 'turn': event['turn'], 'active': int(event['active'].split(':')[-1]),
               'accumulated': research['accumulated'], 'target': research['target_id'], 'owned': research['owned_tech_ids']}
        if kind == 'research-entry':
            x, y = trace['base_tile']
            row.update(contribution=trace['base_labs_contribution'], x=x, y=y)
        elif kind == 'threshold-test':
            row['required'] = trace['required_labs']
        elif kind in {'acquisition-entry', 'ownership-write', 'acquisition-return'}:
            row['tech'] = event['technology']['id']
        elif kind in {'advance-return', 'selection-return'}:
            row['result'] = event['technology']['id']
        rows.append(row)
    return rows


class UniversityPhysicsCompletionReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        self.case, = suite['cases']
        output = validate_observations(self.record, suite)[self.case['id']]
        validate_reference_output(output, self.case['input'])
        self.points = output['checkpoints']
        self.states = [row['state'] for row in self.points]
        self.trace = self.states[-1]['university_physics_completion']

    def test_original_repeat_two_reproduces_the_frozen_research_prefix(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(metadata['prior_research_record_sha256'], sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        old = validate_observations(read_json(contract.PREFIX_RECORD), read_json(contract.prior.CASES))
        prefix = old[contract.PREFIX_CASE]['checkpoints']
        for point, previous in zip(self.points[:len(prefix)], prefix, strict=True):
            self.assertEqual(point['id'], previous['id'])
            self.assertEqual(contract.prior.prior_world(point['state']), contract.prior.prior_world(previous['state']))
        self.assertEqual(contract.normalize(self.points, self.case['input']['fixture'], raw_events(self.trace), contract.TECH_NAMES),
                         self.trace)

    def test_original_award_uses_the_measured_threshold_and_drops_two_labs(self):
        self.assertEqual((self.trace['base'], self.trace['base_tile']), ('base:player:3:12:8:0', [12, 8]))
        self.assertEqual([self.trace[key] for key in ('required_labs', 'remaining_at_entry', 'base_labs_contribution',
                                                     'accumulated_at_threshold', 'labs_above_requirement_at_threshold')],
                         [10, 1, 3, 12, 2])
        events = self.trace['events']
        self.assertEqual([row['kind'] for row in events], list(contract.completion.EVENT_FIELDS))
        self.assertEqual(events[3]['research'], contract.research([0, 2], -1, 12))
        self.assertEqual(events[4]['technology'], {'id': 3, 'name': 'Applied Physics'})
        self.assertEqual(events[4]['research'], contract.research([0, 2, 3], -1, 12))
        self.assertEqual(events[7]['research'], contract.research([0, 2, 3], -1, 0))
        self.assertEqual(events[9]['technology'], {'id': 4, 'name': 'Social Psych'})
        self.assertEqual(events[-1]['research'], contract.research([0, 2, 3], 4, 0))

    def test_all_player_calendar_keeps_original_hive_reinforcement_and_local_ui(self):
        self.assertEqual([len(state['units']) for state in self.states], [7] * 5 + [8] * 3)
        for state in self.states:
            self.assertEqual({row['id'] for row in state['players']}, contract.prior.guard.bloom.ROSTER)
            self.assertEqual(state['terrain']['tile_count'], 1600)
            self.assertEqual([tile[6] & 2 for tile in state['university_locations'].values()], [0, 0])
        after = self.states[-1]
        arrivals = [row for row in after['units'] if row['owner'] == 'player:2']
        self.assertEqual([(row['native_slot'], row['x'], row['y']) for row in arrivals], [(1, 1, 3), (7, 1, 3)])
        after_paint = after['capital_guard_presentation']['elements']
        self.assertEqual(after_paint['gaia-city']['bounds'], [488, 331, 569, 342])
        self.assertEqual(after_paint['turn-complete']['bounds'], [839, 579, 957, 589])
        self.assertEqual(after_paint['mission-year']['label'], 'MISSION YEAR 2107')

    def test_guard_rejects_unverified_labs_and_ownership(self):
        for kind, change, message in (
            ('threshold-test', {'required': 11}, 'verified threshold'),
            ('ownership-write', {'owned': [0, 2, 3, 4]}, 'ownership write'),
            ('selection-return', {'result': 2}, 'verified successor'),
        ):
            with self.subTest(kind=kind):
                rows = deepcopy(raw_events(self.trace))
                event = next(row for row in rows if row['kind'] == kind)
                event.update(change)
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(self.points, self.case['input']['fixture'], rows, contract.TECH_NAMES)
