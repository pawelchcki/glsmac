from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicStockScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-stock-scenario.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-stock-scenario.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_independent_original_repeats_and_pinned_source(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['kind'], 'original-executable')
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['scenario_sha256'], self.case['input']['asset_sha256'])
        self.assertEqual(list(self.points), [
            'title', 'scenario', 'load', 'load-canceled', 'scenario-reopened', 'load-reopened',
            'stock-scenarios', 'explore-directory', 'briefing', 'playable', 'objectives-key',
            'objective-dismissed', 'map-menu', 'headquarters-menu', 'objectives-menu',
            'objective-returned-to-menu', 'returned-to-map',
        ])
        rectangles = list(walk_rectangles(self.output))
        self.assertGreater(len(rectangles), 200)
        for _, _, _, space, (left, top, right, bottom) in rectangles:
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_cancel_return_and_filename_focus_geometry(self):
        self.assertEqual(self.points['scenario'], self.points['scenario-reopened'])
        self.assertEqual(self.points['load'], self.points['load-reopened'])
        self.assertEqual([row['label'] for row in self.points['load-canceled']['buttons'] if row['selected']],
                         ['SCENARIO'])
        stock, explore = (self.points[key] for key in ('stock-scenarios', 'explore-directory'))
        self.assertEqual(len(stock['rows']), 11)
        self.assertEqual([row['label'] for row in stock['rows'] if row['selected']], ['1EXPLORE'])
        self.assertEqual([row['label'] for row in explore['rows']], ['..', 'EXPLORE.SC'])
        self.assertTrue(explore['rows'][1]['selected'])
        for panel in (stock, explore):
            field = panel['filename_field']
            self.assertEqual(field['bounds'], [371, 485, 671, 505])
            first, second = field['paint_phases']
            self.assertNotEqual(first['selection'], second['selection'])
            self.assertEqual(first['selection'][:2], second['selection'][:2])

    def test_briefing_and_both_review_routes_with_original_objective_counts(self):
        briefing = self.points['briefing']
        self.assertEqual(briefing['title']['label'], 'EXPLORE & EXPAND')
        self.assertEqual(len(briefing['text_bounds']), 13)
        self.assertEqual(briefing['view'], 'briefing')
        review = self.points['objectives-key']
        self.assertEqual(review, self.points['objectives-menu'])
        self.assertEqual(review['title']['label'], briefing['title']['label'])
        self.assertEqual(len(review['text_bounds']), 5)
        self.assertEqual(review['counts'], {'victory': 4, 'sudden_death_victory': 4, 'achieved': 1})
        command, = [row for row in self.points['headquarters-menu']['child']['rows']
                    if row.get('label') == 'REVIEW SCENARIO OBJECTIVES']
        self.assertEqual(command['bounds'], [140, 740, 423, 760])
        self.assertEqual(command['tone'], 'light')
        self.assertEqual(self.points['objective-returned-to-menu'], self.points['map-menu'])

    def test_opening_tile_city_and_hud_persist_after_each_review(self):
        start = self.points['playable']
        self.assertEqual(start, self.points['objective-dismissed'])
        self.assertEqual(start, self.points['returned-to-map'])
        self.assertEqual(start['campaign']['year']['label'], 'MISSION YEAR 2112')
        self.assertEqual(start['campaign']['energy']['label'], 'ENERGY: 120')
        self.assertEqual(start['city']['name']['label'], 'SPARTA COMMAND')
        self.assertEqual(start['city']['project']['label'], '(GOV: COLONY POD)')
        self.assertEqual(start['unit']['moves']['label'], 'MOVES: 2')
        self.assertEqual(start['unit']['orders']['label'], 'NO ORDERS')
        self.assertEqual(start['tile']['tile_xy'], [24, 24])
