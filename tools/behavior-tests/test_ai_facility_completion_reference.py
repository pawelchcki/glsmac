from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_facility_completion_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-facility-completion.json'
PRIOR = DIRECTORY / 'observations/smacx-gog-2.0-ai-facility-production.json'


class AIFacilityCompletionReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.states = {point['id']: point['state'] for point in self.points}
        self.final = self.states['year-2114']
        self.trace = self.final['university_facility_installation']
        self.events = self.trace['events']

    def test_repeat_two_and_independent_natural_prefix_cover_all_seven_factions(self):
        prior = read_json(PRIOR)
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-facility-completion-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], prior['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        for state in self.states.values():
            self.assertEqual({faction['id'] for faction in state['players']}, contract.ROSTER)
            self.assertEqual(set(state['research']), contract.ROSTER)
            self.assertEqual(set(state['energy_credits']), contract.ROSTER)
            self.assertEqual({base['owner'] for base in state['bases']}, contract.ROSTER)
            self.assertEqual({unit['owner'] for unit in state['units']}, contract.ROSTER)
        natural = {point['id']: point['state'] for point in prior['observations'][0]['output']['checkpoints']}
        for label in ('first-city', 'year-2113'):
            state = {key: value for key, value in self.states[label].items() if key != 'university_intake'}
            self.assertEqual(state, natural[label])
        self.assertEqual(contract.settled_facility(natural['year-2114']), (-3, 4, 2, False))
        self.assertEqual(contract.settled_facility(self.final), (0, 2, 10, True))

    def test_only_the_declared_mineral_field_changes_before_the_original_turn(self):
        staged = self.fixture['university_minerals']
        self.assertEqual(staged, {'base': [12, 8], 'before': 1, 'after': 35, 'project_id': -3, 'turn': 13})
        before = deepcopy(self.states['held-before-mineral-input'])
        contract.previous.university_city(before)['resources']['minerals'] = staged['after']
        self.assertEqual(before, self.states['after-mineral-input'])

    def test_original_debit_and_facility_write_precede_colony_pod_queue_commit(self):
        self.assertEqual(tuple(row['kind'] for row in self.events), contract.EVENT_ORDER)
        self.assertEqual((self.trace['owner'], self.trace['base'], self.trace['facility_id'], self.trace['facility_location']),
                         ('player:3', 'base:player:3:12:8:0', 3, [12, 8]))
        entry, checked, debit, installed = self.events[:4]
        self.assertEqual([entry['minerals'], checked['minerals'], checked['required_minerals'], debit['minerals']],
                         [35, 38, 36, 2])
        self.assertEqual([row['facility_bits_0_7'] for row in self.events], [2, 2, 2] + [10] * 6)
        self.assertEqual(installed['mask'], 8)
        self.assertEqual(self.events[5]['selected'], {'id': 0, 'name': 'colony-pod'})
        self.assertEqual(self.events[5]['selected'], self.events[6]['selected'])
        self.assertEqual(self.events[7]['project'], {'id': 0, 'name': 'colony-pod'})
        self.assertEqual({row['energy_credits'] for row in self.events}, {0})

    def test_all_three_intake_changes_appear_by_the_next_selection_return(self):
        initial = {'nutrients': 5, 'minerals': 3, 'energy': 2}
        after = {'nutrients': 6, 'minerals': 4, 'energy': 3}
        self.assertEqual(self.states['after-mineral-input']['university_intake'], initial)
        self.assertEqual(self.final['university_intake'], after)
        self.assertEqual([tuple(row[key] for key in contract.INTAKE_FIELDS) for row in self.events],
                         [(5, 3, 2)] * 5 + [(6, 4, 3)] * 4)

    def raw_rows(self):
        rows = []
        for event in self.events:
            row = {key: value for key, value in event.items() if key not in {'project', 'selected'}}
            row.update(owner=3, x=12, y=8, project_id=event['project']['id'])
            if 'selected' in event:
                row['selected'] = event['selected']['id']
            rows.append(row)
        return rows

    def test_rejects_wrong_cost_facility_mask_project_or_additional_fixture_changes(self):
        rows = self.raw_rows()
        self.assertEqual(contract.normalize_events(rows, self.points), self.trace)
        for index, field, value, message in ((1, 'required_minerals', 35, 'observed threshold'),
                                             (3, 'mask', 4, 'bit transition'),
                                             (6, 'selected', -3, 'queue change'),
                                             (7, 'energy_intake', 2, 'settled measurements')):
            with self.subTest(field=field):
                corrupted = deepcopy(rows)
                corrupted[index][field] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize_events(corrupted, self.points)
        with self.assertRaisesRegex(ProtocolError, 'chronology changed'):
            contract.normalize_events(rows[:2] + rows[3:], self.points)
        corrupted = deepcopy(self.points)
        corrupted[3]['state']['energy_credits']['player:4'] += 1
        with self.assertRaisesRegex(ProtocolError, 'changed another observed field'):
            contract.normalize_events(rows, corrupted)


if __name__ == '__main__':
    unittest.main()
