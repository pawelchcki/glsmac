"""Asset-free checks for the original Supreme Leader passage and victory."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_supreme_leader_success_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-success.json'
PRIOR_CASES = contract.SOURCE.parent / 'cases/planetary-supreme-leader-vote.json'


class PlanetarySupremeLeaderSuccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(PRIOR_CASES))[contract.PRIOR_CASE]
        cls.points = {row['id']: row for row in cls.output['trace']}

    def test_paired_recording_reuses_the_independent_start(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        self.assertEqual(self.record['reference']['prior_vote_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.output['trace']), 17)
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_population_increments_go_through_the_original_editor(self):
        self.assertEqual(self.output['population_increments'], list(range(1, 23)))
        self.assertEqual(self.points['editor-warning']['editor'], {'active': False, 'used': False})
        self.assertTrue(self.points['editor-consent']['paint']['choices'][1]['highlighted'])
        self.assertEqual(self.points['grown-base']['editor'], {'active': True, 'used': True})
        self.assertEqual(self.points['editor-off']['editor'], {'active': False, 'used': True})
        city = self.points['grown-base']['world']['bases'][0]
        self.assertEqual((city['x'], city['y'], city['population'], city['workers'], city['specialists']),
                         (19, 67, 22, 0, 22))
        self.assertEqual(self.points['grown-base']['paint']['population']['digit']['label'], '22')
        self.assertEqual(self.points['open-commlink']['paint']['commlink']['votes_text'], 'VOTES: 22')

    def test_original_vote_uses_the_verified_native_weights_and_outcome(self):
        ballot, result = (self.points[phase] for phase in ('open-ballot', 'cast-yea'))
        self.assertEqual(ballot['native']['election']['vote_weights'], [22, 1, 1, 1, 1, 1, 2])
        self.assertEqual(ballot['native']['election']['faction_votes'], [0] + [-2] * 6)
        self.assertEqual(result['native']['election']['faction_votes'], [-1] + [-2] * 6)
        self.assertEqual(result['native']['election']['outcome_code'], 1)
        self.assertEqual(result['native']['election']['governor'], -1)
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 22')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 7')
        self.assertEqual(result['paint']['outcome']['text'], 'VICTORY: DEIRDRE!!!')

    def test_original_result_and_memorial_are_measured(self):
        notice = self.points['victory-notice']
        chronicle = self.points['victory-chronicle']
        memorial = self.points['memorial']
        self.assertEqual(notice['paint']['caption']['text'], 'DIPLOMATIC VICTORY!')
        self.assertEqual(notice['paint']['ok'], [182, 422, 840, 442])
        self.assertEqual(chronicle['paint']['button']['text'], 'BACK')
        self.assertEqual(memorial['paint']['button']['text'], 'CLOSE')
        self.assertEqual(chronicle['paint']['chronicle']['topics'], list(contract.CHRONICLE_TOPICS))
        self.assertEqual(notice['native']['election'], memorial['native']['election'])
        self.assertFalse(memorial['native']['council_window']['subtree_visible'])

    def test_missing_population_step_is_rejected(self):
        edited = deepcopy(self.output)
        edited['population_increments'].remove(14)
        with self.assertRaisesRegex(ProtocolError, 'fixture or checkpoint chronology'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_unrelated_rival_move_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][-1]['world']['units'][5]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'all-player world or relationship'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_tampered_weight_is_rejected(self):
        edited = deepcopy(self.output)
        point = next(row for row in edited['trace'] if row['id'] == 'cast-yea')
        point['native']['election']['vote_weights'][0] = 23
        with self.assertRaisesRegex(ProtocolError, 'votes, weights or outcome'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_changed_result_after_the_notice_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][-1]['native']['election']['outcome_code'] = -1
        with self.assertRaisesRegex(ProtocolError, 'tally changed during victory continuation'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
