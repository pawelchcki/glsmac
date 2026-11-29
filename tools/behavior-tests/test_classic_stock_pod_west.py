from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicStockPodWestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-stock-pod-west.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-stock-pod-west.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_original_repeats_and_verified_guide_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['prefix'], 'classic-stock-colony-pod-guide-close-and-disable')
        self.assertEqual(self.output['prefix_checkpoints'], 8)
        self.assertEqual(len(self.points), 5)
        for _, _, _, space, (left, top, right, bottom) in walk_rectangles(self.output):
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_original_move_changes_active_selection_and_reveals_the_nutrient_art(self):
        ready = self.points['ready-pod']
        self.assertEqual(ready['tile']['label'], '(22,26)')
        self.assertEqual(ready['moves']['label'], 'MOVES: 1')
        moved = self.points['west-movement-selects-rover']
        self.assertEqual(moved['rover']['unit']['moves']['label'], 'MOVES: 2')
        self.assertEqual(moved['rover']['tile']['label'], '(24,24)')
        resource = self.points['nutrient-resource-guide']
        self.assertEqual(resource['frame'], [124, 648, 690, 717])
        self.assertEqual(resource['connector_bounds'], [353, 359, 529, 628])
        self.assertEqual(resource['illustration']['bounds'], [50, 655, 93, 681])
        self.assertEqual(resource['close']['bounds'], [24, 725, 682, 745])
        shifted = [96, 0, 96, 0]
        for element in ('pod_sprite', 'nutrient_icon'):
            self.assertEqual([actual - before for actual, before in
                              zip(resource['map'][element], moved['map'][element], strict=True)], shifted)

    def test_refusal_keeps_the_same_pod_and_unadvanced_campaign(self):
        spent = self.points['west-pod-already-moved']
        refused = self.points['same-turn-build-refused']
        self.assertEqual(spent, {key: value for key, value in refused.items() if key != 'build-refusal'})
        self.assertEqual(refused['build-refusal'], {
            'label': 'THAT UNIT HAS ALREADY MOVED THIS TURN.', 'bounds': [405, 528, 616, 539],
        })
        self.assertEqual(spent['tile']['label'], '(20,26)')
        self.assertEqual(spent['moves']['label'], 'ALREADY MOVED')
        self.assertEqual(spent['terrain']['label'], 'FLAT & RAINY')
        self.assertEqual(spent['campaign']['year']['label'], 'MISSION YEAR 2114')
