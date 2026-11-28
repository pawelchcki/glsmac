from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, ai_university_social_completion_contract as contract
from state_trace.schema import validate_reference_output
from test_ai_university_physics_completion_reference import raw_events


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-social-completion.json'


def prefix_world(state):
    return {key: val for key, val in state.items() if key not in {
        'university_physics_completion', 'university_social_completion', 'native_entity_locations',
    }}


class UniversitySocialCompletionReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        self.case, = suite['cases']
        output = validate_observations(self.record, suite)[self.case['id']]
        validate_reference_output(output, self.case['input'])
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}
        self.trace = self.states['resolved-2112']['university_social_completion']

    def test_two_original_repeats_match_the_frozen_physics_world_and_all_player_locations(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['prior_physics_record_sha256'], sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        earlier = validate_observations(read_json(contract.PREFIX_RECORD), read_json(contract.prior.CASES))
        earlier = earlier[contract.PREFIX_CASE]['checkpoints']
        for current, frozen in zip(self.points[:len(earlier)], earlier, strict=True):
            self.assertEqual(current['id'], frozen['id'])
            self.assertEqual(prefix_world(current['state']), prefix_world(frozen['state']))
        self.assertEqual(len(self.points), 17)
        self.assertEqual(contract.normalize(self.points, self.case['input']['fixture'], raw_events(self.trace), contract.TECH_NAMES),
                         self.trace)
        for state in self.states.values():
            self.assertEqual({row['id'] for row in state['players']}, contract.prior.prior.guard.bloom.ROSTER)
            self.assertEqual((len(state['bases']), state['terrain']['tile_count']), (7, 1600))
            for domain in ('units', 'bases'):
                self.assertEqual(set(state['native_entity_locations'][domain]), {row['id'] for row in state[domain]})

    def test_original_social_psych_ownership_and_planetary_networks_precede_the_gaian_notice(self):
        self.assertEqual([self.states[f'resolved-{year}']['research']['player:3']['accumulated'] for year in range(2107, 2112)],
                         [0, 2, 4, 7, 9])
        self.assertEqual([self.trace[key] for key in ('required_labs', 'remaining_at_entry', 'base_labs_contribution',
                                                     'accumulated_at_threshold', 'labs_above_requirement_at_threshold')],
                         [10, 1, 3, 12, 2])
        events = self.trace['events']
        self.assertEqual([row['kind'] for row in events], list(contract.prior.completion.EVENT_FIELDS))
        self.assertEqual(events[4]['technology'], {'id': 4, 'name': 'Social Psych'})
        self.assertEqual(events[4]['research'], contract.RESEARCH([0, 2, 3, 4], -1, 12))
        self.assertEqual(events[7]['research'], contract.RESEARCH([0, 2, 3, 4], -1, 0))
        self.assertEqual(events[9]['technology'], {'id': 32, 'name': 'Planetary Networks'})
        names = [*contract.ALERTS, 'resolved-2112']
        self.assertEqual([self.states[name]['research']['player:3'] for name in names],
                         [contract.RESEARCH([0, 2, 3, 4], 32, 0)] * 5)
        self.assertEqual([self.states[name]['research']['player:1'] for name in names], [
            contract.RESEARCH([0, 6], -1, 8), contract.RESEARCH([0, 6], -1, 8), contract.RESEARCH([0, 6], 5, 8),
            contract.RESEARCH([0, 6], 5, 8), contract.RESEARCH([0, 6], 5, 0),
        ])

    def test_original_gaian_alert_controls_and_map_return_have_measured_locations(self):
        before = self.states['resolved-2111']['capital_guard_presentation']['elements']
        after = self.states['resolved-2112']['capital_guard_presentation']['elements']
        self.assertEqual(before['gaia-city']['bounds'], [488, 331, 569, 342])
        self.assertEqual(after['gaia-city']['bounds'], [488, 235, 569, 246])
        self.assertEqual(after['mission-year']['label'], 'MISSION YEAR 2112')
        self.assertEqual(self.states['resolved-2112']['capital_guard_native']['camera']['target_tile'], [19, 71])
        elements = [self.states[id_]['gaian_research_presentation']['elements'] for id_ in contract.ALERTS]
        self.assertEqual(elements[0]['technology']['bounds'], [426, 136, 601, 175])
        self.assertEqual(elements[0]['ok']['bounds'], [252, 649, 772, 669])
        self.assertEqual(elements[1]['ok']['bounds'], [182, 436, 839, 456])
        self.assertEqual([elements[1][f'priority-{idx}']['checked'] for idx in range(4)], [True, False, False, False])
        self.assertEqual(elements[2]['back']['bounds'], [824, 748, 1024, 767])
        self.assertEqual(elements[3]['close']['glyph_bounds'], [901, 753, 946, 763])
        build = self.states['resolved-2108']['capital_guard_presentation']['elements']
        self.assertEqual(build['gaian-production-notice']['bounds'], [294, 589, 531, 599])

    def test_guard_rejects_lost_acquisition_and_gaian_alert_mismatch(self):
        fixture = self.case['input']['fixture']
        events = deepcopy(raw_events(self.trace))
        events[4]['owned'] = [0, 2, 3]
        with self.assertRaisesRegex(ProtocolError, 'verified native ownership write'):
            contract.normalize(self.points, fixture, events, contract.TECH_NAMES)
        points = deepcopy(self.points)
        prompt = next(row['state'] for row in points if row['id'] == 'gaian-breakthrough')
        prompt['research']['player:1']['accumulated'] = 0
        with self.assertRaisesRegex(ProtocolError, 'independently read research owners'):
            contract.normalize(points, fixture, raw_events(self.trace), contract.TECH_NAMES)
        points = deepcopy(self.points)
        prompt = next(row['state'] for row in points if row['id'] == 'gaian-research-priorities')
        prompt['gaian_research_presentation']['elements']['priority-0']['checked'] = False
        with self.assertRaisesRegex(ProtocolError, 'priorities or return camera'):
            contract.normalize(points, fixture, raw_events(self.trace), contract.TECH_NAMES)
