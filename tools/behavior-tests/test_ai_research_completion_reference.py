from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_research_completion_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-research-completion.json'
UNIVERSITY = 'player:3'
NETWORKS = {'id': 32, 'name': 'Planetary Networks'}
BIOGENETICS = {'id': 0, 'name': 'Biogenetics'}


class AIResearchCompletionReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.before, self.after = [point['state'] for point in self.points[-2:]]
        self.trace = self.after['university_research_completion']
        self.events = self.trace['events']

    def test_two_runs_match_all_seven_year_checkpoints_of_independent_opening(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-research-completion-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        baseline = read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-later-opening-turns.json')
        baseline_points = baseline['observations'][0]['output']['checkpoints'][:7]
        actual = [{'id': point['id'], 'after_action': point['after_action'],
                   'state': {key: value for key, value in point['state'].items()
                             if key != 'university_research_completion'}} for point in self.points]
        self.assertEqual(actual, baseline_points)
        self.assertEqual([point['state']['turn'] for point in self.points], list(range(1, 8)))

    def test_base_contribution_crosses_the_runtime_threshold_before_advancing(self):
        entry, comparison, advance = self.events[:3]
        self.assertEqual([event['kind'] for event in (entry, comparison, advance)],
                         ['research-entry', 'threshold-test', 'advance-entry'])
        self.assertEqual(self.trace['base'], 'base:player:3:12:8:0')
        self.assertEqual((self.trace['base_labs_contribution'], self.trace['required_labs'],
                          self.trace['remaining_at_entry']), (3, 10, 1))
        self.assertEqual(entry['research'], {'accumulated': 9, 'target_id': 32, 'owned_tech_ids': [2, 3]})
        self.assertEqual(comparison['research'], {'accumulated': 12, 'target_id': 32, 'owned_tech_ids': [2, 3]})
        self.assertEqual(advance['research'], comparison['research'])
        self.assertEqual({(event['turn'], event['active'], event['owner']) for event in self.events},
                         {(6, UNIVERSITY, UNIVERSITY)})

    def test_acquisition_resets_labs_and_selects_biogenetics_inside_the_same_call(self):
        self.assertEqual([event['kind'] for event in self.events[3:]], [
            'acquisition-entry', 'ownership-write', 'acquisition-return', 'advance-return',
            'labs-reset', 'selection-entry', 'selection-return', 'research-return',
        ])
        self.assertEqual([event['technology'] for event in self.events[3:7]], [NETWORKS] * 4)
        self.assertEqual(self.events[9]['technology'], BIOGENETICS)
        self.assertEqual([event['research']['accumulated'] for event in self.events], [9] + [12] * 6 + [0] * 4)
        self.assertEqual([event['research']['target_id'] for event in self.events], [32] * 3 + [-1] * 6 + [0] * 2)
        self.assertEqual([event['research']['owned_tech_ids'] for event in self.events], [[2, 3]] * 4 + [[2, 3, 32]] * 7)
        self.assertEqual(self.events[-1]['research'], self.after['research'][UNIVERSITY])

    def raw_events(self):
        rows = []
        for event in self.events:
            research = event['research']
            row = dict(kind=event['kind'], turn=event['turn'], active=3, accumulated=research['accumulated'],
                       target=research['target_id'], owned=research['owned_tech_ids'])
            if event['kind'] == 'research-entry':
                row.update(contribution=self.trace['base_labs_contribution'], x=12, y=8)
            if event['kind'] == 'threshold-test':
                row['required'] = self.trace['required_labs']
            if 'technology' in event:
                key = 'result' if event['kind'] in ('advance-return', 'selection-return') else 'tech'
                row[key] = event['technology']['id']
            rows.append(row)
        return rows

    def test_guard_rejects_bad_threshold_missing_write_and_unretained_selection(self):
        rows = self.raw_events()
        names = {tech['id']: tech['name'] for tech in (NETWORKS, BIOGENETICS)}
        self.assertEqual(contract.normalize_events(rows, self.before, self.after, names), self.trace)
        changed = deepcopy(rows)
        changed[1]['required'] = 13
        with self.assertRaisesRegex(ProtocolError, 'completion threshold'):
            contract.normalize_events(changed, self.before, self.after, names)
        with self.assertRaisesRegex(ProtocolError, 'call sequence'):
            contract.normalize_events(rows[:4] + rows[5:], self.before, self.after, names)
        changed = deepcopy(rows)
        changed[9]['target'] = -1
        with self.assertRaisesRegex(ProtocolError, 'install the observed next target'):
            contract.normalize_events(changed, self.before, self.after, names)


if __name__ == '__main__':
    unittest.main()
