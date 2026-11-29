"""Asset-free guards for the original nineteen/twenty-year Council boundary."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_council_elapsed_contract as contract
from ui import planetary_incoming_governor_contract as incoming


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-planetary-council-elapsed.json'


class PlanetaryCouncilElapsedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.case, = suite['cases']
        cls.record = read_json(RECORD)
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        prior_suite = read_json(incoming.CASES)
        precursor, = prior_suite['cases']
        cls.prior = validate_observations(read_json(contract.INCOMING_RECORD), prior_suite)[precursor['id']]
        cls.calendar = cls.output['calendar']
        cls.boundary = {point['id']: point for point in cls.output['boundary']}

    def test_repeat_tracks_every_ordinary_turn_after_the_accepted_election(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['incoming_reference_sha256'],
                         hashlib.sha256(contract.INCOMING_RECORD.read_bytes()).hexdigest())
        self.assertEqual([entry['year'] for entry in self.calendar], list(range(2103, 2122)))
        self.assertEqual([entry['turn'] for entry in self.calendar], list(range(3, 22)))
        self.assertTrue(all(len(entry['actors']) == 7 for entry in self.calendar))
        self.assertTrue(all(entry['election']['governor'] == 7 for entry in self.calendar))
        contract.validate_output(self.output, self.prior)

    def test_observed_prompt_dismissals_include_the_optional_workshop_default(self):
        prompts = {row['year']: [entry['id'] for entry in row['prompts']] for row in self.calendar if row['prompts']}
        self.assertEqual(prompts, {year: list(ids) for year, ids in contract.DISMISSALS.items()})
        self.assertEqual(sum(map(len, prompts.values())), 7)
        declined = self.calendar[2119 - 2103]['prompts'][1]['paint']
        self.assertEqual(declined['selected'], {'label': 'NO.', 'bounds': [182, 340, 839, 360]})
        self.assertEqual(declined['second_row'], [182, 362, 839, 382])
        self.assertEqual(declined['control']['bounds'], [182, 392, 839, 412])

    def test_same_motion_is_blocked_at_nineteen_years_with_unchanged_election(self):
        blocked = self.boundary['2120-notice']
        closed = self.boundary['2120-acknowledged']
        self.assertEqual(blocked['world']['turn'], 20)
        self.assertEqual(blocked['paint']['message'][-1]['text'], 'COUNCIL IN M.Y. 2101.')
        self.assertEqual(blocked['paint']['buttons']['ok'], [182, 422, 840, 442])
        self.assertEqual(blocked['election'], closed['election'])
        self.assertEqual(closed['world'], self.boundary['2120-commlink']['world'])
        motion = [self.boundary[f'{year}-selected']['paint']['choices'][1] for year in (2120, 2121)]
        self.assertEqual(motion[0], motion[1])
        self.assertEqual(motion[0]['bounds'], [183, 442, 838, 462])

    def test_twentieth_year_opens_actual_uncast_governor_centered_board(self):
        point = self.boundary['2121-ballot']
        self.assertEqual(point['world']['turn'], 21)
        self.assertEqual(point['map_census']['tile_count'], 1600)
        election = point['election']
        self.assertEqual((election['governor'], election['proposal_code'], election['outcome_code']), (7, 3, 0))
        self.assertEqual(election['faction_votes'], [0, -2, -2, -1, -2, -2, -2])
        self.assertEqual(election['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        board = point['paint']
        self.assertEqual(board['tally']['yea']['text'], 'YEA: 1')
        self.assertEqual(board['tally']['nay']['text'], 'NAY: 5')
        self.assertEqual((board['seats'][3]['id'], board['seats'][3]['bounds']), ('lal', [452, 189, 572, 511]))
        self.assertEqual(board['seats'][-1]['choice']['label'], 'YEA')
        self.assertEqual(set(board['buttons']), {'yea', 'nay', 'abstain'})

    def test_skipped_turn_and_missing_original_prompt_are_rejected(self):
        edited = deepcopy(self.output)
        del edited['calendar'][4]
        with self.assertRaisesRegex(ProtocolError, 'skipped an ordinary turn'):
            contract.validate_output(edited, self.prior)
        edited = deepcopy(self.output)
        del edited['calendar'][2112 - 2103]['prompts'][2]
        with self.assertRaisesRegex(ProtocolError, 'prompt dismissals'):
            contract.validate_output(edited, self.prior)

    def test_stale_treasury_paint_after_the_native_year_rolls_is_rejected(self):
        edited = deepcopy(self.output)
        edited['calendar'][-1]['paint']['displayed_energy']['value'] = 30
        with self.assertRaisesRegex(ProtocolError, 'settled Council calendar evidence'):
            contract.validate_output(edited, self.prior)

    def test_wrong_previous_call_or_premature_open_ballot_is_rejected(self):
        edited = deepcopy(self.output)
        edited['boundary'][3]['paint']['message'][-1]['text'] = 'COUNCIL IN M.Y. 2102.'
        with self.assertRaisesRegex(ProtocolError, 'cooldown notice wording'):
            contract.validate_output(edited, self.prior)
        edited = deepcopy(self.output)
        edited['boundary'][3]['election'] = deepcopy(edited['boundary'][-1]['election'])
        with self.assertRaisesRegex(ProtocolError, 'replaced too early'):
            contract.validate_output(edited, self.prior)

    def test_casting_the_final_ballot_or_removing_a_faction_is_rejected(self):
        edited = deepcopy(self.output)
        edited['boundary'][-1]['election']['faction_votes'][0] = -1
        with self.assertRaisesRegex(ProtocolError, 'uncast at-threshold'):
            contract.validate_output(edited, self.prior)
        edited = deepcopy(self.output)
        edited['boundary'][-1]['world']['players'].pop()
        with self.assertRaisesRegex(ProtocolError, 'owner|world at'):
            contract.validate_output(edited, self.prior)


if __name__ == '__main__':
    unittest.main()
