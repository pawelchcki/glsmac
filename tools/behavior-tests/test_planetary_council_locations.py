"""Check recorded original Council availability, agenda and ballot without assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_council_locations_contract as contract


DIRECTORY = Path(__file__).resolve().parent
UI = DIRECTORY / 'ui'
STATE = DIRECTORY / 'state_trace'


class PlanetaryCouncilLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/planetary-council-locations.json')
        cls.path = UI / 'observations/smacx-gog-2.0-planetary-council-locations.json'
        cls.record = read_json(cls.path)
        results = validate_observations(cls.record, suite)
        cls.hive, cls.all = [(case['input'], results[case['id']]) for case in suite['cases']]

    def test_contact_baselines_match_independent_original_opening(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '77abb45d0cdff172d2d6de39c1dd5771cd0421695589929bdb71beb5e4210e8a')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        suite = read_json(STATE / 'cases/hive-commlink-negotiation.json')
        observations = read_json(STATE / 'observations/smacx-gog-2.0-hive-commlink-negotiation.json')
        old, = validate_observations(observations, suite).values()
        old_world = {key: value for key, value in old['checkpoints'][0]['state'].items() if key != 'diplomacy_ui'}
        for fixture, result in (self.hive, self.all):
            contract.validate_output(result, fixture)
            expected = deepcopy(old_world)
            pairs = expected['diplomacy']['relationships']
            for contact in fixture['gaian_known_contacts']:
                pairs['player:1']['status'][contact] = 8
                pairs[f'player:{contact}']['status'][1] = 8
            self.assertEqual(result['baseline'], expected)

    def test_hive_only_shows_contact_requirement_and_dismisses_to_commlink(self):
        _, observed = self.hive
        initial, _, opened, dismissed = observed['trace']
        self.assertEqual(initial['commlink_widgets'], [])
        self.assertEqual(opened['main_paint']['reason'], 'all-active-players-need-commlink')
        self.assertEqual(opened['main_paint']['buttons'], {'ok': [182, 422, 840, 442]})
        self.assertEqual(opened['popup_widgets'][0]['viewport_bounds'], [149, 255, 907, 555])
        self.assertEqual(opened['popup_widgets'][1]['viewport_bounds'], opened['main_paint']['buttons']['ok'])
        self.assertEqual(opened['commlink_paint']['contacts'], [{'id': 'yang', 'glyph_bounds': [897, 369, 932, 378]}])
        self.assertEqual(dismissed['popup_widgets'], [])
        self.assertEqual(dismissed['state_sha256'], initial['state_sha256'])
        self.assertIsNone(observed['ballot_state'])

    def test_full_contacts_open_the_selected_agenda_and_seven_seat_ballot(self):
        _, result = self.all
        _, links, agenda, ballot = result['trace']
        self.assertEqual([row['id'] for row in links['commlink_paint']['contacts']], list(contract.CONTACTS))
        self.assertEqual(agenda['native_list'], {'count': 1, 'selected': 0})
        self.assertEqual(agenda['main_paint']['choices'], [{'id': 'elect-planetary-governor', 'highlighted': True,
                                                          'bounds': [183, 420, 838, 440],
                                                          'glyph_bounds': [187, 424, 359, 437]}])
        self.assertEqual(agenda['main_paint']['buttons'], {'ok': [184, 450, 508, 470], 'cancel': [514, 450, 838, 470]})
        self.assertEqual(ballot['council_window']['viewport_bounds'], [122, 160, 934, 555])
        self.assertEqual(ballot['vote_widget']['viewport_bounds'], [269, 656, 756, 676])
        seats = ballot['main_paint']['seats']
        self.assertEqual([(row['id'], row['votes']) for row in seats], [(name, 1) for name in contract.LEADERS[:-1]] + [('lal', 2)])
        self.assertEqual(seats[0]['portrait'], [155, 190, 251, 305])
        self.assertEqual(seats[-1]['bounds'], [772, 189, 870, 471])
        self.assertEqual(ballot['council_fields']['governor'], -1)
        self.assertEqual(ballot['council_fields']['votes'], [0] * 8)

    def test_opening_ballot_establishes_only_the_thirty_directed_rival_contacts(self):
        _, result = self.all
        pre = result['baseline']['diplomacy']['relationships']
        post = result['ballot_state']['diplomacy']['relationships']
        changes = [(name, slot, before, after) for name, row in pre.items()
                   for slot, (before, after) in enumerate(zip(row['status'], post[name]['status'], strict=True))
                   if before != after]
        self.assertEqual(changes, [(f'player:{owner}', peer, 0, 8) for owner in range(2, 8)
                                   for peer in range(2, 8) if owner != peer])

    def test_missing_ballot_seat_wrong_native_selection_and_unrelated_change_are_rejected(self):
        fixture, observed = self.all
        output = deepcopy(observed)
        output['trace'][-1]['main_paint']['seats'].pop()
        with self.assertRaisesRegex(ProtocolError, 'all seven vote displays'):
            contract.validate_output(output, fixture)
        output = deepcopy(observed)
        output['trace'][2]['native_list']['selected'] = 1
        with self.assertRaisesRegex(ProtocolError, 'native focus differs'):
            contract.validate_output(output, fixture)
        output = deepcopy(observed)
        output['ballot_state']['diplomacy']['relationships']['player:3']['friction'][4] += 1
        with self.assertRaisesRegex(ProtocolError, 'unexpected all-player state'):
            contract.validate_output(output, fixture)


if __name__ == '__main__':
    unittest.main()
