from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import MAP_TILE, walk_geometry
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicHotseatDogpileWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile-world.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile-world.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.states = {point['id']: point['state'] for point in cls.output['checkpoints']}

    def test_fresh_original_actor_probe_reproduces_the_frozen_round(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['prefix_checkpoints'], 14)
        self.assertEqual(list(self.states), ['hive-map-ready', 'spartan-objectives-closed'])
        self.assertEqual(self.output['next_hive_comparison'], {
            'id': 'second-hive-incoming-call', 'bases_unchanged': True,
            'unit_positions_unchanged': {'2': True, '5': True, '6': False},
        })

    def test_every_player_keeps_their_native_actor_roster(self):
        for stage, state in self.states.items():
            with self.subTest(stage=stage):
                self.assertEqual([player['id'] for player in state['players']], list(range(1, 8)))
                self.assertEqual(Counter(actor['owner'] for actor in state['bases']), {2: 11, 5: 5, 6: 5})
                self.assertEqual(Counter(actor['owner'] for actor in state['units']), {2: 24, 5: 20, 6: 20})
                for player in state['players']:
                    for kind, ids in (('bases', 'base_ids'), ('units', 'unit_ids')):
                        self.assertEqual(player[ids], [row['id'] for row in state[kind] if row['owner'] == player['id']])
                self.assertEqual(state['neutral_unit_ids'], [])

    def test_tile_positions_and_independent_native_occupancy_checks(self):
        for stage, state in self.states.items():
            with self.subTest(stage=stage):
                native_map = state['map']
                self.assertEqual([native_map['width'], native_map['height'], native_map['tile_record_bytes']], [64, 64, 44])
                tiles = native_map['tiles']
                self.assertEqual({tuple(row[:2]) for row in tiles},
                                 {(x, y) for y in range(64) for x in range(y % 2, 64, 2)})
                for kind, flag in (('bases', 1), ('units', 2)):
                    for actor in state[kind]:
                        x, y = actor['x'], actor['y']
                        offset = 44 * (32 * y + x // 2)
                        self.assertEqual(actor['tile_offset_bytes'], offset)
                        self.assertEqual(tiles[offset // 44][:2], [x, y])
                        self.assertTrue(tiles[offset // 44][2] & flag)
                    self.assertEqual(state['checks'][kind]['actor_tiles_without_flag'], [])
                    self.assertEqual(state['checks'][kind]['flagged_tiles_without_actor'], [])

    def test_native_actor_points_match_original_viewport_selections(self):
        for stage, name, xy, owner in (
            ('hive-map-ready', 'Probe Team', (20, 42), 2),
            ('spartan-objectives-closed', 'Trained Chaos Speeder', (8, 48), 5),
        ):
            self.assertIn((name, xy, owner),
                          {(actor['name'], (actor['x'], actor['y']), actor['owner'])
                           for actor in self.states[stage]['units']})
        points = list(walk_geometry(self.output, ('point',)))
        self.assertEqual(len(points), 2 * (85 + 2048))
        self.assertTrue(all(kind == 'point' and space == MAP_TILE for kind, _, _, _, space, _ in points))


if __name__ == '__main__':
    unittest.main()
