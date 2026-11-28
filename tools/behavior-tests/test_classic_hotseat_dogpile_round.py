from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicHotseatDogpileRoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile-round.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile-round.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {entry['id']: entry['locations'] for entry in cls.output['trace']}

    def test_fresh_original_round_preserves_full_verified_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['prefix_checkpoints'], 21)
        self.assertEqual(len(self.points), 14)

    def test_original_objectives_count_uses_each_seat_perspective(self):
        hive = self.points['hive-objectives']
        spartan = self.points['spartan-objectives']
        self.assertEqual([seat['controlled_bases'] for seat in (hive, spartan)], [11, 0])
        self.assertEqual([seat['deadline'] for seat in (hive, spartan)], [2300, 2300])
        self.assertEqual(hive['objective'], spartan['objective'])
        self.assertEqual([seat['campaign']['energy']['label'] for seat in (hive, spartan)],
                         ['ENERGY: 449', 'ENERGY: 486'])
        self.assertEqual(self.points['hive-objectives-closed'], self.points['hive-turn-canceled'])
        self.assertEqual(spartan['unit'], self.points['spartan-objectives-closed']['unit'])

    def test_cancel_and_confirm_focus_and_covered_round_order(self):
        first = self.points['hive-warning-default']
        self.assertEqual(first, self.points['hive-warning-reopened'])
        for seat in ('hive', 'spartan'):
            with self.subTest(seat=seat):
                default = self.points[f'{seat}-warning-default']['choices']
                confirmed = self.points[f'{seat}-warning-yes']['choices']
                self.assertEqual([choice['selected'] for choice in default], [True, False])
                self.assertEqual([choice['selected'] for choice in confirmed], [False, True])
                self.assertEqual([choice['bounds'] for choice in default], [choice['bounds'] for choice in confirmed])
        for checkpoint, year, leader in (
            ('spartan-covered', 'MISSION YEAR 0', 'COLONEL SANTIAGO OF THE SPARTANS'),
            ('second-hive-covered', 'MISSION YEAR 2252', 'CHAIRMAN YANG OF THE HIVE'),
        ):
            covered = self.points[checkpoint]
            self.assertEqual(covered['year']['label'], year)
            self.assertEqual(covered['leader']['label'], leader)
            self.assertTrue(covered['campaign_values_hidden'])
            self.assertFalse(covered['password']['entered'])

    def test_measured_guidance_incoming_controls_and_map_coordinates(self):
        guide = self.points['spartan-speeder-guide']
        self.assertEqual(len(guide['text_bounds']), 4)
        self.assertEqual(guide['close']['glyph']['label'], 'CLOSE')
        invitation = self.points['second-hive-incoming-call']
        self.assertTrue(invitation['channel_displayed'])
        self.assertEqual(invitation['message_prefix_bounds'], [321, 250, 653, 262])
        self.assertEqual(invitation['speaker'], 'Sister Miriam of the Believers')
        self.assertEqual([row['selected'] for row in invitation['choices']], [True, False, False])
        self.assertEqual(invitation['campaign']['year']['label'], 'MISSION YEAR 2252')
        self.assertEqual(invitation['unit']['orders']['label'], 'HOLD')
        rows = list(walk_geometry(self.output, ('point', 'rectangle')))
        points = {(checkpoint, space, tuple(value)) for kind, _, _, checkpoint, space, value in rows if kind == 'point'}
        self.assertEqual(points, {
            ('spartan-objectives', MAP_TILE, (8, 48)),
            ('spartan-objectives-closed', MAP_TILE, (8, 48)),
            ('second-hive-incoming-call', MAP_TILE, (3, 39)),
        })
        for kind, _, _, _, space, value in rows:
            if kind == 'rectangle':
                left, top, right, bottom = value
                self.assertEqual(space, VIEWPORT_SPACE)
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)


if __name__ == '__main__':
    unittest.main()
