from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, ecology_positive_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.BASELINE.with_name('smacx-gog-2.0-ecology-positive.json')


class EcologyPositiveReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        self.baseline = read_json(contract.BASELINE)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.states = [point['state'] for point in self.points]
        self.trace = self.states[-1]['positive_ecology_trace']
        self.fixture = case['input']['fixture']

    def test_two_fresh_original_observations_link_the_independent_zero_reference(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], self.baseline['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(self.trace['baseline_adapter_sha256'], self.baseline['reference']['adapter_sha256'])
        self.assertEqual(contract.normalize(self.points, self.fixture, self.trace['events'], self.baseline), self.trace)
        for index, state in enumerate(self.states):
            self.assertEqual({p['id'] for p in state['players']}, contract.compute.bloom.ROSTER)
            self.assertEqual((len(state['bases']), len(state['units'])), (7, 7 if index < 6 else 8))
            self.assertEqual(len(state['mineral_ecology_city']['tiles']), 21)

    def test_actual_research_ownership_and_editor_closure_bracket_the_native_ranking_reads(self):
        self.assertEqual([s['research'][contract.GAIANS]['owned_tech_ids'] for s in self.states[:5]],
                         [[6], [6], [6, 12], [6, 12], [6, 12]])
        context = [s['technology_context'] for s in self.states]
        self.assertEqual([c['research_ranking'][contract.GAIANS] for c in context], [0, 0, 2, 4, 4, 4, 4, 4])
        self.assertEqual([c['editor_active'] for c in context], [False, True, True, True, False, False, False, False])
        self.assertEqual([c['editor_use_marked'] for c in context], [False, True, True, True, True, True, True, True])
        row = self.states[1]['ecology_presentation']['elements']['selected-row']
        self.assertEqual(row, {'bounds': [126, 365, 875, 381], 'measurement': 'painted-control', 'selected': True})
        self.assertEqual(self.states[2]['ecology_presentation']['elements']['technology']['bounds'],
                         [291, 136, 732, 175])
        self.assertEqual(self.states[3]['ecology_presentation']['elements']['status']['label'], 'DISCOVERED')

    def test_original_positive_damage_returns_accumulate_and_match_the_display(self):
        events = self.trace['events']
        self.assertEqual(len(events), 14)
        self.assertEqual([row['damage'] for row in events if row['kind'] == 'mineral-damage-write'], [27, 27, 27, 39])
        self.assertEqual([row['damage'] for row in events if row['kind'] == 'minerals-return'], [1, 1, 1, 1])
        self.assertEqual([(row['damage'], row['ecology_accumulator']) for row in events[-2:]], [(1, 0), (1, 1)])
        self.assertTrue(all(row['clean_minerals_modifier'] == 0 for row in events))
        ecology = self.states[-1]['ecology']
        self.assertEqual(ecology['terrain']['fungus_tiles'], [])
        self.assertEqual(ecology['cities'][contract.CITY]['damage'], 1)
        self.assertEqual(self.states[-1]['mineral_ecology_city']['resources']['mask'], 575)
        paint = self.states[-1]['ecology_presentation']['elements']
        self.assertEqual(paint['damage-caption']['bounds'], [183, 488, 257, 499])
        self.assertEqual(paint['damage-value'], {'label': '1', 'bounds': [265, 488, 270, 497],
                                                'measurement': 'glyph-pixels'})
        self.assertEqual(paint['minerals-intake-and-consumption']['label'], '037 - 000')

    def test_guards_reject_unobserved_rank_mutation_response_and_display(self):
        events = self.trace['events']
        wrong = deepcopy(self.points)
        wrong[2]['state']['technology_context']['research_ranking'][contract.GAIANS] = 4
        with self.assertRaisesRegex(ProtocolError, 'ownership and native ranking chronology'):
            contract.normalize(wrong, self.fixture, events, self.baseline)
        wrong_events = deepcopy(events)
        wrong_events[-1]['ecology_accumulator'] = 0
        with self.assertRaisesRegex(ProtocolError, 'final accumulation'):
            contract.normalize(self.points, self.fixture, wrong_events, self.baseline)
        wrong = deepcopy(self.points)
        wrong[-1]['state']['ecology_presentation']['elements']['damage-value']['label'] = '0'
        with self.assertRaisesRegex(ProtocolError, 'does not confirm the awarded technology'):
            contract.normalize(wrong, self.fixture, events, self.baseline)


if __name__ == '__main__':
    unittest.main()
