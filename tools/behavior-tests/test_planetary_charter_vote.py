"""Asset-free checks for original U.N. Charter passage and changed agenda."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_charter_vote_contract as contract
from ui import planetary_global_trade_vote_contract as trade


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-charter-vote.json'


class PlanetaryCharterVoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        records = validate_observations(read_json(contract.PRIOR), read_json(trade.CASES))
        cls.prior = records['original-council-global-trade-pact-yea-fails']
        cls.trace = cls.output['trace']

    def test_two_fresh_original_runs_use_the_frozen_map_and_milalg_grant(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['prior_trade_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(self.trace[0]['world']['research']['player:1']['owned_tech_ids'], [6, 17])
        self.assertEqual(len(self.trace), 8)
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_actual_ballot_original_majority_counts_factions(self):
        motion, ballot, result = self.trace[3:6]
        self.assertEqual(motion['paint']['choices'][1]['label'], contract.REPEAL[0])
        self.assertEqual(motion['paint']['choices'][1]['bounds'], [183, 442, 838, 462])
        self.assertEqual(ballot['native']['election']['faction_votes'], [0, -1, -2, -2, -1, -1, -2])
        self.assertEqual([row['choice']['label'] if row['choice'] else None for row in ballot['paint']['seats']],
                         [None, 'YEA', 'NAY', 'NAY', 'YEA', 'YEA', 'NAY'])
        self.assertEqual(ballot['paint']['tally']['yea']['text'], 'YEA: 3')
        election = result['native']['election']
        self.assertEqual((election['proposal_code'], election['outcome_code']), (8, 1))
        self.assertEqual(election['faction_votes'], [-1, -1, -2, -2, -1, -1, -2])
        self.assertEqual(election['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 4')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 3')
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE PASSES')

    def test_vote_ok_returns_to_map_and_reopened_agenda_offers_reinstate(self):
        result, returned, reopened = self.trace[5:]
        self.assertEqual(result['paint']['buttons']['ok'], [269, 656, 756, 676])
        self.assertEqual(returned['native']['focused_widget']['id'], 'detail-map-control')
        self.assertEqual(returned['native']['election'], result['native']['election'])
        self.assertEqual(reopened['native']['election'], result['native']['election'])
        self.assertFalse(reopened['native']['council_window']['subtree_visible'])
        self.assertEqual(reopened['native']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(reopened['paint']['choices'][1]['label'], contract.REINSTATE[0])
        self.assertEqual(reopened['paint']['choices'][1]['effect_fragment'], contract.REINSTATE[1])
        self.assertEqual(reopened['paint']['choices'][1]['bounds'], [183, 442, 838, 462])
        self.assertEqual([point['world']['turn'] for point in self.trace], [1] * 8)
        self.assertEqual([point['setup_rules_word'] for point in self.trace], [6670] * 8)
        self.assertTrue(all(point['map_census'] == returned['map_census'] for point in self.trace))

    def test_incorrect_native_result_or_drawn_tally_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['native']['election']['outcome_code'] = -1
        with self.assertRaisesRegex(ProtocolError, 'native tally'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][5]['paint']['tally']['nay']['text'] = 'NAY: 4'
        with self.assertRaisesRegex(ProtocolError, 'painted motion or tally'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_unverified_native_flag_or_incorrect_agenda_transition_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][6]['setup_rules_word'] |= 1
        with self.assertRaisesRegex(ProtocolError, 'observed setup rules word'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][7]['paint']['choices'][1]['label'] = contract.REPEAL[0]
        with self.assertRaisesRegex(ProtocolError, 'motion, effect or highlighted row'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_unrelated_actor_or_terrain_change_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['world']['units'][2]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'all-player field or the map'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][6]['map_census']['visible_tile_count_by_player'][2] += 1
        with self.assertRaisesRegex(ProtocolError, 'all-player field or the map'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
