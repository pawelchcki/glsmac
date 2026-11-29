from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_guard_second_contract as second, ai_turn_order_win as executable
from state_trace import ai_university_research_variant_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-research-variant.json'
STANDARD_RESEARCH = RECORD.with_name('smacx-gog-2.0-ai-technology.json')


def raw_events(events):
    rows = []
    for event in events:
        research = event['research']
        row = {'kind': event['kind'], 'source': event['source'], 'turn': event['turn'],
               'active': 3 if event['active'] else 0, 'accumulated': research['accumulated'],
               'target': research['target_id'], 'owned': research['owned_tech_ids']}
        if event['kind'] in {'acquisition-entry', 'acquisition-return', 'ownership-write'}:
            row['tech'] = event['technology']['id']
        if event['kind'] in {'selection-return', 'advance-return'}:
            row['result'] = event['technology']['id']
        if 'free_selection_count' in event:
            row['free_selection_count'] = event['free_selection_count']
        if 'other_faction_slot' in event:
            row.update(other_faction=event['other_faction_slot'], share=event['share_flag'])
        rows.append(row)
    return rows


class UniversityResearchVariantReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        accepted = validate_observations(self.record, suite)
        self.points, self.rows, self.fixtures, self.traces = [], [], [], []
        for case in suite['cases']:
            output = accepted[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            self.points.append(points)
            self.rows.append({'output': output})
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(points[-1]['state']['university_variant'])

    def test_repeat_two_matches_both_frozen_guard_worlds(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(reference['first_guard_record_sha256'], sha256(contract.FIRST_RECORD.read_bytes()).hexdigest())
        self.assertEqual(reference['second_guard_record_sha256'], sha256(contract.SECOND_RECORD.read_bytes()).hexdigest())
        first = validate_observations(read_json(contract.FIRST_RECORD), read_json(contract.guard.CASES))
        later = validate_observations(read_json(contract.SECOND_RECORD), read_json(second.CASES))
        expected = dict(self.fixtures[0], bilateral_flags=24, guard_first_case=self.fixtures[1]['guard_first_case'],
                        guard_second_case=self.fixtures[1]['guard_second_case'])
        self.assertEqual(expected, self.fixtures[1])
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, raw_events(trace['events']), contract.TECH_NAMES), trace)
            frozen = [*first[fixture['guard_first_case']]['checkpoints'], later[fixture['guard_second_case']]['checkpoints'][-1]]
            for new, old in zip(points, frozen, strict=True):
                baseline = {k: v for k, v in old['state'].items() if k not in {'capital_guard_trace', 'second_guard_trace'}}
                self.assertEqual(contract.prior_world(new['state']), baseline)
                self.assertEqual({row['id'] for row in new['state']['players']}, contract.guard.bloom.ROSTER)
        contract.compare_cases(self.rows)

    def test_original_free_choice_and_ownership_write_accept_technology_zero(self):
        plain, vendetta = self.traces
        self.assertEqual(plain['events'][:5], vendetta['events'][:5])
        self.assertEqual(vendetta['fixed_grant'], {'id': 2, 'name': 'Information Networks'})
        self.assertEqual([branch['free_choice'] for branch in self.traces],
                         [{'id': 3, 'name': 'Applied Physics'}, {'id': 0, 'name': 'Biogenetics'}])
        self.assertEqual([event['technology']['id'] for event in vendetta['events'][5:10]], [0] * 5)
        self.assertEqual(vendetta['events'][6]['research'], {'owned_tech_ids': [2], 'accumulated': 0, 'target_id': -1})
        self.assertEqual(vendetta['events'][7]['research'], {'owned_tech_ids': [0, 2], 'accumulated': 0, 'target_id': -1})
        self.assertEqual(vendetta['events'][3]['free_selection_count'], 1)
        standard = read_json(STANDARD_RESEARCH)['observations'][0]['output']['checkpoints'][-1]['state']
        self.assertEqual(plain['events'], standard['university_research_trace']['events'])

    def test_second_selector_retains_two_labs_and_original_university_visibility(self):
        for index, (points, trace) in enumerate(zip(self.points, self.traces, strict=True)):
            entry, returned = trace['events'][-2:]
            self.assertEqual(entry['research']['target_id'], -1)
            self.assertEqual(returned['research'], dict(entry['research'], target_id=32 if index == 0 else 3))
            self.assertEqual(returned['research']['accumulated'], 2)
            state = points[-1]['state']
            locations = state['university_locations']
            self.assertEqual(locations['city_tile'][1:3], [12, 8])
            self.assertEqual(locations['scout_tile'][1:3], [15, 7])
            self.assertEqual([row[6] & 2 for row in locations.values()], [0, 0])
            paint = state['capital_guard_presentation']['elements']
            self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])
            self.assertEqual(paint['mission-year']['label'], 'MISSION YEAR 2103')

    def test_guard_rejects_reordered_writes_and_an_active_target_added_to_ownership(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(raw_events(trace['events']))
        events[6], events[7] = events[7], events[6]
        with self.assertRaisesRegex(ProtocolError, 'verified choice order'):
            contract.normalize(points, fixture, events, contract.TECH_NAMES)
        events = deepcopy(raw_events(trace['events']))
        events[-1]['owned'].append(3)
        with self.assertRaisesRegex(ProtocolError, 'ongoing target'):
            contract.normalize(points, fixture, events, contract.TECH_NAMES)
        pair = deepcopy(self.rows)
        pair[1]['output']['checkpoints'][1]['state']['capital_guard_native']['relations']['1:3'] ^= 16
        with self.assertRaisesRegex(ProtocolError, 'share its starting state'):
            contract.compare_cases(pair)
