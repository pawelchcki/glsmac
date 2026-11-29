from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_energy_loan_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-energy-loan.json'


class HiveEnergyLoanReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.fixture = case['input']['fixture']
        self.states = {point['id']: point['state'] for point in self.points}

    def test_two_originals_match_with_the_prior_treaty_and_all_seven_players(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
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

    def test_original_acceptance_conserves_energy_and_changes_hive_patience(self):
        phases = (
            ('treaty-further-business', [11, 10], 0, 0x100020E),
            ('loan-funds-readback', [11, 250], 0, 0x100020E),
            ('accept-selected', [11, 250], 0, 0x100020E),
            ('loan-accepted', [94, 167], 1, 0x100020E),
            ('returned-to-map', [94, 167], 1, 0x8900020E),
        )
        for phase, balances, patience, treaty_word in phases:
            with self.subTest(phase=phase):
                relationships = self.states[phase]['diplomacy']['relationships']
                self.assertEqual(contract.gift.credits(relationships), balances)
                self.assertEqual(relationships['player:2']['patience'][1], patience)
                self.assertEqual(contract.prefix.bilateral(relationships), [treaty_word] * 2)
        self.assertEqual(sum(phases[2][1]), sum(phases[3][1]))
        summary = contract.normalize(self.points, self.fixture)
        self.assertEqual(summary['offered_terms'], {'principal': 83, 'annual_payment': 2, 'years': 100})
        self.assertEqual(summary, self.states['returned-to-map']['energy_loan'])

    def test_painted_terms_refusal_and_acceptance_align_with_the_original_list(self):
        opened = self.states['loan-offered']['loan_presentation']
        selected = self.states['accept-selected']['loan_presentation']
        self.assertEqual(opened['native_geometry']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(selected['native_geometry']['native_list'], {'count': 2, 'selected': 1})
        self.assertEqual([row['id'] for row in opened['paint']['choices']], ['refuse-loan', 'accept-loan'])
        rows = selected['paint']['choices']
        self.assertEqual([row['id'] for row in rows if row['highlighted']], ['accept-loan'])
        self.assertEqual(rows[1]['bounds'], [211, 327, 808, 347])
        self.assertEqual([row['label'] for row in selected['paint']['topics']],
                         ['YOUR CREDIT IS GOOD', '2 CREDITS PER YEAR', 'FOR 100 YEARS'])
        native_rows = {row['id']: row for row in selected['native_geometry']['popup_widgets']}
        self.assertEqual(native_rows['dialog-0/choice-list']['viewport_bounds'], [211, 304, 811, 489])
        following = self.states['loan-accepted']['loan_presentation']
        self.assertEqual([row['id'] for row in following['paint']['choices']],
                         ['end-call', 'another-proposal', 'protest-territory'])
        closed = self.states['returned-to-map']['loan_presentation']
        self.assertEqual(closed['paint']['commlink_button'], [908, 533, 1014, 547])
        self.assertFalse(closed['native_geometry']['popup_widgets'][0]['subtree_visible'])

    def test_guard_rejects_an_unverified_grant_early_transfer_or_wrong_terms(self):
        grant = dict(self.fixture['hive_treasury_fixture'], after=500)
        with self.assertRaisesRegex(ProtocolError, 'fixture'):
            contract.normalize(self.points, dict(self.fixture, hive_treasury_fixture=grant))
        for phase, owner in (
            ('accept-selected', 'player:1'),
            ('loan-accepted', 'player:2'),
            ('returned-to-map', 'player:7'),
        ):
            with self.subTest(phase=phase, owner=owner):
                wrong = deepcopy(self.points)
                state = next(point['state'] for point in wrong if point['id'] == phase)
                state['diplomacy']['relationships'][owner]['energy'] += 1
                with self.assertRaisesRegex(ProtocolError, 'treasury, relationship'):
                    contract.normalize(wrong, self.fixture)
        wrong = deepcopy(self.points)
        state = next(point['state'] for point in wrong if point['id'] == 'loan-offered')
        state['loan_presentation']['paint']['choices'][1]['label'] = 'ACCEPT LOAN OF 38 ENERGY CREDITS'
        with self.assertRaisesRegex(ProtocolError, 'choice stack'):
            contract.normalize(wrong, self.fixture)
