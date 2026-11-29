"""Asset-free checks for the original Supreme Leader agenda and ballot."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_supreme_leader_vote_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-vote.json'
PRIOR_CASES = contract.SOURCE.parent / 'cases/planetary-council-locations.json'


class PlanetarySupremeLeaderVoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(PRIOR_CASES))[contract.PRIOR_CASE]

    def test_repeat_and_independent_council_source(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        self.assertEqual(self.record['reference']['council_reference_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        contract.validate_output(self.output, self.prior, self.fixture)
        self.assertEqual(self.output['trace'][0]['world']['research']['player:1']['owned_tech_ids'], [6, 41])

    def test_motion_moves_native_and_measured_highlight(self):
        opened, selected = self.output['trace'][2:4]
        self.assertEqual(opened['native']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(selected['native']['native_list'], {'count': 2, 'selected': 1})
        row = selected['paint']['choices'][1]
        self.assertTrue(row['highlighted'])
        self.assertEqual(row['bounds'], [183, 442, 838, 462])
        self.assertEqual(row['label'], 'UNITE BEHIND ME AS SUPREME LEADER')
        self.assertEqual(opened['paint']['choices'][1]['glyph_bounds'], row['glyph_bounds'])

    def test_native_direct_yea_and_painted_failure_persist_to_map(self):
        ballot, result, closed = self.output['trace'][4:]
        self.assertEqual(ballot['native']['election']['faction_votes'], [0] + [-2] * 6)
        self.assertEqual(result['native']['election']['faction_votes'], [-1] + [-2] * 6)
        self.assertEqual(result['native']['election']['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual(result['native']['election']['outcome_code'], -1)
        self.assertEqual(result['native']['election']['candidate_slot'], 1)
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 1')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 7')
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE FAILS (3/4 NEEDED)')
        self.assertEqual(closed['native']['election'], result['native']['election'])
        self.assertFalse(closed['native']['council_window']['subtree_visible'])
        self.assertEqual(closed['native']['focused_widget']['id'], 'detail-map-control')

    def test_vote_controls_and_seats_match_native_and_painted_views(self):
        ballot, result = self.output['trace'][4:6]
        self.assertEqual(ballot['paint']['buttons'], {'yea': [269, 656, 429, 676], 'nay': [432, 656, 592, 676],
                                                    'abstain': [595, 656, 755, 676]})
        self.assertEqual([ballot['native']['buttons'][name]['registry_index'] for name in ('yea', 'nay', 'abstain')],
                         [2, 1, 0])
        self.assertIsNone(ballot['native']['focused_button'])
        self.assertIsNone(result['native']['focused_button'])
        self.assertEqual(result['native']['buttons']['ok']['viewport_bounds'], [269, 656, 756, 676])
        self.assertEqual(result['paint']['seats'][0]['choice'], {'label': 'YEA', 'bounds': [158, 447, 248, 467]})
        self.assertEqual([seat['choice']['label'] for seat in result['paint']['seats'][1:]], ['NAY'] * 6)

    def test_unexpected_relationship_mutation_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][-1]['world']['diplomacy']['relationships']['player:4']['status'][6] = 16
        with self.assertRaisesRegex(ProtocolError, 'unexpected all-player change'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_inconsistent_native_outcome_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['native']['election']['outcome_code'] = 1
        with self.assertRaisesRegex(ProtocolError, 'native vote or outcome'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_native_painted_button_mismatch_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][4]['paint']['buttons']['yea'][0] -= 5
        with self.assertRaisesRegex(ProtocolError, 'vote or acknowledgment controls'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
