"""Asset-free checks for the original Global Trade Pact ballot and refusal."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_global_trade_vote_contract as contract
from ui import planetary_supreme_leader_vote_contract as vote


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-global-trade-vote.json'
PRIOR_CASES = contract.SOURCE.parent / 'cases/planetary-council-locations.json'


class PlanetaryGlobalTradeVoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(vote.PRIOR), read_json(PRIOR_CASES))[vote.PRIOR_CASE]

    def test_two_fresh_records_share_the_verified_world(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['council_reference_sha256'],
                         hashlib.sha256(vote.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(len(self.output['trace']), 7)
        contract.validate_output(self.output, self.prior, self.fixture)
        state = self.output['trace'][0]['world']
        self.assertEqual(state['research']['player:1']['owned_tech_ids'], [6, 61])
        self.assertEqual(state['diplomacy']['relationships']['player:1']['energy'], 11)

    def test_original_agenda_focus_is_measured_before_the_ballot(self):
        opened, selected = self.output['trace'][2:4]
        self.assertEqual(opened['native']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(selected['native']['native_list'], {'count': 2, 'selected': 1})
        row = selected['paint']['choices'][1]
        self.assertEqual((row['label'], row['bounds'], row['highlighted']),
                         ('GLOBAL TRADE PACT', [183, 442, 838, 462], True))

    def test_morgan_abstains_and_tally_uses_factions_in_recorded_motion(self):
        opened, result = self.output['trace'][4:6]
        native = result['native']['election']
        self.assertEqual(opened['native']['election']['faction_votes'], [0, -2, -2, -3, -2, -2, -2])
        self.assertEqual(native['faction_votes'], [-1, -2, -2, -3, -2, -2, -2])
        self.assertEqual(native['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual(native['proposal_code'], 3)
        self.assertEqual(result['paint']['tally']['yea']['text'], 'YEA: 1')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 5')
        votes = result['paint']['seats']
        self.assertEqual((votes[3]['id'], votes[3]['choice']['label']), ('morgan', 'ABSTAIN'))
        self.assertEqual(votes[3]['choice']['bounds'], [467, 447, 557, 467])
        self.assertTrue(all(seat['weight_glyphs'] is None for seat in votes))

    def test_original_ok_returns_with_failed_tally_and_open_commlink(self):
        result, returned = self.output['trace'][5:]
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE FAILS')
        self.assertEqual(result['native']['election']['outcome_code'], -1)
        self.assertEqual(result['native']['buttons']['ok']['viewport_bounds'], [269, 656, 756, 676])
        self.assertEqual(returned['native']['election'], result['native']['election'])
        self.assertFalse(returned['native']['council_window']['subtree_visible'])
        self.assertEqual(returned['native']['focused_widget']['id'], 'detail-map-control')
        self.assertEqual(returned['paint'], self.output['trace'][1]['paint'])

    def test_weighted_tally_is_rejected(self):
        changed = deepcopy(self.output)
        changed['trace'][5]['paint']['tally']['nay']['text'] = 'NAY: 6'
        with self.assertRaisesRegex(ProtocolError, 'displayed faction tally'):
            contract.validate_output(changed, self.prior, self.fixture)

    def test_morgan_choice_or_geometry_change_is_rejected(self):
        changed = deepcopy(self.output)
        changed['trace'][5]['paint']['seats'][3]['choice']['label'] = 'NAY'
        with self.assertRaisesRegex(ProtocolError, 'painted seat vote, weights or geometry'):
            contract.validate_output(changed, self.prior, self.fixture)

    def test_unrelated_change_to_map_or_treasury_is_rejected(self):
        for field in ('map', 'treasury'):
            changed = deepcopy(self.output)
            point = changed['trace'][-1]
            if field == 'map':
                point['map_census']['visible_tile_count_by_player'][4] += 1
            else:
                point['world']['diplomacy']['relationships']['player:7']['energy'] += 1
            with self.assertRaisesRegex(ProtocolError, 'changed an all-player or map field'):
                contract.validate_output(changed, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
