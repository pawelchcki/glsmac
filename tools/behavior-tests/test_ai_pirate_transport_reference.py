"""Asset-free checks for the original Pirates' port and offshore Foil actions."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_pirate_transport_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-pirate-transport.json'


class OriginalPirateTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(REFERENCE)
        results = validate_observations(cls.record, suite)
        cls.routes = {}
        for case in suite['cases']:
            fixture = case['input']['fixture']
            label = 'offshore' if fixture['initial_foil_placement'] == contract.SITES['offshore'] else 'port'
            points = results[case['id']]['checkpoints']
            cls.routes[label] = (fixture, points, points[-1]['state']['pirate_transport_trace'])

    def test_repeated_provenance_and_complete_world(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['map_sha256'],
                         '4c9d59412c457c5e11b1e79ddcd7a1ba4c462a148899098ce67f05ca76da878c')
        self.assertEqual(self.record['reference']['roster_input_sha256'],
                         '799315cce823a9146a7320d82fadcc18a70642aac0d1fdbf29e5195834672ada')
        for label, (fixture, points, result) in self.routes.items():
            with self.subTest(label=label):
                self.assertEqual(contract.normalize(points, fixture, result['events']), result)
                for point in points:
                    state = point['state']
                    self.assertEqual((len(state['players']), len(state['units']), len(state['bases'])), (7, 9, 8))
                    self.assertEqual(state['naval_designs']['3'], contract.DESIGN)

    def test_only_initial_foil_placement_varies_and_other_factions_agree(self):
        port_input, port_points, _ = self.routes['port']
        offshore_input, offshore_points, _ = self.routes['offshore']
        self.assertEqual(dict(port_input, initial_foil_placement=[1, 75]), offshore_input)
        self.assertEqual(port_points[0], offshore_points[0])
        port, offshore = (points[-1]['state'] for points in (port_points, offshore_points))
        for state in ('players', 'bases', 'research', 'diplomacy'):
            self.assertEqual(port[state], offshore[state])
        self.assertEqual([u['native_slot'] for u, v in zip(port['units'], offshore['units'], strict=True) if u != v], [8])

    def test_port_action_accounting_without_displacement(self):
        _, points, result = self.routes['port']
        self.assertEqual(len(result['events']), 13)
        self.assertEqual(result['complete_position_writes'], [])
        self.assertEqual([(row['slot'], row['result']) for row in result['events'] if row['kind'] == 'unit-action-return'],
                         [(8, 1), (7, 1), (8, 1)])
        foil = points[-1]['state']['transport_pair']['actors'][1]
        self.assertEqual((foil['tile'], foil['order'], foil['spent']), ([2, 76], 24, 9))

    def test_offshore_foil_crosses_wrap_and_docks(self):
        _, points, result = self.routes['offshore']
        self.assertEqual(len(result['events']), 47)
        self.assertEqual([(item['tile'], item['movement_spent_thirds']) for item in result['complete_position_writes']],
                         [([1, 75], 3), ([39, 75], 3), ([39, 75], 6), ([37, 75], 6)])
        self.assertEqual(result['events'][6]['actors'][1]['order_words'], [2, 76])
        self.assertEqual(result['events'][7]['actors'][1]['order_words'], [37, 75])
        self.assertEqual(points[-1]['state']['transport_pair']['actors'][1]['tile'], [37, 75])

    def test_scout_unboarded_and_viewport_locations_present(self):
        for label, (_, points, result) in self.routes.items():
            with self.subTest(label=label):
                self.assertEqual(result['scout_boarding_word_writes'], 0)
                self.assertFalse(result['scout_boarded_foil'])
                for index, point in enumerate(points):
                    state = point['state']
                    scout = state['transport_pair']['actors'][0]
                    self.assertEqual((scout['tile'], scout['order'], scout['order_words']),
                                     ([2, 76], 2, [2, 71 if index == 2 else 72]))
                    self.assertEqual(state['presentation']['native']['camera'][:3], [0, 13, 53])
                    paint = state['presentation']['paint']['elements']
                    self.assertEqual(paint['gaia-city']['bounds'], [488, 324, 569, 335])
                    self.assertEqual(paint['gaia-governor']['bounds'], [489, 338, 569, 349])
                    self.assertEqual(paint['turn-complete']['bounds'], [839, 579, 957, 589])

    def test_rejects_unrelated_placement_or_invented_cargo(self):
        fixture, points, result = self.routes['offshore']
        changed = deepcopy(points)
        changed[1]['state']['transport_pair']['actors'][0]['order_words'][0] = 8
        with self.assertRaisesRegex(ProtocolError, 'unrelated actor, order word or tile'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(points)
        changed[-1]['state']['transport_pair']['actors'][0]['order'] = 1
        with self.assertRaisesRegex(ProtocolError, 'cargo order or movement account'):
            contract.normalize(changed, fixture, result['events'])

    def test_rejects_invented_coordinate_or_action_owner(self):
        fixture, points, result = self.routes['offshore']
        changed = deepcopy(result['events'])
        changed[22]['actors'][1]['tile'] = [0, 74]
        with self.assertRaisesRegex(ProtocolError, 'missed the wrapped route'):
            contract.normalize(points, fixture, changed)
        changed = deepcopy(result['events'])
        changed[43]['actors'][0]['owner'] = 1
        with self.assertRaisesRegex(ProtocolError, 'changed the actor, cargo state'):
            contract.normalize(points, fixture, changed)


if __name__ == '__main__':
    unittest.main()
