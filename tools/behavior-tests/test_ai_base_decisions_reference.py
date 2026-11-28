from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_base_decisions_contract as decisions, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-base-decisions.json'
BASE_ORDER = [2, 3, 4, 5, 6, 7, 1]
SCOUT = {'id': 2, 'name': 'scout-patrol'}
POD = {'id': 0, 'name': 'colony-pod'}
FORMERS = {'id': 1, 'name': 'formers'}
UPKEEP = ['production-entry', 'production-return']
DECISION = ['selection-entry', 'selection-return', 'commit-entry', 'commit-return']


class AIBaseDecisionsReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(decisions.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        points = validate_reference_output(output, case['input'])
        self.before, self.after = [point['state'] for point in points]
        self.events = self.after['production_trace']['events']
        self.bases = {base['id']: base for base in self.before['bases']}

    def test_repeated_reference_uses_pinned_original_and_versioned_recorder(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-base-decisions-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')

    def test_all_player_world_agrees_with_independent_first_round_trace(self):
        path = DIRECTORY / 'observations/smacx-gog-2.0-ai-first-round-order.json'
        earlier, = read_json(path)['observations']
        before, after = [point['state'] for point in earlier['output']['checkpoints']]
        sole_turn_fields = {'turn_trace', 'production_trace'}
        stable_world = {key: value for key, value in self.after.items() if key not in sole_turn_fields}
        self.assertEqual(self.before, before)
        self.assertEqual(stable_world, {key: value for key, value in after.items() if key not in sole_turn_fields})

    def test_all_rivals_choose_and_commit_the_native_return_value(self):
        expected_order = [(slot, kind) for slot in BASE_ORDER
                          for kind in UPKEEP + DECISION * (0 if slot == 1 else 2 if slot == 3 else 1)]
        self.assertEqual([(int(event['owner'].split(':')[1]), event['kind']) for event in self.events], expected_order)
        for slot in BASE_ORDER:
            owner = f'player:{slot}'
            events = [event for event in self.events if event['owner'] == owner]
            initial, = [base for base in self.before['bases'] if base['owner'] == owner]
            settled, = [base for base in self.after['bases'] if base['owner'] == owner]
            self.assertEqual({event['base'] for event in events}, {initial['id'], settled['id']})
            self.assertEqual({event['turn'] for event in events}, {2 if slot == 1 else 1})
            self.assertEqual([event['minerals'] for event in events], [9, 10] if slot == 1 else [5] + [6] * (len(events) - 1))
            self.assertEqual(events[1]['return_code'], 0)
            if slot == 1:
                self.assertEqual([event['project'] for event in events], [FORMERS] * 2)
                continue
            self.assertEqual([event['project'] for event in events], [SCOUT] * 5 + [POD] * (len(events) - 5))
            self.assertEqual([event['selected_project'] for event in events if 'selected_project' in event],
                             [POD] * (4 if slot == 3 else 2))
            self.assertEqual(events[-1]['project'], settled['project'])

    def raw_events(self):
        rows = []
        for event in self.events:
            base = self.bases[event['base']]
            row = dict(kind=event['kind'], turn=event['turn'], owner=int(event['owner'].split(':')[1]),
                       x=base['x'], y=base['y'], minerals=event['minerals'], project_id=event['project']['id'])
            if 'return_code' in event:
                row['result'] = event['return_code']
            if 'selected_project' in event:
                row['selected'] = event['selected_project']['id']
            rows.append(row)
        return rows

    def test_normalizer_rejects_missing_boundaries_and_false_owner_or_result(self):
        raw = self.raw_events()
        self.assertEqual(decisions.normalize_events(raw, self.before, self.after), self.events)
        changed = deepcopy(raw)
        changed[3]['selected'] = 2
        with self.assertRaisesRegex(ProtocolError, 'not forwarded'):
            decisions.normalize_events(changed, self.before, self.after)
        changed = deepcopy(raw)
        changed[4]['x'] = 3
        with self.assertRaisesRegex(ProtocolError, 'changed the observed base'):
            decisions.normalize_events(changed, self.before, self.after)
        changed = deepcopy(raw)
        changed[4]['owner'] = 3
        with self.assertRaisesRegex(ProtocolError, 'complete faction order'):
            decisions.normalize_events(changed, self.before, self.after)
        with self.assertRaisesRegex(ProtocolError, 'ordered upkeep or decision boundary'):
            decisions.normalize_events(raw[:4] + raw[5:], self.before, self.after)


if __name__ == '__main__':
    unittest.main()
