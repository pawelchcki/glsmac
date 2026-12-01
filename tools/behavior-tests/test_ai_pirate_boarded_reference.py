"""Asset-free checks for original AI cargo carriage, release and landing."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_pirate_boarded_contract as contract


OBSERVATIONS = contract.SOURCE.parent / 'observations'
REFERENCE = OBSERVATIONS / 'smacx-gog-2.0-ai-pirate-boarded.json'
UNBOARDED = OBSERVATIONS / 'smacx-gog-2.0-ai-pirate-transport.json'


class OriginalPirateBoardedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(REFERENCE)
        outputs = validate_observations(cls.record, suite)
        cls.routes = {}
        for case in suite['cases']:
            fixture = case['input']['fixture']
            label = 'offshore' if fixture['initial_foil_placement'] == contract.SITES['offshore'] else 'port'
            points = outputs[case['id']]['checkpoints']
            cls.routes[label] = (fixture, points, points[-1]['state']['pirate_boarded_trace'])

    def test_provenance_and_all_players_at_three_checkpoints(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['map_sha256'],
                         '4c9d59412c457c5e11b1e79ddcd7a1ba4c462a148899098ce67f05ca76da878c')
        for label, (fixture, points, result) in self.routes.items():
            with self.subTest(label=label):
                self.assertEqual(contract.normalize(points, fixture, result['events']), result)
                for point in points:
                    state = point['state']
                    self.assertEqual((len(state['players']), len(state['bases']), len(state['units'])), (7, 8, 9))
                    self.assertEqual(state['naval_designs']['3']['cargo_capacity'], 2)

    def test_frozen_unboarded_prefix_and_distinct_original_outcomes(self):
        old_suite = read_json(contract.prior.CASES)
        old_routes = validate_observations(read_json(UNBOARDED), old_suite)
        for label, (_, points, _) in self.routes.items():
            with self.subTest(label=label):
                old = old_routes[f'pirates-original-transport-{label}']['checkpoints']
                built = deepcopy(points[0])
                built['state'].pop('cargo_sites')
                self.assertEqual(built, old[0])
                past = old[-1]['state']['transport_pair']['actors']
                here = points[-1]['state']['transport_pair']['actors']
                self.assertEqual(past[0]['tile'], [2, 76])
                self.assertEqual(here[1]['tile'], [2, 74] if label == 'offshore' else past[1]['tile'])
                if label == 'offshore':
                    self.assertEqual((past[1]['tile'], here[0]['tile']), ([37, 75], [3, 73]))
                    old_world, boarded_world = old[-1]['state'], points[-1]['state']
                    accounts = []
                    for world in (old_world, boarded_world):
                        capital, = [base for base in world['bases'] if base['native_slot'] == 6]
                        treasury = world['diplomacy']['relationships']['player:7']['energy']
                        accounts.append((capital['project']['id'], capital['resources']['minerals'], treasury))
                    self.assertEqual(accounts, [(450, 5, 14), (448, 2, 13)])

    def test_port_release_preserves_stale_word_and_no_position_write(self):
        _, points, result = self.routes['port']
        events = result['events']
        self.assertEqual(len(events), 13)
        self.assertIsNone(result['carried'])
        self.assertEqual(result['scout_link_write_indices'], [])
        self.assertEqual((events[6]['actors'][0]['order'], events[7]['actors'][0]['order']), (1, 0))
        self.assertEqual(events[7]['slot'], 8)
        self.assertEqual(result['release'], {'entry': 6, 'return': 7, 'tile': [2, 76], 'link_word': 8})
        self.assertEqual(points[-1]['state']['transport_pair']['actors'][0]['order_words'], [8, 71])

    def test_offshore_scout_travels_aboard_then_releases_before_own_action(self):
        _, points, result = self.routes['offshore']
        events = result['events']
        self.assertEqual(len(events), 35)
        self.assertEqual(result['carried'], {'entry': 6, 'return': 25, 'from': [1, 75], 'to': [2, 74], 'link_word': 8})
        self.assertEqual(result['release'], {'entry': 26, 'return': 27, 'tile': [2, 74], 'link_word': 8})
        self.assertEqual(result['scout_arrival'], {'entry': 28, 'return': 31, 'tile': [3, 73]})
        self.assertEqual([(events[i]['active_vehicle'], events[i]['actors'][0]['order_words'][0])
                          for i in result['scout_link_write_indices']], [(8, -1), (8, 8), (7, 2), (7, 2)])
        world = points[-1]['state']
        water, land = (world['cargo_sites'][name] for name in ('release-water', 'scout-land'))
        self.assertEqual((water[3] >> 5, water[4], water[9] & 3), (2, 50, 2))
        self.assertEqual((land[3] >> 5, land[4], land[9] & 3), (3, 66, 2))

    def test_all_route_viewports_are_measured_and_share_camera(self):
        for label, (_, points, _) in self.routes.items():
            with self.subTest(label=label):
                for point in points:
                    state = point['state']
                    view = state['presentation']
                    self.assertEqual((view['native']['camera'][:3], view['native']['battle_rectangles']), ([0, 13, 53], {}))
                    self.assertEqual(view['paint']['elements']['turn-complete']['bounds'], [839, 579, 957, 589])
                    self.assertEqual(view['paint']['elements']['gaia-city']['bounds'], [488, 324, 569, 335])

    def test_rejects_wrong_cargo_order_or_wrong_next_branch(self):
        fixture, points, result = self.routes['offshore']
        changed = deepcopy(points)
        changed[1]['state']['transport_pair']['actors'][0]['order_words'][0] = 6
        with self.assertRaisesRegex(ProtocolError, 'unrelated actor, order or terrain'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(result['events'])
        changed[27]['actors'][0]['order'] = 1
        with self.assertRaisesRegex(ProtocolError, 'release ordering or position'):
            contract.normalize(points, fixture, changed)

    def test_rejects_invented_landing_or_missing_faction(self):
        fixture, points, result = self.routes['offshore']
        changed = deepcopy(points)
        changed[-1]['state']['cargo_sites']['scout-land'][9] &= ~2
        with self.assertRaisesRegex(ProtocolError, 'sea-to-land occupancy'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(points)
        changed[-1]['state']['players'].pop()
        with self.assertRaisesRegex(ProtocolError, 'seven-faction world'):
            contract.normalize(changed, fixture, result['events'])


if __name__ == '__main__':
    unittest.main()
