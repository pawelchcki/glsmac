from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_base_capture_contract as base
from state_trace import ai_base_capture_elimination_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


RECORD = Path(__file__).with_name('state_trace') / 'observations/smacx-gog-2.0-ai-base-capture-elimination.json'


class AIBaseCaptureEliminationReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        output = outputs[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.fixture = case['input']['fixture']
        self.baseline = read_json(contract.BASELINE)
        self.control = contract.baseline_world(self.baseline)
        self.states = [point['state'] for point in self.points]
        self.trace = self.states[-1]['elimination_trace']
        self.events = self.trace['capture_events']

    def test_repeat_records_the_real_rule_clicks_and_only_one_changed_checkbox(self):
        self.assertEqual(self.record['repeat'], 2)
        runtime = self.record['reference']
        self.assertEqual(runtime['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(runtime['profile'], 'ai-base-capture-elimination-v1')
        self.assertEqual(runtime['map_sha256'], self.baseline['reference']['map_sha256'])
        self.assertEqual(runtime['assets_sha256'], self.baseline['reference']['assets_sha256'])
        self.assertRegex(runtime['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.trace['baseline_adapter_sha256'], self.baseline['reference']['adapter_sha256'])
        rule = self.states[0]['rule_editor']
        contract.validate_rule(rule)
        before, after = rule['before'], rule['after']
        self.assertEqual([i for i, pair in enumerate(zip(before['checked_rows'], after['checked_rows'])) if pair[0] != pair[1]], [5])
        self.assertEqual(before['do-or-die']['checkbox_bounds'], [353, 428, 371, 446])
        self.assertEqual(after['do-or-die']['label_bounds'], [378, 432, 671, 446])
        self.assertEqual(after['ok']['bounds'], [571, 728, 786, 748])
        self.assertEqual([state['capture_context']['rules_bits'] for state in self.states], [6671] * 7)
        self.assertEqual(self.control[0]['capture_context']['rules_bits'], 6670)

    def test_same_native_capture_has_different_last_faction_outcomes(self):
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events, self.baseline), self.trace)
        original = self.control[-1]['capture_trace']['capture_events']
        self.assertEqual(original[:2], self.events[:2])
        self.assertEqual(len(original), 16)
        self.assertEqual(len(self.events), 14)
        self.assertEqual(original[2]['alive_mask'], 255)
        self.assertEqual(self.events[2]['alive_mask'], 247)
        self.assertEqual(original[2]['unit_count'], 10)
        self.assertEqual(self.events[2]['unit_count'], 6)
        self.assertEqual(original[2]['city'], self.events[2]['city'])
        self.assertEqual(original[2]['treasury'], self.events[2]['treasury'])
        self.assertEqual([event['turn'] for event in original if event.get('faction') == 3], [1, 2])
        self.assertFalse(any(event.get('faction') == 3 for event in self.events))
        for state in self.states[3:]:
            self.assertEqual({p['id'] for p in state['players']}, base.ROSTER)
            self.assertEqual([p['id'] for p in state['players'] if not p['alive']], [base.UNIVERSITY])
            self.assertNotIn(base.UNIVERSITY, {row['owner'] for row in state['units'] + state['bases']})
            self.assertEqual(base.city_at_target(state)['owner'], base.HIVE)
        self.assertEqual([len(state['units']) for state in self.states], [7, 7, 7, 6, 6, 6, 6])

    def test_rendered_capture_notice_changes_its_message_at_the_measured_locations(self):
        restart = self.control[3]['restart_dialog']['elements']
        eliminated = self.states[3]['elimination_dialog']['elements']
        self.assertEqual([restart[key] for key in ('caption', 'illustration', 'ok')],
                         [eliminated[key] for key in ('caption', 'illustration', 'ok')])
        self.assertEqual(eliminated['report-line-1']['bounds'], [388, 293, 812, 308])
        self.assertEqual(eliminated['report-line-2']['bounds'], [389, 313, 609, 328])
        self.assertEqual(eliminated['report-line-2']['label'], 'BEEN CAPTURED AND INTERROGATED.')
        self.assertEqual(restart['report-line-2']['label'], 'STAFF HAVE ESCAPED IN A COLONY POD.')
        self.assertEqual({(u['x'], u['y']) for u in self.control[3]['units'] if u['owner'] == base.UNIVERSITY}, {(32, 62)})
        site = next(tile for tile in self.states[3]['capture_context']['tiles'] if (tile['x'], tile['y']) == (32, 62))
        self.assertEqual((site['items'], site['visible_mask']), (0, 0))

    def test_later_pair_retains_observed_research_and_relationship_differences(self):
        later = self.states[-1]
        self.assertEqual(later['research']['player:3']['owned_tech_ids'], [2])
        self.assertEqual(self.control[-1]['research']['player:3']['owned_tech_ids'], [0, 2])
        self.assertEqual((later['research']['player:5']['target_id'], later['research']['player:7']['target_id']), (4, 6))
        self.assertEqual((self.control[-1]['research']['player:5']['target_id'], self.control[-1]['research']['player:7']['target_id']), (3, 4))
        for state, control in zip(self.states[5:], self.control[5:], strict=True):
            actual = state['capture_context']
            prior = control['capture_context']
            changed = [a[:2] for a, b in zip(actual['relations'], prior['relations'], strict=True) if a != b]
            self.assertEqual(changed, [[2, 3], [3, 2], [3, 4], [4, 3]])
            self.assertEqual(actual['treasuries'], prior['treasuries'])

    def test_guard_rejects_a_forged_rule_restart_notice_or_enemy_turn(self):
        points = deepcopy(self.points)
        points[0]['state']['rule_editor']['after']['checked_rows'][6] = True
        with self.assertRaisesRegex(ProtocolError, 'changed another checkbox'):
            contract.normalize(points, self.fixture, self.events, self.baseline)
        points = deepcopy(self.points)
        points[-1]['state']['players'][2]['alive'] = True
        with self.assertRaisesRegex(ProtocolError, 'beyond the observed restart comparison'):
            contract.normalize(points, self.fixture, self.events, self.baseline)
        points = deepcopy(self.points)
        points[3]['state']['elimination_dialog']['elements']['ok']['bounds'] = [182, 421, 840, 441]
        with self.assertRaisesRegex(ProtocolError, 'frame or control disagreed'):
            contract.normalize(points, self.fixture, self.events, self.baseline)
        events = deepcopy(self.events)
        events.insert(3, self.control[-1]['capture_trace']['capture_events'][3])
        with self.assertRaisesRegex(ProtocolError, 'skipped enemy turns'):
            contract.normalize(self.points, self.fixture, events, self.baseline)


if __name__ == '__main__':
    unittest.main()
