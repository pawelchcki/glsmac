"""Asset-free checks for the original expenses and reciprocal-tech outcomes."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import first_contact_tech_expenses_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-tech-expenses.json'
PREFIX_CASES = contract.SOURCE.parent / 'cases/first-contact-active-channel.json'


class OriginalIncomingTechExpenses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(contract.CASES)
        cls.record = read_json(RECORD)
        cls.cases = validate_observations(cls.record, cls.suite)
        prior = validate_observations(read_json(contract.base.PREFIX_RECORD), read_json(PREFIX_CASES))
        cls.prior = prior[contract.base.PREFIX_CASE]['checkpoints'][4]['state']

    def capture(self, branch):
        case = next(case for case in self.suite['cases'] if case['input']['fixture']['branch'] == branch)
        return deepcopy(self.cases[case['id']]['checkpoints']), deepcopy(case['input']['fixture'])

    @staticmethod
    def at(points, phase):
        return next(point['state'] for point in points if point['id'] == phase)

    def test_repeated_routes_share_the_original_request(self):
        self.assertEqual(self.record['repeat'], 2)
        expense, _ = self.capture('expenses-then-gift')
        reciprocal, _ = self.capture('counterbarter')
        self.assertEqual([len(expense), len(reciprocal)], [10, 9])
        contract.compare_cases([{'output': {'checkpoints': points}} for points in (expense, reciprocal)])
        request = self.at(expense, 'charter-request')['expenses_presentation']
        self.assertEqual(request['native_geometry']['native_list'], {'count': 5, 'selected': 0})
        self.assertEqual(request['paint']['choices'][2]['label'], '25 CREDITS TO COVER MY EXPENSES')

    def test_refusal_precedes_the_unpaid_transfer(self):
        points, fixture = self.capture('expenses-then-gift')
        outcome = contract.normalize(points, fixture, self.prior)
        self.assertEqual(outcome, self.at(points, 'commlink-open')['tech_expenses']['outcome'])
        self.assertEqual((outcome['requested_expenses'], outcome['credits_transferred']), (25, 0))
        phases = ('expenses-highlighted', 'cannot-afford', 'free-transfer-highlighted', 'treaty-offer')
        masks = [self.at(points, phase)['tech_expenses']['ownership_mask'] for phase in phases]
        self.assertEqual(masks, [2, 2, 2, 6])
        for phase in phases:
            relationships = self.at(points, phase)['diplomacy']['relationships']
            self.assertEqual([relationships[p]['energy'] for p in ('player:1', 'player:2')], [11, 10])

    def test_reciprocal_offer_has_distinct_original_refusal_and_no_transfer(self):
        points, fixture = self.capture('counterbarter')
        outcome = contract.normalize(points, fixture, self.prior)
        self.assertEqual(outcome, self.at(points, 'commlink-open')['tech_expenses']['outcome'])
        self.assertEqual((outcome['requested_expenses'], outcome['technology_transferred']), (None, False))
        refusal = self.at(points, 'counterbarter-refused')['expenses_presentation']['paint']
        self.assertEqual(refusal['topics'][0]['label'], 'CANNOT TRUST YOU WITH THAT INFORMATION')
        self.assertEqual(refusal['choices'][0]['id'], 'insist-on-counterbarter')
        end = self.at(points, 'commlink-open')
        self.assertEqual([end['research'][owner]['owned_tech_ids'] for owner in ('player:1', 'player:2')],
                         [[6], [43]])

    def test_measured_distinct_highlights_and_final_truce(self):
        for branch, highlight, selected in (
            ('expenses-then-gift', 'expenses-highlighted', 2),
            ('counterbarter', 'counterbarter-highlighted', 3),
        ):
            points, _ = self.capture(branch)
            view = self.at(points, highlight)['expenses_presentation']
            measured = [row for row in view['paint']['choices'] if row['highlighted']]
            self.assertEqual([row['index'] for row in measured], [selected])
            self.assertEqual(view['native_geometry']['native_list'], {'count': 5, 'selected': selected})
            self.assertEqual(measured[0]['bounds'], [211, 305 + 22 * selected, 808, 325 + 22 * selected])
            end = self.at(points, 'commlink-open')['expenses_presentation']['paint']
            self.assertEqual(end['relationship'], {'label': 'TRUCE', 'bounds': [980, 369, 1015, 376]})

    def test_altered_funds_or_diplomacy_are_rejected(self):
        points, fixture = self.capture('expenses-then-gift')
        refused = self.at(points, 'cannot-afford')
        refused['diplomacy']['relationships']['player:2']['energy'] = 25
        with self.assertRaisesRegex(ProtocolError, 'treasury or diplomacy'):
            contract.normalize(points, fixture, self.prior)

    def test_early_transfer_is_rejected(self):
        points, fixture = self.capture('expenses-then-gift')
        highlight = self.at(points, 'free-transfer-highlighted')
        highlight['tech_expenses']['ownership_mask'] = 6
        highlight['research']['player:2']['owned_tech_ids'] = [6, 43]
        with self.assertRaisesRegex(ProtocolError, 'ownership chronology'):
            contract.normalize(points, fixture, self.prior)

    def test_moved_choice_outside_the_native_list_is_rejected(self):
        points, fixture = self.capture('counterbarter')
        refusal = self.at(points, 'counterbarter-refused')['expenses_presentation']
        refusal['paint']['choices'][0]['bounds'][0] -= 20
        with self.assertRaisesRegex(ProtocolError, 'painted choice bounds'):
            contract.normalize(points, fixture, self.prior)

    def test_reordered_watched_status_write_is_rejected(self):
        points, fixture = self.capture('expenses-then-gift')
        events = points[-1]['state']['tech_expenses']['events']
        events[7], events[13] = events[13], events[7]
        with self.assertRaisesRegex(ProtocolError, 'directed writes changed order'):
            contract.normalize(points, fixture, self.prior)


if __name__ == '__main__':
    unittest.main()
