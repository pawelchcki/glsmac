"""Asset-free checks of the original 20-of-27 Supreme Leader passage."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_supreme_leader_below_threshold_contract as contract
from ui import planetary_supreme_leader_threshold_contract as threshold


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-below-threshold.json'


class PlanetarySupremeLeaderBelowThresholdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(threshold.CASES))[contract.PRIOR_CASE]
        cls.points = {row['id']: row for row in cls.output['trace']}

    def test_two_fresh_routes_with_twenty_voters_and_shared_setup(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['preceding_threshold_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.output['trace']), 17)
        self.assertEqual(self.output['population_increments'], list(range(1, 21)))
        self.assertEqual(self.points['editor-off']['editor'], {'active': False, 'used': True})
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_original_passes_one_vote_below_exact_three_quarters(self):
        result = self.points['cast-yea']
        prior_result = self.prior['trace'][13]
        native = result['native']['election']
        equality = prior_result['native']['election']
        self.assertEqual(native['vote_weights'], [20, 1, 1, 1, 1, 1, 2])
        self.assertEqual(native['faction_votes'], [-1] + [-2] * 6)
        self.assertEqual(native['faction_votes'], equality['faction_votes'])
        self.assertEqual((native['outcome_code'], equality['outcome_code']), (1, 1))
        self.assertEqual(4 * native['vote_weights'][0], 3 * sum(native['vote_weights']) - 1)
        self.assertEqual(4 * equality['vote_weights'][0], 3 * sum(equality['vote_weights']))

    def test_original_victory_and_tally_continue_to_memorial(self):
        result = self.points['cast-yea']
        self.assertEqual(result['paint']['outcome']['text'], 'VICTORY: DEIRDRE!!!')
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 20')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 7')
        self.assertEqual(result['paint']['buttons']['ok'], [269, 656, 756, 676])
        self.assertEqual(self.points['open-commlink']['paint']['commlink']['votes_text'], 'VOTES: 20')
        self.assertEqual(self.points['victory-notice']['paint']['caption']['text'], 'DIPLOMATIC VICTORY!')
        self.assertEqual(self.points['memorial']['paint']['button']['text'], 'CLOSE')
        self.assertEqual(self.points['memorial']['native']['election'], result['native']['election'])

    def test_expected_refusal_cannot_replace_actual_pass(self):
        edited = deepcopy(self.output)
        edited['trace'][13]['native']['election']['outcome_code'] = -1
        with self.assertRaisesRegex(ProtocolError, 'native tally or control registration'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_displaced_vote_glyphs_are_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][13]['paint']['tally']['yea']['glyph_bounds'] = [250, 637, 310, 648]
        with self.assertRaisesRegex(ProtocolError, 'Yea paint is outside its panel'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_unrelated_map_world_change_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][-1]['world']['units'][5]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'all-player world or editor state'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
