from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicDogpileIntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile-intelligence.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile-intelligence.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {entry['id']: entry['locations'] for entry in cls.output['trace']}

    def test_exact_original_profile_and_keyboard_focus(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.output['verified_profile_prefix'], 3)
        self.assertEqual(len(self.points), 19)
        self.assertTrue(self.output['native_map_and_actors_unchanged'])
        for identity, label in (('the-hand-of-god-selected', 'THE HAND OF GOD'),
                                ('righteous-sentence-selected', 'RIGHTEOUS SENTENCE'),
                                ('base-arrow-down', 'RIGHTEOUS SENTENCE')):
            selected, = [row for row in self.points[identity]['bases'] if row['selected']]
            self.assertEqual(selected['label'], label)
        self.assertIsNone(self.points['base-arrow-down']['changed_bounds'])
        for key in ('arrowdown', 'end', 'home'):
            observation = self.points['tech-' + key]
            selected, = [row for row in observation['technologies'] if row['selected']]
            self.assertEqual(selected['label'], 'NONLINEAR MATHEMATICS')
            self.assertIsNone(observation['changed_bounds'])

    def test_original_wheel_exposes_all_35_rows_and_clamps_to_the_last_item(self):
        pages = [self.points[f'wheel-down-{index:02}']['technologies'] for index in range(1, 11)]
        self.assertEqual([len(page) for page in pages], [9, 9, 9, 9, 9, 9, 7, 3, 1, 1])
        top = self.points['nonlinear-mathematics-selected']['technologies']
        ordered = list(dict.fromkeys(row['label'] for page in [top, *pages] for row in page))
        self.assertEqual(len(ordered), 35)
        self.assertEqual(ordered[0], 'BIOGENETICS')
        self.assertEqual(ordered[-1], 'OPTICAL COMPUTERS')
        self.assertEqual(pages[-1], pages[-2])
        self.assertIsNone(self.points['wheel-down-10']['changed_bounds'])
        self.assertEqual([index for index, row in enumerate(pages[0]) if row['selected']], [4])
        self.assertEqual([index for index, row in enumerate(pages[1]) if row['selected']], [0])
        self.assertTrue(all(not row['selected'] for page in pages[2:] for row in page))
        self.assertEqual(self.points['wheel-restored-top']['technologies'], top)

    def test_original_list_changes_have_viewport_bounds_and_escape_restores_call(self):
        for group, region in (('the-hand-of-god-selected', (781, 597, 1016, 687)),
                              ('wheel-down-03', (9, 597, 249, 750))):
            left, top, right, bottom = self.points[group]['changed_bounds']
            self.assertTrue(region[0] <= left < right <= region[2] and region[1] <= top < bottom <= region[3])
        for _, _, _, space, (left, top, right, bottom) in walk_rectangles(self.output):
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
        choices = self.points['profile-closed']['choices']
        self.assertEqual([row['selected'] for row in choices], [True, False, False])


if __name__ == '__main__':
    unittest.main()
