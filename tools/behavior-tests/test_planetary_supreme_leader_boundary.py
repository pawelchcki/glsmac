"""Asset-free checks for the adjacent original 17–7 and 18–7 Supreme Leader results."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_supreme_leader_below_threshold_contract as previous
from ui import planetary_supreme_leader_boundary_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-boundary.json'


class PlanetarySupremeLeaderBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(RECORD)
        rows = validate_observations(cls.record, suite)
        cls.outputs = {case['input']['fixture']['capital_population']: rows[case['id']] for case in suite['cases']}
        cls.fixtures = {case['input']['fixture']['capital_population']: case['input']['fixture']
                        for case in suite['cases']}
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(previous.CASES))[contract.PRIOR_CASE]
        failed = validate_observations(read_json(contract.success.PRIOR), read_json(contract.vote.CASES))
        cls.failed_opening = failed[contract.success.PRIOR_CASE]

    def validate(self, output, population):
        contract.validate_output(output, self.prior, self.failed_opening, self.fixtures[population])

    def test_pair_matches_twice_with_an_identical_original_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['preceding_twenty_vote_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        contract.compare_cases([{'output': self.outputs[population]} for population in (17, 18)])
        self.assertEqual([len(self.outputs[population]['trace']) for population in (17, 18)], [15, 17])
        for population, output in self.outputs.items():
            self.assertEqual(output['population_increments'], list(range(1, population + 1)))
            self.validate(output, population)

    def test_one_weight_changes_the_original_outcome(self):
        failed, passed = (self.outputs[population]['trace'][13] for population in (17, 18))
        native = [point['native']['election'] for point in (failed, passed)]
        self.assertEqual([row['vote_weights'][0] for row in native], [17, 18])
        self.assertEqual([row['vote_weights'][1:] for row in native], [[1, 1, 1, 1, 1, 2]] * 2)
        self.assertEqual([row['faction_votes'] for row in native], [[-1] + [-2] * 6] * 2)
        self.assertEqual([row['outcome_code'] for row in native], [-1, 1])
        self.assertEqual([point['paint']['tally']['yea']['text'] for point in (failed, passed)], ['YEA: 17', 'YEA: 18'])
        self.assertEqual([point['paint']['tally']['nay']['text'] for point in (failed, passed)], ['NAY: 7'] * 2)

    def test_refusal_opens_map_with_the_original_commlink(self):
        result, closed = self.outputs[17]['trace'][-2:]
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE FAILS (3/4 NEEDED)')
        self.assertEqual(result['paint']['outcome']['glyph_bounds'], [380, 519, 648, 538])
        self.assertEqual(result['paint']['buttons']['ok'], [269, 656, 756, 676])
        self.assertEqual(closed['native']['election'], result['native']['election'])
        self.assertEqual(closed['native']['focused_widget']['id'], 'detail-map-control')
        self.assertEqual(closed['paint']['commlink']['votes_text'], 'VOTES: 17')
        self.assertEqual(closed['diplomacy']['modal'], 0)

    def test_pass_reaches_victory_notice_and_memorial(self):
        result, notice, chronicle, memorial = self.outputs[18]['trace'][13:]
        self.assertEqual(result['paint']['outcome']['text'], 'VICTORY: DEIRDRE!!!')
        self.assertEqual(notice['paint']['caption']['text'], 'DIPLOMATIC VICTORY!')
        self.assertEqual(chronicle['paint']['button']['text'], 'BACK')
        self.assertEqual(memorial['paint']['button']['text'], 'CLOSE')
        self.assertEqual(memorial['native']['election'], result['native']['election'])

    def test_incorrect_outcome_and_unrelated_rival_weight_are_rejected(self):
        for problem in ('outcome_code', 'vote_weights'):
            edited = deepcopy(self.outputs[17])
            tally = edited['trace'][13]['native']['election']
            if problem == 'vote_weights':
                tally[problem][-1] = 3
            else:
                tally[problem] = 1
            with self.assertRaisesRegex(ProtocolError, 'tally or native controls'):
                self.validate(edited, 17)

    def test_unrelated_movement_during_closure_is_rejected(self):
        edited = deepcopy(self.outputs[17])
        edited['trace'][-1]['world']['units'][5]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'did not retain the world'):
            self.validate(edited, 17)

    def test_wrong_refusal_glyph_or_acknowledgment_bounds_are_rejected(self):
        for changed in ('outcome', 'buttons'):
            edited = deepcopy(self.outputs[17])
            paint = edited['trace'][13]['paint']
            if changed == 'outcome':
                paint['outcome']['glyph_bounds'][0] = 360
                expected = '17-vote failure notice'
            else:
                paint['buttons']['ok'][0] -= 3
                expected = 'measured boundary paint'
            with self.assertRaisesRegex(ProtocolError, expected):
                self.validate(edited, 17)


if __name__ == '__main__':
    unittest.main()
