from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicStockPodGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-stock-pod-guide.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-stock-pod-guide.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_exact_original_repeats_and_independent_colony_pod_birth(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['prefix'], 'classic-stock-explore-first-colony-pod-production')
        self.assertEqual(self.output['prefix_checkpoints'], 15)
        self.assertEqual(len(self.points), 8)
        for _, _, _, space, (left, top, right, bottom) in walk_rectangles(self.output):
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_same_original_guide_reappears_after_close(self):
        guide = self.points['first-guide']
        self.assertEqual(guide, self.points['guide-reopened'])
        self.assertEqual(guide['frame'], [18, 650, 632, 719])
        self.assertEqual(guide['highlight']['label'], 'COLONY POD')
        self.assertEqual(len(guide['text_bounds']), 3)
        self.assertEqual(guide['connector'], {
            'bounds': [324, 311, 529, 630], 'painted_pixels': 1044,
            'unit_end_bounds': [527, 311, 529, 312], 'panel_end_bounds': [324, 629, 327, 630],
        })
        self.assertEqual({name: item['bounds'] for name, item in guide['buttons'].items()},
                         {'close': [327, 725, 624, 745], 'disable': [24, 725, 321, 745]})

    def test_dont_show_again_persists_through_reselection_without_state_change(self):
        self.assertEqual(self.points['rover-after-close'], self.points['ready-rover'])
        self.assertEqual(self.points['rover-after-disable'], self.points['ready-rover'])
        selected = self.points['closed-guide']
        self.assertEqual(self.points['disabled-guide'], selected)
        self.assertEqual(self.points['pod-reselected-guide-suppressed'], selected)
        self.assertEqual(selected['name']['label'], 'COLONY POD')
        self.assertLessEqual(selected['name']['bounds'][3], selected['strength']['bounds'][1])
        self.assertEqual(selected['home']['label'], 'SPARTA COMMAND')
        self.assertEqual(selected['tile']['label'], '(22,26)')
        self.assertEqual(selected['moves']['label'], 'MOVES: 1')
        self.assertEqual(selected['campaign']['year']['label'], 'MISSION YEAR 2114')
