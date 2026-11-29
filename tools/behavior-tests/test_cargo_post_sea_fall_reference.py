from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, cargo_post_sea_fall_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-cargo-post-sea-fall.json'


class CargoPostSeaFallReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.points, self.fixtures = [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            self.points.append(output['checkpoints'])
            self.fixtures.append(case['input']['fixture'])

    def test_repeat_two_replays_the_frozen_original_prefix_and_all_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(metadata['prefix_record_sha256'], hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        previous = validate_observations(read_json(contract.PREFIX_RECORD), read_json(contract.prior.CASES))
        expected_fixture = dict(self.fixtures[0], initial_progress=19, prefix_case=self.fixtures[1]['prefix_case'])
        self.assertEqual(expected_fixture, self.fixtures[1])
        for points, fixture in zip(self.points, self.fixtures, strict=True):
            before, after = [point['state'] for point in points]
            self.assertEqual(before, previous[fixture['prefix_case']]['checkpoints'][-1]['state'])
            self.assertEqual(contract.normalize(points, fixture), after['cargo_post_sea_fall_trace'])
            self.assertEqual({player['id'] for player in after['players']}, contract.prior.bloom.ROSTER)
            self.assertEqual((len(after['bases']), after['terrain']['tile_count']), (7, 1600))

    def test_only_the_released_scout_moves_and_its_raw_link_is_retained(self):
        left, right = self.points
        for moved, points in ((False, left), (True, right)):
            before, after = [point['state'] for point in points]
            trace = after['cargo_post_sea_fall_trace']
            self.assertEqual(trace, {'command': 'KP_Left', 'moved': moved, 'scout_start': [21, 67],
                                      'scout_end': [19 if moved else 21, 67], 'movement_spent_thirds': 3 if moved else 0,
                                      'transport_link_before': 7, 'transport_link_after': 7})
            self.assertEqual(contract.prior.rising.differences(before, after), {(19, 67), (21, 67)} if moved else set())
            self.assertEqual(after['cargo_native']['selection'], [0, -1])
            self.assertEqual(before['cargo_native']['camera'], after['cargo_native']['camera'])
            source, destination = [after['lowland_tiles']['records'][i][9] & contract.UNIT_PRESENT for i in (1, 3)]
            self.assertEqual((source, destination), (0, 2) if moved else (2, 0))
        self.assertEqual([row['slot'] for row in left[-1]['state']['cargo_native']['actors']], [0, 7])
        self.assertEqual([row['slot'] for row in right[-1]['state']['cargo_native']['actors']], [0])

    def test_original_empty_shore_clears_unit_glyphs_and_retains_the_terrain_hud(self):
        left, right = [[point['state']['sea_level_presentation'] for point in points] for points in self.points]
        self.assertEqual(left[0], left[1])
        self.assertEqual(left[1]['elements']['scout-order'], {'label': 'SENTRY/BOARD', 'bounds': [15, 712, 83, 723],
                                                             'measurement': 'glyph-pixels'})
        self.assertEqual(set(right[0]['elements']) - set(right[1]['elements']), {'unit-name', 'scout-order'})
        self.assertEqual(right[1]['empty_unit_glyph_regions'], {
            'unit-name': [12, 637, 136, 656], 'moves': [12, 696, 100, 710], 'scout-order': [10, 707, 134, 725],
        })
        self.assertEqual(right[1]['elements']['coordinates']['bounds'], [189, 681, 232, 692])
        self.assertEqual(right[1]['elements']['elevation']['bounds'], [147, 625, 199, 634])

    def test_guard_rejects_link_change_occupancy_change_and_hidden_unit_restoration(self):
        fixture = self.fixtures[1]
        for key, message in (('link', 'guarded link'), ('terrain', 'terrain beyond'),
                             ('paint', 'empty shore')):
            with self.subTest(key=key):
                points = deepcopy(self.points[1])
                before, after = [point['state'] for point in points]
                if key == 'link':
                    after['cargo_native']['actors'][0]['transport_link'] = -1
                elif key == 'terrain':
                    after['lowland_tiles']['records'][1][9] |= contract.UNIT_PRESENT
                else:
                    glyphs = after['sea_level_presentation']['elements']
                    glyphs['unit-name'] = before['sea_level_presentation']['elements']['unit-name']
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(points, fixture)
