from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_pirate_sea_founding_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-pirate-sea-founding.json'
NAVAL = DIRECTORY / 'observations/smacx-gog-2.0-ai-pirate-naval.json'


class AIPirateSeaFoundingReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        points = validate_reference_output(output, case['input'])
        self.before, self.after = (point['state'] for point in points)
        self.trace = self.after['pirate_sea_founding']
        self.events = self.trace['events']
        self.after_tiles = {tuple(tile['xy']): tile for tile in self.trace['shelf_route']}
        self.before_tiles = {**self.after_tiles, (37, 75): self.trace['site_before']}

    def test_repeat_two_matches_the_independent_all_player_endpoints(self):
        earlier = read_json(NAVAL)
        prior = earlier['reference']
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-pirate-sea-founding-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        for key in ('map_sha256', 'roster_input_sha256'):
            self.assertEqual(metadata[key], prior[key])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['roster_substitution'], {'slot': 7, 'before': 'PEACE', 'after': 'PIRATES'})
        before, after = [point['state'] for point in earlier['observations'][0]['output']['checkpoints'][:2]]
        self.assertEqual(self.before, before)
        self.assertEqual({k: value for k, value in self.after.items() if k != 'pirate_sea_founding'}, after)
        for world in (self.before, self.after):
            players = {p['id'] for p in world['players']}
            self.assertEqual(len(players), 7)
            for domain in ('units', 'bases'):
                self.assertEqual({entity['owner'] for entity in world[domain]}, players)

    def test_pod_route_crosses_the_map_seam_in_three_completed_water_actions(self):
        self.assertEqual(len(self.events), 38)
        placements = [row for row in self.events[:30] if row['kind'] == 'unit-action-return']
        self.assertEqual([(p['x'], p['y'], p['spent']) for p in placements], [(1, 75, 3), (39, 75, 6), (37, 75, 9)])
        self.assertEqual([tile['xy'] for tile in self.trace['shelf_route']], [[2, 76], [1, 75], [39, 75], [37, 75]])
        self.assertEqual({(tile['altitude'], tile['contour'], tile['region']) for tile in self.trace['shelf_route']}, {(2, 50, 65)})
        writes = [row for row in self.events if row['kind'] == 'position-write']
        self.assertEqual(len(writes), 24)
        self.assertEqual([row['write'] for row in writes], ['lift-x', 'lift-y', 'drop-x', 'drop-y'] * 6)

    def test_original_creates_named_base_before_consuming_and_compacting_the_pod(self):
        final = self.events[30:]
        self.assertEqual(tuple(row['kind'] for row in final), contract.FINAL_ORDER)
        self.assertEqual([(row['base_count'], row['unit_count']) for row in final], [(7, 8)] * 3 + [(8, 8)] * 2 + [(8, 7)] * 3)
        self.assertEqual((final[3]['base_slot'], final[3]['owner'], final[3]['x'], final[3]['y']), (7, 7, 37, 75))
        new = next(base for base in self.after['bases'] if base['id'] == self.trace['base'])
        self.assertEqual((new['name'], new['population']), ('Port Svensgaard', 1))
        self.assertEqual((self.trace['consumed_design'], self.trace['consumed_native_slot']), (21, 6))
        self.assertEqual(self.trace['compacted_unit'], {'prototype_id': 22, 'previous_slot': 7, 'new_slot': 6})
        self.assertEqual((final[4]['prototype_id'], final[5]['prototype_id']), (21, 22))
        self.assertFalse(self.trace['site_before']['base_present'])
        self.assertTrue(self.trace['site_after']['base_present'])
        self.assertFalse(self.trace['site_after']['unit_present'])

    def test_rejects_the_wrong_founding_order_slot_compacted_unit_or_water_terrain(self):
        self.assertEqual(contract.normalize(self.events, self.before, self.after, self.before_tiles, self.after_tiles), self.trace)
        for index, key, value, message in ((33, 'base_slot', 6, 'appended result'),
                                          (34, 'unit_count', 9, 'create the base'),
                                          (35, 'prototype_id', 21, 'confused the removed Pod'),
                                          (0, 'owner', 2, 'owned native turn')):
            with self.subTest(key=key):
                rows = deepcopy(self.events)
                rows[index][key] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(rows, self.before, self.after, self.before_tiles, self.after_tiles)
        land = deepcopy(self.after_tiles)
        land[1, 75]['altitude'] = 3
        with self.assertRaisesRegex(ProtocolError, 'ocean shelf region'):
            contract.normalize(self.events, self.before, self.after, self.before_tiles, land)


if __name__ == '__main__':
    unittest.main()
