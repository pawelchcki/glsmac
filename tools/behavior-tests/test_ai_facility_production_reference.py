from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_facility_production_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-facility-production.json'
PRIOR = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-pods.json'
ROSTER = {f'player:{index}' for index in range(1, 8)}


class AIFacilityProductionReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.history = {point['state']['turn']: point['state'] for point in self.points}
        self.trace = self.history[17]['university_facility_trace']
        self.events = self.trace['events']

    def test_two_repeats_agree_with_the_independent_opening_reference(self):
        prior = read_json(PRIOR)
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-facility-production-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], prior['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(list(self.history), [1, 12, 13, 14, 16, 17])
        for state in self.history.values():
            self.assertEqual({player['id'] for player in state['players']}, ROSTER)
            self.assertEqual(set(state['research']), ROSTER)
            self.assertEqual(set(state['energy_credits']), ROSTER)
            self.assertEqual({base['owner'] for base in state['bases']}, ROSTER)
            self.assertEqual({unit['owner'] for unit in state['units']}, ROSTER)
        shared = [point['state'] for point in prior['observations'][0]['output']['checkpoints']
                  if point['state']['turn'] in self.history]
        self.assertEqual([state['turn'] for state in shared], [1, 12, 13, 14])
        for state in shared:
            actual = self.history[state['turn']]
            extras = {'energy_credits', 'university_facility', 'university_facility_trace'}
            self.assertEqual({key: value for key, value in actual.items() if key not in extras}, state)

    def test_tanks_are_selected_and_committed_inside_production(self):
        self.assertEqual(len(self.events), 26)
        self.assertEqual((self.trace['owner'], self.trace['base']), (contract.UNIVERSITY, 'base:player:3:12:8:0'))
        self.assertEqual(self.trace['scout_birth_native_slot'], 14)
        self.assertEqual(([row['kind'] for row in self.events[5:10]]), [*contract.QUEUES, 'production-return'])
        self.assertEqual([row['project']['id'] for row in self.events[5:10]], [2, 2, 2, -3, -3])
        self.assertEqual([row['minerals'] for row in self.events[:10]], [8, 11, 11, 11, 11, 1, 1, 1, 1, 1])
        self.assertEqual(self.events[6]['selected'], {'id': -3, 'name': 'recycling-tanks'})
        self.assertEqual(self.events[6]['selected'], self.events[7]['selected'])
        new_scout, = [unit for unit in self.history[13]['units'] if unit['native_slot'] == 14]
        self.assertEqual((new_scout['owner'], new_scout['home_base'], new_scout['prototype']),
                         (contract.UNIVERSITY, self.trace['base'], 'scout-patrol'))

    def test_formers_replace_unbuilt_tanks_after_production_and_keep_minerals(self):
        self.assertEqual(self.trace['watched_facility_byte_writes'], 0)
        self.assertEqual({row['facility_bits_0_7'] for row in self.events}, {2})
        for turn, project, minerals in ((13, -3, 1), (14, -3, 4), (16, -3, 10), (17, 1, 13)):
            world = self.history[turn]
            city = contract.university_city(world)
            self.assertEqual((city['project']['id'], city['resources']['minerals']), (project, minerals))
            self.assertEqual(world['university_facility'], {'id': 3, 'name': 'recycling-tanks', 'base': city['id'],
                                                           'facility_bits_0_7': 2, 'installed': False})
        last = self.events[-5:]
        self.assertEqual([row['kind'] for row in last], ['production-return', *contract.QUEUES])
        self.assertEqual([row['minerals'] for row in last], [13] * 5)
        self.assertEqual([row['project']['id'] for row in last], [-3, -3, -3, -3, 1])
        for index, row in enumerate(self.events):
            if row['kind'] == 'selection-entry':
                group = self.events[index:index + 4]
                self.assertEqual(len({event['energy_credits'] for event in group}), 1)

    def raw_rows(self):
        rows = []
        for event in self.events:
            row = {key: value for key, value in event.items() if key not in {'project', 'selected'}}
            row.update(owner=3, x=12, y=8, project_id=event['project']['id'])
            if 'selected' in event:
                row['selected'] = event['selected']['id']
            rows.append(row)
        return rows

    def test_rejects_an_omitted_event_or_wrong_queue_owner_project_and_bank(self):
        rows = self.raw_rows()
        self.assertEqual(contract.normalize_events(rows, self.points), self.trace)
        with self.assertRaisesRegex(ProtocolError, 'chronology changed'):
            contract.normalize_events(rows[:5] + rows[6:], self.points)
        for field, value, message in (('owner', 2, 'verified native fields'),
                                      ('selected', 1, 'paired native queue'),
                                      ('energy_credits', 18, 'paired native queue')):
            with self.subTest(field=field):
                malformed = deepcopy(rows)
                malformed[7][field] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize_events(malformed, self.points)
        for name, value in (('installed', True), ('facility_bits_0_7', 10)):
            with self.subTest(name=name):
                altered = deepcopy(self.points)
                altered[-1]['state']['university_facility'][name] = value
                with self.assertRaisesRegex(ProtocolError, 'all-player checkpoints'):
                    contract.normalize_events(rows, altered)


if __name__ == '__main__':
    unittest.main()
