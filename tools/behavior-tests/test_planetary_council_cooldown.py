"""Asset-free checks for the original near-term Council recall."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_council_cooldown_contract as contract
from ui import planetary_global_trade_vote_contract as trade


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-council-cooldown.json'


class PlanetaryCouncilCooldownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(contract.PRIOR), read_json(trade.CASES))[contract.PRIOR_CASE]
        cls.trace = cls.output['trace']

    def test_two_fresh_runs_match_all_seven_frozen_steps(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['prior_trade_sha256'],
                         hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(self.trace[:7], self.prior['trace'])
        self.assertEqual(len(self.trace), 11)
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_reopened_agenda_preserves_both_motions_and_selects_trade(self):
        reopened, selected = self.trace[7:9]
        self.assertEqual(reopened['native']['native_list'], {'count': 2, 'selected': 0})
        self.assertEqual(selected['native']['native_list'], {'count': 2, 'selected': 1})
        self.assertEqual([choice['label'] for choice in selected['paint']['choices']], list(trade.MOTIONS))
        self.assertEqual(selected['paint']['choices'][1]['bounds'], [183, 442, 838, 462])
        self.assertTrue(selected['paint']['choices'][1]['highlighted'])

    def test_original_notice_and_acknowledgment_have_measured_bounds(self):
        notice, closed = self.trace[9:]
        self.assertEqual([line['text'] for line in notice['paint']['message']], list(contract.NOTICE))
        self.assertEqual([line['glyph_bounds'] for line in notice['paint']['message']],
                         [[389, 293, 836, 308], [388, 313, 811, 328], [389, 333, 531, 345]])
        self.assertEqual(notice['paint']['buttons'], {'ok': [182, 422, 840, 442]})
        self.assertIsNone(notice['native']['native_list'])
        self.assertEqual(closed['native']['focused_widget']['id'], 'detail-map-control')
        self.assertIn('commlink', closed['paint'])
        self.assertEqual(closed['world']['diplomacy']['modal'], 0)

    def test_frozen_faction_tally_and_world_through_original_ok(self):
        baseline = self.trace[6]
        election = baseline['native']['election']
        self.assertEqual(election['faction_votes'], [-1, -2, -2, -3, -2, -2, -2])
        self.assertEqual(election['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual((election['proposal_code'], election['outcome_code']), (3, -1))
        for point in self.trace[7:]:
            self.assertEqual(point['native']['election'], election)
            self.assertFalse(point['native']['council_window']['subtree_visible'])
            self.assertEqual(point['world']['turn'], 1)
            self.assertEqual(point['map_census'], baseline['map_census'])
            self.assertEqual(len(point['map_census']['visible_tile_count_by_player']), 7)

    def test_incorrect_tally_and_changed_terrain_are_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][9]['native']['election']['faction_votes'][4] = -1
        with self.assertRaisesRegex(ProtocolError, 'failed tally'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][10]['map_census']['visible_tile_count_by_player'][6] += 1
        with self.assertRaisesRegex(ProtocolError, 'all-player field or map'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_notice_rule_and_ok_geometry_cannot_be_substituted(self):
        edited = deepcopy(self.output)
        edited['trace'][9]['paint']['message'][1]['text'] = '20 YEARS.'
        with self.assertRaisesRegex(ProtocolError, 'wording or geometry'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][9]['paint']['buttons']['ok'][0] += 2
        with self.assertRaisesRegex(ProtocolError, 'native or painted controls'):
            contract.validate_output(edited, self.prior, self.fixture)

    def test_world_change_and_wrong_restored_focus_are_rejected(self):
        edited = deepcopy(self.output)
        edited['trace'][8]['world']['diplomacy']['relationships']['player:4']['energy'] += 1
        with self.assertRaisesRegex(ProtocolError, 'all-player field or map'):
            contract.validate_output(edited, self.prior, self.fixture)
        edited = deepcopy(self.output)
        edited['trace'][-1]['native']['focused_widget']['id'] = 'world-map-control'
        with self.assertRaisesRegex(ProtocolError, 'restore the Commlink and native focus'):
            contract.validate_output(edited, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
