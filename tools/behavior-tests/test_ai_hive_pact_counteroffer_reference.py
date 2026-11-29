from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_pact_counteroffer_contract as contract, ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-pact-counteroffer.json'


class HivePactCounterofferReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        accepted = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.fixtures = [], [], [], []
        for case in suite['cases']:
            output = accepted[case['id']]
            validate_reference_output(output, case['input'])
            self.rows.append({'output': output})
            self.points.append(output['checkpoints'])
            self.states.append({row['id']: row['state'] for row in output['checkpoints']})
            self.fixtures.append(case['input']['fixture'])

    def test_repeat_two_has_the_same_known_contact_treaty_and_all_player_prefix(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['treaty_record_sha256'], sha256(contract.ACCEPTANCE_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], offer='threat'), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [10, 10])
        contract.compare_cases(self.rows)
        old = read_json(contract.ACCEPTANCE_RECORD)['observations'][0]['output']['trace'][2]
        for points, states, fixture in zip(self.points, self.states, self.fixtures, strict=True):
            initial = states['initial-known-contact']['diplomacy']['relationships']
            further = states['treaty-further-business']
            self.assertEqual(contract.bilateral(initial), [8, 8])
            self.assertEqual(contract.bilateral(further['diplomacy']['relationships']), [contract.TREATY] * 2)
            self.assertEqual(further['diplomacy'], old['state']['diplomacy'])
            self.assertEqual(contract.physical(further),
                             {key: value for key, value in old['state'].items() if key not in {'diplomacy', 'diplomacy_ui'}})
            self.assertEqual(contract.normalize(points, fixture), states['returned-to-map']['pact_counteroffer'])
            for state in states.values():
                self.assertEqual({row['id'] for row in state['players']}, contract.bloom.ROSTER)
                self.assertEqual(set(state['diplomacy']['relationships']), contract.bloom.ROSTER)

    def test_original_threat_changes_friction_and_patience_but_preserves_treaty(self):
        goodwill, threat = self.states
        for group, phases, expected in (
            (goodwill, ('goodwill-response', 'goodwill-further-business', 'returned-to-map'), [(7, 0), (7, 1), (7, 1)]),
            (threat, ('threat-response', 'threat-farewell', 'returned-to-map'), [(9, 3), (9, 4), (9, 4)]),
        ):
            actual = []
            for phase in phases:
                diplomacy = group[phase]['diplomacy']
                hive = diplomacy['relationships']['player:2']
                actual.append((hive['friction'][1], hive['patience'][1]))
            self.assertEqual(actual, expected)
            final = group['returned-to-map']['diplomacy']
            self.assertEqual((final['modal'], final['session']), (0, 0))
            statuses = contract.bilateral(final['relationships'])
            self.assertEqual(statuses, [0x8900020E, 0x8900020E])
            self.assertEqual([word & 0x13 for word in statuses], [2, 2])

    def test_original_six_choice_slates_highlight_and_responses_are_measured(self):
        goodwill, threat = self.states
        menu = goodwill['proposal-menu']['pact_presentation']['paint']
        self.assertEqual([row['id'] for row in menu['choices']], contract.PROPOSALS)
        self.assertEqual(menu['choices'][2]['bounds'], [211, 349, 808, 369])
        for group, phase, selected, response in (
            (goodwill, 'goodwill-selected', 1, 'goodwill-response'),
            (threat, 'threat-selected', 3, 'threat-response'),
        ):
            view = group[phase]['pact_presentation']
            self.assertEqual(view['native_geometry']['native_list'], {'count': 6, 'selected': selected})
            self.assertEqual([row['id'] for row in view['paint']['choices']], contract.COUNTEROFFERS)
            row, = [row for row in view['paint']['choices'] if row['highlighted']]
            self.assertEqual(row['index'], selected)
            reply = group[response]['pact_presentation']
            self.assertEqual(reply['paint']['choices'], [])
            self.assertEqual(reply['paint']['ok'], [211, 505, 811, 525])
        self.assertEqual(threat['threat-selected']['pact_presentation']['paint']['choices'][3]['bounds'], [211, 371, 808, 391])
        self.assertEqual(threat['threat-response']['pact_presentation']['paint']['title']['label'], 'HIVE - AMBIVALENT')
        self.assertEqual(goodwill['goodwill-response']['pact_presentation']['paint']['title']['label'], 'HIVE - NONCOMMITTAL')

    def test_guard_rejects_an_unrelated_relationship_edit_or_false_focus(self):
        fixture = self.fixtures[1]
        wrong = deepcopy(self.points[1])
        end = wrong[-1]['state']['diplomacy']['relationships']
        end['player:7']['status'][4] ^= 16
        with self.assertRaisesRegex(ProtocolError, 'relationship counters or status'):
            contract.normalize(wrong, fixture)
        wrong = deepcopy(self.points[1])
        state = next(row['state'] for row in wrong if row['id'] == 'threat-selected')
        state['pact_presentation']['native_geometry']['native_list']['selected'] = 1
        with self.assertRaisesRegex(ProtocolError, 'choice stack'):
            contract.normalize(wrong, fixture)
