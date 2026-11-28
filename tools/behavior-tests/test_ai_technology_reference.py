from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_technology_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-technology.json'
UNIVERSITY = 'player:3'
INFO = {'id': 2, 'name': 'Information Networks'}
PHYSICS = {'id': 3, 'name': 'Applied Physics'}
PLANETARY = {'id': 32, 'name': 'Planetary Networks'}


class AITechnologyReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        points = validate_reference_output(output, case['input'])
        self.history = {point['id']: point['state'] for point in points}
        self.events = self.history['year-2103']['university_research_trace']['events']

    def test_five_repeat_backed_world_checkpoints_match_independent_opening(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], 'ai-technology-v1')
        self.assertEqual(self.record['reference']['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(self.record['reference']['adapter_sha256'], r'^[a-f0-9]{64}$')
        earlier, = read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-opening-turns.json')['observations']
        stable_world = {point: {key: value for key, value in state.items() if key != 'university_research_trace'}
                        for point, state in self.history.items()}
        self.assertEqual(stable_world, {point['id']: point['state'] for point in earlier['output']['checkpoints']})
        self.assertEqual(len(stable_world), 5)

    def test_setup_and_round_one_ownership_writes_have_distinct_call_paths(self):
        self.assertEqual(len(self.events), 12)
        self.assertEqual({event['owner'] for event in self.events}, {UNIVERSITY})
        startup = self.events[:3]
        self.assertEqual([event['kind'] for event in startup], ['acquisition-entry', 'ownership-write', 'acquisition-return'])
        self.assertEqual([(event['source'], event['turn'], event['active'], event['technology']) for event in startup],
                         [('setup-player', 0, None, INFO)] * 3)
        self.assertEqual([event['research']['owned_tech_ids'] for event in startup], [[], [2], [2]])
        first_round = self.events[3:10]
        self.assertEqual([event['kind'] for event in first_round], [
            'advance-entry', 'selection-entry', 'selection-return', 'acquisition-entry',
            'ownership-write', 'acquisition-return', 'advance-return',
        ])
        self.assertEqual({event['active'] for event in first_round}, {UNIVERSITY})
        self.assertEqual({event['turn'] for event in first_round}, {1})
        self.assertEqual(first_round[0]['free_selection_count'], 1)
        self.assertEqual([event.get('technology') for event in first_round], [None, None] + [PHYSICS] * 5)
        self.assertEqual([event['research']['target_id'] for event in first_round], [-1, -1, 3, -1, -1, -1, -1])
        self.assertEqual([event['research']['owned_tech_ids'] for event in first_round], [[2]] * 4 + [[2, 3]] * 3)
        self.assertEqual({event['research']['accumulated'] for event in startup + first_round}, {0})

    def test_second_round_selects_a_target_and_leaves_ownership_unchanged(self):
        entry, returned = self.events[10:12]
        self.assertEqual([(event['kind'], event['source'], event['turn']) for event in (entry, returned)],
                         [('selection-entry', 'tech-research', 2), ('selection-return', 'tech-research', 2)])
        self.assertEqual(entry['research'], {'owned_tech_ids': [2, 3], 'target_id': -1, 'accumulated': 2})
        self.assertEqual(returned['technology'], PLANETARY)
        self.assertEqual(returned['research'], {'owned_tech_ids': [2, 3], 'target_id': 32, 'accumulated': 2})
        self.assertEqual(returned['research'], self.history['year-2103']['research'][UNIVERSITY])

    def raw_events(self):
        rows = []
        for event in self.events:
            research = event['research']
            row = dict(kind=event['kind'], source=event['source'], turn=event['turn'], active=3 if event['active'] else 0,
                       owned=research['owned_tech_ids'], accumulated=research['accumulated'], target=research['target_id'])
            if 'technology' in event:
                key = 'result' if event['kind'] in ('selection-return', 'advance-return') else 'tech'
                row[key] = event['technology']['id']
            if 'free_selection_count' in event:
                row['free_selection_count'] = event['free_selection_count']
            if 'other_faction_slot' in event:
                row.update(other_faction=event['other_faction_slot'], share=event['share_flag'])
            rows.append(row)
        return rows

    def test_normalizer_rejects_wrong_ownership_and_broken_selection_chain(self):
        rows = self.raw_events()
        names = {tech['id']: tech['name'] for tech in (INFO, PHYSICS, PLANETARY)}
        self.assertEqual(contract.normalize_events(rows, self.history, names), self.events)
        changed = deepcopy(rows)
        changed[7]['owned'] = [2, 3, 4]
        with self.assertRaisesRegex(ProtocolError, 'verified ownership change'):
            contract.normalize_events(changed, self.history, names)
        changed = deepcopy(rows)
        changed[5]['result'] = 32
        with self.assertRaisesRegex(ProtocolError, 'did not feed'):
            contract.normalize_events(changed, self.history, names)
        with self.assertRaisesRegex(ProtocolError, 'call order'):
            contract.normalize_events(rows[:6] + rows[7:], self.history, names)


if __name__ == '__main__':
    unittest.main()
