from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-energy-gift.json'


class HiveEnergyGiftReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.fixture = case['input']['fixture']
        self.states = {point['id']: point['state'] for point in self.points}

    def test_two_matching_originals_retain_the_previous_treaty_and_all_seven_players(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference["adapter_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(reference['treaty_record_sha256'], sha256(contract.ACCEPTANCE_RECORD.read_bytes()).hexdigest())
        self.assertEqual(len(self.points), 12)
        prior = read_json(contract.ACCEPTANCE_RECORD)['observations'][0]['output']['trace'][2]['state']
        treaty = self.states['treaty-further-business']
        self.assertEqual(treaty['diplomacy'], prior['diplomacy'])
        self.assertEqual(contract.physical(treaty), {key: value for key, value in prior.items()
                                                    if key not in {'diplomacy', 'diplomacy_ui'}})
        for state in self.states.values():
            self.assertEqual({row['id'] for row in state['players']}, contract.prefix.bloom.ROSTER)
            self.assertEqual(set(state['diplomacy']['relationships']), contract.prefix.bloom.ROSTER)
            self.assertEqual(contract.physical(state), contract.physical(treaty))

    def test_only_confirmation_transfers_credits_and_changes_hive_friction(self):
        phases = (
            ('treaty-further-business', [11, 10], 7, 0x100020E),
            ('gift-funds-readback', [100, 10], 7, 0x100020E),
            ('amount-selected', [100, 10], 7, 0x100020E),
            ('gift-accepted', [75, 35], 6, 0x100020E),
            ('returned-to-map', [75, 35], 6, 0x8900020E),
        )
        for phase, balances, friction, treaty_word in phases:
            with self.subTest(phase=phase):
                native = self.states[phase]['diplomacy']
                relationships = native['relationships']
                self.assertEqual(contract.credits(relationships), balances)
                self.assertEqual(relationships['player:2']['friction'][1], friction)
                self.assertEqual(contract.prefix.bilateral(relationships), [treaty_word] * 2)
        self.assertEqual(sum(phases[2][1]), sum(phases[3][1]))
        self.assertEqual(contract.normalize(self.points, self.fixture), self.states['returned-to-map']['energy_gift'])

    def test_amounts_highlight_and_following_menu_have_independent_geometry(self):
        opened = self.states['credit-amounts']['gift_presentation']
        selected = self.states['amount-selected']['gift_presentation']
        self.assertEqual(opened['native_geometry']['native_list'], {'count': 4, 'selected': 0})
        self.assertEqual(selected['native_geometry']['native_list'], {'count': 4, 'selected': 2})
        rows = selected['paint']['choices']
        self.assertEqual([row['label'] for row in rows], ['100', '50', '25', '0'])
        self.assertEqual([row['label'] for row in rows if row['highlighted']], ['25'])
        self.assertEqual(rows[2]['bounds'], [211, 349, 808, 369])
        native_rows = {row['id']: row for row in selected['native_geometry']['popup_widgets']}
        self.assertEqual(native_rows['dialog-0/choice-list']['viewport_bounds'], [211, 304, 811, 489])
        following = self.states['gift-accepted']['gift_presentation']
        self.assertEqual([row['id'] for row in following['paint']['choices']],
                         ['end-call', 'another-proposal', 'protest-territory'])
        closed = self.states['returned-to-map']['gift_presentation']
        self.assertEqual(closed['paint']['commlink_button'], [908, 533, 1014, 547])
        self.assertFalse(closed['native_geometry']['popup_widgets'][0]['subtree_visible'])

    def test_guard_rejects_a_fabricated_gift_early_transfer_or_unrelated_change(self):
        with self.assertRaisesRegex(ProtocolError, 'fixture'):
            contract.normalize(self.points, dict(self.fixture, gift_amount=50))
        for phase, owner, field in (
            ('amount-selected', 'player:1', 'energy'),
            ('gift-accepted', 'player:2', 'energy'),
            ('returned-to-map', 'player:7', 'energy'),
        ):
            with self.subTest(phase=phase, owner=owner):
                wrong = deepcopy(self.points)
                state = next(point['state'] for point in wrong if point['id'] == phase)
                state['diplomacy']['relationships'][owner][field] += 1
                with self.assertRaisesRegex(ProtocolError, 'treasury, relationship'):
                    contract.normalize(wrong, self.fixture)

        wrong = deepcopy(self.points)
        state = next(point['state'] for point in wrong if point['id'] == 'amount-selected')
        state['gift_presentation']['paint']['choices'][2]['label'] = '50'
        with self.assertRaisesRegex(ProtocolError, 'choice stack'):
            contract.normalize(wrong, self.fixture)
