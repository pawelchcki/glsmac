"""Asset-free checks for the original Salvage Unity Fusion Core award."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_global_trade_vote_contract as trade
from ui import planetary_salvage_vote_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-salvage-vote.json'


class PlanetarySalvageVoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(trade.CASES))[contract.PRIOR_CASE]
        cls.trace = cls.output['trace']

    @staticmethod
    def balances(point):
        rows = point['world']['diplomacy']['relationships']
        return [rows[f'player:{owner}']['energy'] for owner in range(1, 8)]

    def test_repeat_uses_the_independent_council_fixture(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['prior_trade_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.trace), 7)
        self.assertEqual(self.trace[0]['world']['research']['player:1']['owned_tech_ids'], [6, 77])
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_agenda_selection_precedes_original_vote_and_passage(self):
        opening, selected, ballot, result = self.trace[2:6]
        self.assertEqual(opening['native']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(selected['native']['native_list'], {'count': 2, 'selected': 1})
        self.assertEqual(selected['paint']['choices'][1]['label'], 'SALVAGE UNITY FUSION CORE')
        self.assertEqual(selected['paint']['choices'][1]['bounds'], [183, 442, 838, 462])
        self.assertEqual(ballot['native']['election']['proposal_code'], 2)
        self.assertEqual(ballot['paint']['tally']['yea']['text'], 'YEA: 5')
        self.assertEqual(result['native']['election']['faction_votes'], [-1, -1, -1, -3, -1, -1, -1])
        self.assertEqual(result['paint']['seats'][3]['choice']['label'], 'ABSTAIN')
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 6')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 0')
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE PASSES')

    def test_original_ok_awards_all_seven_in_the_same_year(self):
        ballot, result, returned = self.trace[4:]
        before = [11, 10, 10, 110, 10, 10, 10]
        self.assertEqual(self.balances(ballot), before)
        self.assertEqual(self.balances(result), before)
        self.assertEqual(self.balances(returned), [511, 510, 510, 610, 510, 510, 510])
        self.assertEqual(result['native']['buttons']['ok']['viewport_bounds'], [269, 656, 756, 676])
        self.assertEqual(returned['paint']['energy'], {'text': 'ENERGY: 511', 'glyph_bounds': [789, 743, 852, 754]})
        self.assertEqual(returned['native']['election'], result['native']['election'])
        self.assertEqual(returned['native']['focused_widget']['id'], 'detail-map-control')
        self.assertEqual([point['world']['turn'] for point in self.trace], [1] * 7)
        self.assertTrue(all(point['map_census'] == ballot['map_census'] for point in self.trace))

    def test_early_or_missing_award_is_rejected(self):
        for index, adjustment in ((5, 500), (6, -500)):
            edited = deepcopy(self.output)
            edited['trace'][index]['world']['diplomacy']['relationships']['player:4']['energy'] += adjustment
            with self.assertRaisesRegex(ProtocolError, 'award or all-player state'):
                contract.validate_output(edited, self.prior, self.fixture)

    def test_unrelated_actor_movement_or_visibility_change_is_rejected(self):
        for changed in ('actor', 'visibility'):
            edited = deepcopy(self.output)
            if changed == 'actor':
                edited['trace'][-1]['world']['units'][5]['x'] += 2
                error = 'award or all-player state'
            else:
                edited['trace'][-1]['map_census']['visible_tile_count_by_player'][3] += 1
                error = 'map or visibility differs'
            with self.assertRaisesRegex(ProtocolError, error):
                contract.validate_output(edited, self.prior, self.fixture)

    def test_wrong_passage_state_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['native']['election']['outcome_code'] = -1
        with self.assertRaisesRegex(ProtocolError, 'tally or its native controls'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_moved_award_acknowledgment_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['paint']['buttons']['ok'][0] -= 4
        with self.assertRaisesRegex(ProtocolError, 'painted agenda, tally or controls'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
