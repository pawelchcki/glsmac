"""Asset-free checks for the original Governor Charter Yea and Veto pair."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_governor_charter_choice_contract as contract
from ui import planetary_governor_cooldown_contract as frozen


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-governor-charter-choice.json'


class PlanetaryGovernorCharterChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(RECORD)
        shapes = validate_observations(cls.record, suite)
        cls.outputs = {case['input']['choice']: shapes[case['id']] for case in suite['cases']}
        cls.prior, = validate_observations(read_json(contract.PREFIX), read_json(frozen.CASES)).values()

    def test_both_choices_use_the_same_exact_original_predecision_ballot(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['frozen_governor_sha256'],
                         hashlib.sha256(contract.PREFIX.read_bytes()).hexdigest())
        self.assertEqual(set(self.outputs), {'yea', 'veto'})
        for decision, output in self.outputs.items():
            self.assertEqual(output['opening_ballot'], self.prior['trace'][-1])
            self.assertEqual(output['opening_ballot']['paint']['tally']['yea']['text'], 'YEA: 3')
            self.assertEqual(output['opening_ballot']['paint']['tally']['nay']['text'], 'NAY: 2')
            self.assertEqual(output['opening_ballot']['election']['faction_votes'], [0, -1, -3, -2, -1, -1, -2])
            contract.validate_output(output, self.prior, decision)

    def test_original_veto_records_an_ordinary_tied_failure(self):
        out = self.outputs['veto']
        self.assertEqual(out['opening_ballot']['paint']['buttons']['veto'], [432, 656, 592, 676])
        cast, returned, agenda = out['trace']
        self.assertEqual(cast['election']['faction_votes'], [-2, -1, -3, -2, -1, -1, -2])
        self.assertEqual(cast['paint']['seats'][3]['choice']['text'], 'NAY')
        self.assertEqual(cast['paint']['tally']['yea']['text'], 'YEA: 3')
        self.assertEqual(cast['paint']['tally']['nay']['text'], 'NAY: 3')
        self.assertEqual(cast['paint']['outcome']['text'], 'MEASURE FAILS')
        self.assertEqual(returned['election']['outcome_code'], -1)
        self.assertEqual(agenda['paint']['choices'][2]['label'], 'REPEAL U.N. CHARTER')

    def test_positive_vote_and_reopened_policy_can_be_compared_directly(self):
        yes, veto = self.outputs['yea']['trace'], self.outputs['veto']['trace']
        self.assertEqual(yes[0]['paint']['buttons']['ok'], [269, 656, 756, 676])
        self.assertEqual(yes[0]['election']['faction_votes'][1:], veto[0]['election']['faction_votes'][1:])
        self.assertEqual(yes[0]['paint']['tally']['yea']['text'], 'YEA: 4')
        self.assertEqual(yes[0]['paint']['tally']['nay']['text'], 'NAY: 2')
        self.assertEqual(yes[0]['paint']['outcome']['text'], 'MEASURE PASSES')
        self.assertEqual(yes[2]['paint']['choices'][2]['label'], 'REINSTATE U.N. CHARTER')
        self.assertEqual(yes[2]['paint']['choices'][2]['bounds'], veto[2]['paint']['choices'][2]['bounds'])

    def test_acknowledgment_preserves_native_result_and_all_player_projection(self):
        for out in self.outputs.values():
            old, returned, agenda = out['trace']
            self.assertEqual(old['election'], returned['election'])
            self.assertEqual(old['election'], agenda['election'])
            self.assertEqual(returned['paint']['mission_year']['label'], 'MISSION YEAR 2111')
            self.assertEqual(returned['paint']['displayed_energy']['value'], 21)
            self.assertEqual([point['setup_rules_word'] for point in out['trace']], [6670] * 3)
            self.assertEqual(len(returned['world']['players']), 7)
            self.assertTrue(all(point['map_census'] == out['opening_ballot']['map_census'] for point in out['trace']))

    def test_invented_veto_outcome_and_wrong_policy_are_rejected(self):
        edited = deepcopy(self.outputs['veto'])
        edited['trace'][0]['paint']['outcome']['text'] = 'MEASURE VETOED'
        with self.assertRaisesRegex(ProtocolError, 'outcome or native vote'):
            contract.validate_output(edited, self.prior, 'veto')
        edited = deepcopy(self.outputs['yea'])
        edited['trace'][2]['paint']['choices'][2]['label'] = 'REPEAL U.N. CHARTER'
        with self.assertRaisesRegex(ProtocolError, 'post-decision policy row'):
            contract.validate_output(edited, self.prior, 'yea')

    def test_unrelated_rival_treasury_change_is_rejected(self):
        edited = deepcopy(self.outputs['yea'])
        edited['trace'][1]['world']['diplomacy']['relationships']['player:7']['energy'] += 1
        with self.assertRaisesRegex(ProtocolError, 'changed an observed faction'):
            contract.validate_output(edited, self.prior, 'yea')

    def test_changed_opening_tally_and_result_control_are_rejected(self):
        edited = deepcopy(self.outputs['yea'])
        edited['opening_ballot']['election']['faction_votes'][3] = -1
        with self.assertRaisesRegex(ProtocolError, 'frozen full prefix'):
            contract.validate_output(edited, self.prior, 'yea')
        edited = deepcopy(self.outputs['veto'])
        edited['trace'][0]['paint']['buttons']['ok'][0] += 2
        with self.assertRaisesRegex(ProtocolError, 'resolution acknowledgment'):
            contract.validate_output(edited, self.prior, 'veto')


if __name__ == '__main__':
    unittest.main()
