"""Asset-free checks for the original human Governor's two Council gates."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_geometry
from protocol import ProtocolError
from ui import planetary_council_cooldown_contract as recall
from ui import planetary_global_trade_vote_contract as trade
from ui import planetary_governor_cooldown_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-governor-cooldown.json'


class PlanetaryGovernorCooldownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.fixture = cls.case['input']['fixture']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.prior = validate_observations(read_json(recall.PRIOR), read_json(trade.CASES))[recall.PRIOR_CASE]
        cls.points = {point['id']: point for point in cls.output['trace']}

    def test_repeat_declares_each_original_fixture_change(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['prior_trade_sha256'],
                         hashlib.sha256(recall.PRIOR.read_bytes()).hexdigest())
        self.assertEqual(self.output['pre_editor']['research']['player:1']['owned_tech_ids'], [6, 17, 61])
        self.assertEqual(self.output['population_increments'], [1, 2, 3])
        self.assertEqual(self.output['setup'][-1]['editor'], {'active': False, 'used': True})
        self.assertEqual(len(self.output['trace']), 26)
        contract.validate_output(self.output, self.prior, self.fixture)

    def test_human_election_weights_and_real_welcome(self):
        board = self.points['open-election']['native']['election']
        self.assertEqual(board['vote_weights'], [3, 1, 1, 1, 1, 1, 2])
        self.assertEqual(board['faction_votes'], [0, -3, -3, -3, -3, -3, 7])
        picked = self.points['highlight-deirdre']['paint']
        self.assertEqual([row['label'] for row in picked['rows']], ['ABSTAIN', 'DEIRDRE', 'LAL'])
        self.assertEqual(picked['rows'][1]['bounds'], [183, 432, 838, 452])
        self.assertTrue(picked['rows'][1]['highlighted'])
        result = self.points['cast-deirdre']
        self.assertEqual(result['native']['election']['governor'], 1)
        self.assertEqual(result['paint']['outcome']['text'], 'DEIRDRE ELECTED')
        self.assertEqual(result['paint']['tally']['deirdre']['text'], 'DEIRDRE: 3')
        self.assertEqual(result['paint']['tally']['lal']['text'], 'LAL: 2')
        self.assertEqual(result['paint']['seats'][3]['id'], 'deirdre')
        welcome = self.points['governor-welcome']['paint']
        self.assertEqual(welcome['caption']['text'], 'PLANETARY GOVERNOR')
        self.assertEqual(welcome['buttons']['ok'], [182, 442, 840, 462])
        self.assertEqual(len(welcome['message']), 7)

    def test_original_veto_button_records_nay_on_the_already_opposed_motion(self):
        first = self.points['2101-trade-ballot']
        self.assertEqual(first['paint']['buttons']['veto'], [432, 656, 592, 676])
        self.assertEqual(set(first['paint']['buttons']), {'yea', 'veto', 'abstain'})
        self.assertEqual(first['paint']['tally']['nay']['text'], 'NAY: 5')
        result = self.points['2101-trade-veto']
        self.assertEqual(result['election']['faction_votes'], [-2, -2, -2, -3, -2, -2, -2])
        self.assertEqual(result['paint']['seats'][3]['choice']['text'], 'NAY')
        self.assertEqual(result['paint']['tally']['nay']['text'], 'NAY: 6')
        self.assertEqual(result['paint']['outcome']['text'], 'MEASURE FAILS')
        self.assertEqual(result['election']['outcome_code'], -1)

    def test_ten_actual_turns_and_starvation_dismissals(self):
        calendar = self.output['calendar']
        self.assertEqual([entry['turn'] for entry in calendar], list(range(2, 12)))
        self.assertEqual([entry['capital_population'] for entry in calendar], [2] + [1] * 9)
        self.assertTrue(all(entry['election']['governor'] == 1 and len(entry['actors']) == 7 for entry in calendar))
        for entry in calendar[:2]:
            paint = entry['prompts'][0]['paint']
            self.assertEqual(paint['highlighted_after'], 'PROCEED')
            self.assertEqual(paint['choices'][1]['bounds'], [183, 442, 838, 462])
            self.assertEqual(paint['control']['bounds'], [514, 472, 838, 492])

    def test_new_motion_opens_at_ten_years_while_same_proposal_remains_blocked(self):
        before = self.points['2110-charter-notice']
        self.assertEqual(before['world']['turn'], 10)
        self.assertEqual(before['paint']['message'][-1]['text'], 'COUNCIL IN M.Y. 2101.')
        self.assertEqual(self.points['2110-charter-return']['election'], before['election'])
        same = self.points['2111-trade-proposal-notice']
        self.assertEqual(same['world']['turn'], 11)
        self.assertEqual([line['text'] for line in same['paint']['message']], list(contract.REPEAT_NOTICE))
        self.assertEqual(same['election'], before['election'])
        rows = [self.points[f'{year}-charter-selected']['paint']['choices'][2] for year in (2110, 2111)]
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(rows[0]['bounds'], [183, 458, 838, 478])
        opened = self.points['2111-charter-ballot']
        self.assertEqual(opened['election']['faction_votes'], [0, -1, -3, -2, -1, -1, -2])
        self.assertEqual(opened['election']['proposal_code'], 8)
        self.assertEqual(opened['election']['outcome_code'], 0)
        self.assertEqual(opened['paint']['tally']['yea']['text'], 'YEA: 3')
        self.assertEqual(opened['paint']['tally']['nay']['text'], 'NAY: 2')

    def test_editor_and_charter_locations_can_be_filtered_by_checkpoint(self):
        geometry = list(walk_geometry(self.output, ('rectangle',)))
        for checkpoint, button in (
            ('editor-warning', self.output['setup'][1]['paint']['ok']),
            ('2111-charter-ballot', self.points['2111-charter-ballot']['paint']['buttons']['veto']),
        ):
            with self.subTest(checkpoint=checkpoint):
                self.assertTrue(any(row[3:] == (checkpoint, VIEWPORT_SPACE, button) for row in geometry))

    def test_unverified_election_and_skipped_year_are_rejected(self):
        changed = deepcopy(self.output)
        changed['trace'][5]['native']['election']['governor'] = 7
        with self.assertRaisesRegex(ProtocolError, 'vote weights, result or office'):
            contract.validate_output(changed, self.prior, self.fixture)
        changed = deepcopy(self.output)
        del changed['calendar'][5]
        with self.assertRaisesRegex(ProtocolError, 'skipped an ordinary year'):
            contract.validate_output(changed, self.prior, self.fixture)

    def test_substituted_cooldown_and_cast_final_vote_are_rejected(self):
        changed = deepcopy(self.output)
        same = next(point for point in changed['trace'] if point['id'] == '2111-trade-proposal-notice')
        same['paint']['message'][0]['text'] = 'THE SAME PROPOSAL CANNOT BE MADE MORE THAN ONCE IN 10 YEARS.'
        with self.assertRaisesRegex(ProtocolError, 'separate proposal cooldown'):
            contract.validate_output(changed, self.prior, self.fixture)
        changed = deepcopy(self.output)
        changed['trace'][-1]['election']['outcome_code'] = 1
        with self.assertRaisesRegex(ProtocolError, 'uncalled Charter ballot'):
            contract.validate_output(changed, self.prior, self.fixture)


if __name__ == '__main__':
    unittest.main()
