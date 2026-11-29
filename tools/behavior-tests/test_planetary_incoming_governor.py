"""Asset-free guards for an original AI-called Governor election."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_council_cooldown_contract as recall
from ui import planetary_global_trade_vote_contract as trade
from ui import planetary_incoming_governor_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-incoming-governor.json'


class PlanetaryIncomingGovernorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(recall.PRIOR), read_json(trade.CASES))[recall.PRIOR_CASE]
        cls.trace = cls.output['trace']

    def test_frozen_prefix_and_two_fresh_runs(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['prior_trade_sha256'], hashlib.sha256(recall.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.output['shared_prefix']), 7)
        self.assertEqual(len(self.trace), 8)
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_hive_call_interrupts_turn_after_actual_hive_production(self):
        held, notice, board = self.trace[1:4]
        self.assertEqual(held['paint']['turn_button'], [783, 572, 1016, 595])
        self.assertEqual(held['world']['units'][0]['order_code'], 2)
        self.assertEqual(notice['paint']['ok'], [182, 422, 840, 442])
        self.assertEqual([line['text'] for line in notice['paint']['message']], list(contract.NOTICE))
        self.assertEqual(notice['world']['turn'], 1)
        self.assertEqual(notice['native']['election'], held['native']['election'])
        self.assertEqual(notice['world']['diplomacy']['peer_slot'], 2)
        self.assertEqual(notice['world']['bases'][1]['project']['name'], 'colony-pod')
        self.assertEqual(notice['world']['bases'][1]['resources']['minerals'], 6)
        self.assertEqual(board['native']['election']['proposal_code'], 0)
        self.assertEqual(board['native']['election']['candidate_slot'], 2)
        self.assertEqual([row['votes'] for row in board['paint']['seats']], [1, 1, 1, 1, 1, 1, 2])

    def test_lal_wins_and_one_result_ok_reaches_next_year(self):
        picked, result, settled = self.trace[5:]
        self.assertTrue(picked['paint']['choices'][1]['highlighted'])
        self.assertEqual(picked['paint']['choices'][1]['bounds'], [183, 377, 838, 397])
        self.assertEqual(result['paint']['outcome']['text'], 'LAL ELECTED')
        self.assertEqual(result['paint']['ok'], [269, 656, 756, 676])
        election = result['native']['election']
        self.assertEqual(election['faction_votes'], [1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(election['governor'], 7)
        self.assertEqual(settled['native']['election'], election)
        self.assertFalse(settled['native']['council_window']['subtree_visible'])
        self.assertEqual(settled['world']['diplomacy']['commlink'], 0)
        self.assertEqual(settled['world']['turn'], 2)
        self.assertEqual(settled['paint']['mission_year']['label'], 'MISSION YEAR 2102')
        self.assertEqual(settled['map_census']['tile_count'], 1600)

    def test_wrong_convener_or_notice_geometry_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][2]['paint']['message'][0]['text'] = 'DEIRDRE CONVENES THE PLANETARY COUNCIL!'
        with self.assertRaisesRegex(ProtocolError, 'notice or acknowledgment'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][2]['paint']['ok'][0] -= 1
        with self.assertRaisesRegex(ProtocolError, 'notice or acknowledgment'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_premature_advance_or_lost_governor_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][6]['world']['turn'] = 2
        with self.assertRaisesRegex(ProtocolError, 'turn checkpoint'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][7]['native']['election']['governor'] = -1
        with self.assertRaisesRegex(ProtocolError, 'native tally or board'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_unrelated_original_actor_change_during_ballot_is_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][5]['world']['units'][2]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'world changed during the open election'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
