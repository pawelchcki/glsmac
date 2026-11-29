"""Asset-free checks for the original incoming Hive technology-for-Blood-Truce evidence."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import first_contact_tech_for_truce_contract as contract


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-tech-for-truce.json'
PREFIX_CASES = contract.SOURCE.parent / 'cases/first-contact-active-channel.json'


class OriginalIncomingTechForTruce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(contract.CASES)
        cls.record = read_json(RECORD)
        cls.cases = validate_observations(cls.record, cls.suite)
        baseline = validate_observations(read_json(contract.PREFIX_RECORD), read_json(PREFIX_CASES))
        cls.prior = baseline[contract.PREFIX_CASE]['checkpoints'][contract.PREFIX_LENGTH - 1]['state']

    def observations(self, branch):
        case = next(case for case in self.suite['cases'] if case['input']['fixture']['reply'] == branch)
        return deepcopy(self.cases[case['id']]['checkpoints']), deepcopy(case['input']['fixture'])

    @staticmethod
    def at(points, phase):
        return next(point['state'] for point in points if point['id'] == phase)

    def test_complete_original_repeats_share_the_same_incoming_demand(self):
        self.assertEqual(self.record['repeat'], 2)
        paid, _ = self.observations('pledge')
        free, _ = self.observations('reject')
        self.assertEqual([len(paid), len(free)], [12, 11])
        contract.compare_cases([{'output': {'checkpoints': points}} for points in (paid, free)])
        prompt = self.at(paid, 'ai-tech-demand')['tech_truce_presentation']
        self.assertEqual(prompt['native_geometry']['native_list'], {'count': 3, 'selected': 0})
        self.assertEqual([row['bounds'] for row in prompt['paint']['choices'][:2]],
                         [[211, 305, 808, 325], [211, 327, 808, 347]])

    def test_transfer_precedes_separate_truce_acceptance(self):
        points, fixture = self.observations('pledge')
        self.assertEqual(contract.normalize(points, fixture, self.prior),
                         self.at(points, 'commlink-open')['technology_for_truce']['outcome'])
        selected = self.at(points, 'transmit-highlighted')
        paid = self.at(points, 'blood-truce-offer')
        accepted = self.at(points, 'accepted-blood-truce')
        self.assertEqual([state['technology_for_truce']['ownership_mask'] for state in (selected, paid, accepted)],
                         [2, 6, 6])
        self.assertEqual([state['diplomacy']['relationships']['player:1']['status'][2]
                          for state in (selected, paid, accepted)], [0x10, 0x05000010, 0x05000204])
        self.assertEqual(paid['tech_truce_presentation']['paint']['status']['label'], "V'DTTA")
        self.assertEqual(accepted['tech_truce_presentation']['paint']['status']['label'], 'TRUCE')

    def test_rejecting_technology_can_still_end_in_truce(self):
        points, fixture = self.observations('reject')
        self.assertEqual(contract.normalize(points, fixture, self.prior),
                         self.at(points, 'commlink-open')['technology_for_truce']['outcome'])
        offered = self.at(points, 'free-truce-offer')
        self.assertEqual(offered['tech_truce_presentation']['paint']['choices'][0]['id'], 'accept-apology')
        self.assertEqual({point['state']['technology_for_truce']['ownership_mask'] for point in points}, {2})
        end = self.at(points, 'commlink-open')
        self.assertEqual(end['research']['player:2']['owned_tech_ids'], [43])
        self.assertEqual(end['tech_truce_presentation']['paint']['relationship'],
                         {'label': 'TRUCE', 'bounds': [980, 369, 1015, 376]})

    def test_wrong_declared_direction_is_rejected(self):
        points, fixture = self.observations('pledge')
        fixture['directed_words'][1]['initial_status'] = 0
        with self.assertRaisesRegex(ProtocolError, 'alternative or checkpoint sequence'):
            contract.normalize(points, fixture, self.prior)

    def test_early_ownership_change_is_rejected(self):
        points, fixture = self.observations('pledge')
        selected = self.at(points, 'transmit-highlighted')
        selected['technology_for_truce']['ownership_mask'] = 6
        selected['research']['player:2']['owned_tech_ids'] = [6, 43]
        with self.assertRaisesRegex(ProtocolError, 'ownership chronology'):
            contract.normalize(points, fixture, self.prior)

    def test_unrelated_faction_energy_change_is_rejected(self):
        points, fixture = self.observations('reject')
        accepted = self.at(points, 'accepted-blood-truce')
        accepted['diplomacy']['relationships']['player:7']['energy'] += 1
        with self.assertRaisesRegex(ProtocolError, 'diplomatic chronology'):
            contract.normalize(points, fixture, self.prior)

    def test_painted_choice_outside_native_list_is_rejected(self):
        points, fixture = self.observations('reject')
        request = self.at(points, 'ai-tech-demand')
        request['tech_truce_presentation']['paint']['choices'][0]['bounds'][0] -= 15
        with self.assertRaisesRegex(ProtocolError, 'painted choice bounds'):
            contract.normalize(points, fixture, self.prior)

    def test_reordered_status_write_is_rejected(self):
        points, fixture = self.observations('pledge')
        events = points[-1]['state']['technology_for_truce']['events']
        events[7], events[9] = events[9], events[7]
        with self.assertRaisesRegex(ProtocolError, 'directed writes changed order'):
            contract.normalize(points, fixture, self.prior)


if __name__ == '__main__':
    unittest.main()
