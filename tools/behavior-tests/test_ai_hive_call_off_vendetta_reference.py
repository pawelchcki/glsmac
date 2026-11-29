from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_call_off_vendetta_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-call-off-vendetta.json'


class HiveCallOffVendettaReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        accepted = validate_observations(self.record, suite)
        self.points, self.states, self.fixtures, self.outputs = {}, {}, {}, []
        for case in suite['cases']:
            fixture = case['input']['fixture']
            branch = fixture['variant']
            output = accepted[case['id']]
            validate_reference_output(output, case['input'])
            self.fixtures[branch] = fixture
            self.points[branch] = output['checkpoints']
            self.states[branch] = {row['id']: row['state'] for row in self.points[branch]}
            self.outputs.append({'output': output})

    def test_two_repeats_per_branch_match_the_verified_treaty_and_same_target(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['treaty_record_sha256'], sha256(contract.TREATY_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual([len(self.points[branch]) for branch in contract.VARIANTS], [10, 10])
        contract.compare_cases(self.outputs)
        prior = read_json(contract.TREATY_RECORD)['observations'][0]['output']['trace'][2]['state']
        for branch, states in self.states.items():
            self.assertEqual(states['treaty-further-business']['diplomacy'], prior['diplomacy'])
            normalized = contract.normalize(self.points[branch], self.fixtures[branch])
            self.assertEqual(normalized, states['returned-to-map']['call_off_vendetta'])
        plain = self.fixtures['plain-vendetta']['third_party_relations']
        extra = self.fixtures['extra-word']['third_party_relations']
        different = [(row_a, row_b) for row_a, row_b in zip(plain, extra, strict=True) if row_a != row_b]
        self.assertEqual(different, [({'from': 2, 'to': 3, 'prior_status': 0, 'initial_status': 24},
                                      {'from': 2, 'to': 3, 'prior_status': 0, 'initial_status': 88})])

    def test_pledge_keeps_vendetta_until_acknowledgment_and_refusal_keeps_it_active(self):
        for branch, states in self.states.items():
            positive = branch == 'plain-vendetta'
            initial_word = 0x18 if positive else 0x58
            self.assertEqual(contract.joint.target_relations(states['target-list']['diplomacy']['relationships']),
                             [initial_word, 0x18])
            reply = states['hive-reply']['diplomacy']['relationships']
            self.assertEqual(contract.joint.target_relations(reply),
                             [0x04000018, 0x18] if positive else [0x58, 0x18])
            self.assertTrue(all(word & 0x10 for word in contract.joint.target_relations(reply)))
            final = states['returned-to-map']['diplomacy']['relationships']
            actual = contract.joint.target_relations(final)
            self.assertEqual(actual, [0x0400000A, 0x0A] if positive else [0x58, 0x18])
            if positive:
                self.assertEqual([word & 0x16 for word in actual], [0x2, 0x2])
            else:
                self.assertTrue(all(word & 0x10 for word in actual))
            after_choice = states['post-reply-further-business']['call_off_presentation']['paint']['choices']
            self.assertEqual('call-off-vendetta' in [row['id'] for row in after_choice], not positive)
            self.assertEqual(contract.prefix.bilateral(final), [0x8900020E] * 2)

    def test_all_player_actors_visibility_research_and_treasuries_remain_stationary(self):
        for branch, states in self.states.items():
            baseline = states['treaty-further-business']
            for phase, state in states.items():
                with self.subTest(branch=branch, phase=phase):
                    self.assertEqual(contract.projection(state), contract.projection(baseline))
                    self.assertEqual(len(state['players']), 7)
                    self.assertEqual(len(state['units']), 7)
                    self.assertEqual(len(state['bases']), 7)
                    treasury = {owner: row['energy'] for owner, row in state['diplomacy']['relationships'].items()}
                    original = {owner: row['energy'] for owner, row in baseline['diplomacy']['relationships'].items()}
                    self.assertEqual(treasury, original)
                    self.assertEqual(state['map_knowledge']['visible_tile_count_by_player'], [21] * 7)

    def test_target_buttons_remain_registered_but_hidden_when_each_reply_opens(self):
        for branch, states in self.states.items():
            target = states['target-list']['call_off_presentation']
            native, paint = target['native_geometry'], target['paint']
            self.assertEqual(native['native_list'], {'count': 1, 'selected': 0})
            row, = paint['choices']
            self.assertEqual((row['id'], row['bounds'], row['highlighted']), ('university', [211, 304, 811, 320], True))
            self.assertEqual((paint['ok'], paint['cancel']), ([211, 505, 509, 525], [513, 505, 811, 525]))
            selected = states['call-off-selected']['call_off_presentation']['paint']['choices'][2]
            self.assertEqual(selected['bounds'], [211, 349, 808, 369])
            self.assertTrue(selected['highlighted'])
            reply = states['hive-reply']['call_off_presentation']
            children = {row['id']: row for row in reply['native_geometry']['popup_widgets']}
            self.assertFalse(children['dialog-1/cancel']['subtree_visible'])
            self.assertEqual(children['dialog-1/cancel']['viewport_bounds'], paint['cancel'])
            self.assertFalse(children['dialog-1/ok']['subtree_visible'])
            self.assertEqual(children['dialog-1/ok']['viewport_bounds'], paint['ok'])
            self.assertEqual(reply['paint']['ok'], [211, 505, 811, 525])
            self.assertIsNone(reply['native_geometry']['native_list'])
            rendered = [row['label'] for row in reply['paint']['topics']]
            self.assertEqual(rendered, [label for _, label in contract.BRANCH_REPLIES[branch]])

    def test_guard_rejects_premature_settlement_fabricated_bit_or_unrelated_native_change(self):
        branch = 'plain-vendetta'
        for phase, owner, peer, value in (
            ('hive-reply', 'player:2', 3, 0x0400000A),
            ('returned-to-map', 'player:3', 2, 0x0C),
            ('returned-to-map', 'player:7', 6, 0x8),
        ):
            with self.subTest(phase=phase, owner=owner):
                points = deepcopy(self.points[branch])
                state = next(point['state'] for point in points if point['id'] == phase)
                state['diplomacy']['relationships'][owner]['status'][peer] = value
                with self.assertRaisesRegex(ProtocolError, 'relationship chronology'):
                    contract.normalize(points, self.fixtures[branch])
