"""Asset-free checks for the original exact Supreme Leader vote threshold."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_supreme_leader_threshold_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-threshold.json'


class PlanetarySupremeLeaderThresholdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        old_suite = read_json(contract.success.CASES)
        cls.previous = validate_observations(read_json(contract.PRIOR), old_suite)[contract.PRIOR_CASE]
        cls.points = {row['id']: row for row in cls.output['trace']}

    def test_original_repeats_share_the_preceding_success_except_the_fixture_difference(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['preceding_success_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.output['trace']), 17)
        self.assertEqual(self.output['population_increments'], list(range(1, 22)))
        contract.validate_output(self.output, self.previous, self.fixture)

    def test_real_yea_passes_at_exactly_three_quarters(self):
        ballot = self.points['open-ballot']['native']['election']
        result = self.points['cast-yea']
        tally = result['native']['election']
        self.assertEqual(ballot['faction_votes'], [0] + [-2] * 6)
        self.assertEqual(tally['faction_votes'], [-1] + [-2] * 6)
        self.assertEqual(tally['vote_weights'], [21, 1, 1, 1, 1, 1, 2])
        self.assertEqual(tally['vote_weights'][0] * 4, sum(tally['vote_weights']) * 3)
        self.assertEqual(tally['outcome_code'], 1)
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 21')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 7')
        self.assertEqual(result['paint']['outcome']['text'], 'VICTORY: DEIRDRE!!!')

    def test_exact_pass_persists_through_the_original_victory_screens(self):
        result = self.points['cast-yea']['native']['election']
        for phase in ('victory-notice', 'victory-chronicle', 'memorial'):
            self.assertEqual(self.points[phase]['native']['election'], result)
        self.assertEqual(self.points['victory-notice']['paint']['caption']['text'], 'DIPLOMATIC VICTORY!')
        self.assertEqual(self.points['memorial']['paint']['button']['text'], 'CLOSE')
        self.assertEqual(self.points['open-commlink']['paint']['commlink']['votes_text'], 'VOTES: 21')

    def test_wrong_voting_weight_is_rejected(self):
        edited = deepcopy(self.output)
        result = next(row for row in edited['trace'] if row['id'] == 'cast-yea')
        result['native']['election']['vote_weights'][0] = 22
        with self.assertRaisesRegex(ProtocolError, 'native tally or control registration'):
            contract.validate_output(edited, self.previous, self.fixture)

    def test_wrong_displayed_yea_or_repositioned_control_is_rejected(self):
        for change in ('tally', 'button'):
            edited = deepcopy(self.output)
            result = next(row for row in edited['trace'] if row['id'] == 'cast-yea')
            if change == 'tally':
                result['paint']['tally']['yea']['text'] = 'YEA: 22'
            else:
                result['paint']['buttons']['ok'][1] -= 1
            with self.assertRaisesRegex(ProtocolError, 'paint differs from the controlled case'):
                contract.validate_output(edited, self.previous, self.fixture)

    def test_unrelated_faction_change_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][-1]['world']['bases'][6]['population'] += 1
        with self.assertRaisesRegex(ProtocolError, 'all-player world or editor state'):
            contract.validate_output(edited, self.previous, self.fixture)


if __name__ == '__main__':
    unittest.main()
