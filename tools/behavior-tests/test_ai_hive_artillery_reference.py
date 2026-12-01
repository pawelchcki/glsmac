"""Asset-free checks for the two original Hive artillery target placements."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_artillery_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-artillery.json'


class OriginalHiveArtilleryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        cls.record = read_json(REFERENCE)
        outputs = validate_observations(cls.record, suite)
        cls.routes = {}
        for case in suite['cases']:
            fixture = case['input']['fixture']
            label, = [label for label, target in contract.TARGETS.items() if fixture['sites']['scout'] == target]
            points = outputs[case['id']]['checkpoints']
            cls.routes[label] = (fixture, points, points[-1]['state']['artillery_route'])

    def test_repeat_provenance_and_all_seven_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['hive_source_sha256'],
                         '9280b3c3bb1d4e84ee3420bea7933fbb096db324ce7a53c95b254c47fa0fc2d0')
        self.assertEqual(self.record['reference']['alpha_source_sha256'],
                         '6bec845dff7e8b2708eeba59bb4768ffde83c69b06f49962147b29630d7235d9')
        for route, (fixture, points, result) in self.routes.items():
            with self.subTest(route=route):
                self.assertEqual(contract.normalize(points, fixture, result['events']), result)
                for point in points:
                    state = point['state']
                    self.assertEqual({p['id'] for p in state['players']}, contract.ROSTER)
                    self.assertEqual(set(state['diplomacy']['relationships']), contract.ROSTER)
                    self.assertEqual((len(state['units']), len(state['bases']), state['terrain']['tile_count']),
                                     (8, 7, 1600))

    def test_pair_varies_only_the_target_tile(self):
        far, adjacent = (deepcopy(self.routes[label][0]) for label in ('far', 'adjacent'))
        self.assertEqual((far['sites'].pop('scout'), adjacent['sites'].pop('scout')), ([3, 3], [2, 6]))
        self.assertEqual(far, adjacent)
        held, ready, final = [point['state'] for point in self.routes['far'][1]]
        self.assertEqual([state['units'][0]['visibility_mask'] for state in (held, ready)], [0, 4])
        self.assertEqual([state['design'] for state in (held, ready, final)], [contract.DESIGN] * 3)
        self.assertEqual([ready['terrain']['sites'][label][6] & 4 for label in ('artillery', 'scout')], [4, 4])

    def test_far_battle_returns_and_vehicle_returns_stay_distinct(self):
        _, points, result = self.routes['far']
        actions = result['actions']
        self.assertEqual(len(result['events']), 33)
        self.assertEqual([row['battle_event_index'] for row in actions], [2, 6, 12, 16, 20, 24])
        self.assertEqual([(row['option'], row['battle_result'], row['action_result']) for row in actions],
                         [(1, 0, 1)] * 6)
        gun = points[-1]['state']['units'][2]
        self.assertEqual((gun['x'], gun['y'], gun['movement_spent_thirds'], gun['order_code']), (1, 5, 0, 24))

    def test_adjacent_evaluation_then_capital_return(self):
        _, points, result = self.routes['adjacent']
        self.assertEqual(len(result['events']), 10)
        self.assertEqual(result['actions'],
                         [{'action_result': 0, 'battle_event_index': 2, 'option': 0, 'target_tile': [2, 6]}])
        gun = points[-1]['state']['units'][2]
        self.assertEqual((gun['x'], gun['y'], gun['movement_spent_thirds'], gun['order_code']), (1, 3, 3, 0))

    def test_both_routes_preserve_scout_health_and_measure_map(self):
        for route, (_, points, result) in self.routes.items():
            with self.subTest(route=route):
                self.assertEqual(result['target_damage_write_count'], 0)
                self.assertEqual((result['target_damage_before'], result['target_damage_after']), (0, 0))
                for phase, point in enumerate(points):
                    world = point['state']
                    native = world['presentation']['native']
                    elements = world['presentation']['paint']['elements']
                    self.assertEqual((native['camera'][:3], native['battle_rectangles']), ([0, 19, 67], {}))
                    self.assertEqual(elements['gaia-city']['bounds'], [488, 331, 569, 342])
                    self.assertEqual(elements['turn-complete']['bounds'], [839, 579, 957, 589])
                    self.assertEqual(elements['mission-year']['label'], f'MISSION YEAR {2102 if phase == 2 else 2101}')

    def test_rejects_changed_fight_owner_return_or_damage(self):
        fixture, points, result = self.routes['far']
        for selector, message in (('owner', 'actor, target or native battle option'),
                                  ('return', 'battle return changed'),
                                  ('damage', 'event order, damage writes')):
            with self.subTest(selector=selector):
                events = deepcopy(result['events'])
                if selector == 'owner':
                    events[2]['attacker']['owner'] = 1
                elif selector == 'return':
                    events[3]['result'] = 1
                else:
                    events.insert(3, dict(events[3], kind='target-damage-write'))
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(points, fixture, events)

    def test_rejects_unrelated_terrain_change_or_observed_damage(self):
        fixture, points, result = self.routes['adjacent']
        changed = deepcopy(points)
        changed[1]['state']['terrain']['outside_sites_sha256'] = '0' * 64
        with self.assertRaisesRegex(ProtocolError, 'unrelated terrain or visibility'):
            contract.normalize(changed, fixture, result['events'])
        changed = deepcopy(points)
        changed[-1]['state']['units'][0]['damage'] = 1
        with self.assertRaisesRegex(ProtocolError, 'unit damage or positions'):
            contract.normalize(changed, fixture, result['events'])


if __name__ == '__main__':
    unittest.main()
