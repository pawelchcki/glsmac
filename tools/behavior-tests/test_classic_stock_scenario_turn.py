from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicStockScenarioTurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-stock-scenario-turn.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-stock-scenario-turn.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_independently_recorded_exact_launch_and_geometry(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['prefix'], 'classic-stock-explore-and-expand-objectives')
        self.assertEqual(self.output['prefix_checkpoints'], 17)
        self.assertEqual(len(self.points), 15)
        for _, _, _, space, (left, top, right, bottom) in walk_rectangles(self.output):
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_default_cancel_and_two_confirmed_turns(self):
        opening = self.points['opening-map']
        self.assertEqual(self.points['cancel-preserves-opening'], opening)
        initial = self.points['decline-warning']
        self.assertEqual(initial, self.points['first-turn-warning'])
        self.assertEqual(initial, self.points['second-turn-warning'])
        self.assertEqual([row['label'] for row in initial['choices'] if row['selected']], ['CANCEL.'])
        self.assertEqual(initial['title_frame'], [266, 259, 757, 283])
        self.assertEqual(initial['content_frame'], [266, 287, 757, 386])
        self.assertEqual(initial['ok']['bounds'], [272, 392, 749, 412])
        for identity in ('first-turn-yes', 'second-turn-yes'):
            self.assertEqual([row['label'] for row in self.points[identity]['choices'] if row['selected']],
                             ['YES, END THE TURN.'])
        for year, energy, view in ((2112, 120, 'opening-map'), (2113, 121, 'first-turn-advanced'),
                                   (2114, 122, 'actual-colony-pod-built')):
            row = self.points[view]
            self.assertEqual(row['campaign']['year']['label'], f'MISSION YEAR {year}')
            self.assertEqual(row['campaign']['energy']['label'], f'ENERGY: {energy}')
            self.assertEqual(row['unit'], opening['unit'])
            self.assertEqual(row['tile'], opening['tile'])
        closed = self.points['city-closed-before-first-turn']['base']['title']['bounds']
        self.assertEqual([value - start for value, start in zip(closed, opening['base']['title']['bounds'])],
                         [96, -48, 96, -48])

    def test_actual_colony_pod_completion_changes_resource_and_station_rosters(self):
        first, next_year, complete = map(self.points.__getitem__, (
            'city-two-turns', 'city-one-turn', 'new-colony-pod-stationed'))
        self.assertEqual([city['estimate']['label'] for city in (first, next_year, complete)],
                         ['TURNS: 2', 'TURNS: 1', 'TURNS: 26'])
        self.assertEqual([sum(row['filled'] for row in city['mineral_cells']) for city in (first, next_year, complete)],
                         [22, 25, 1])
        self.assertEqual([len(city['mineral_cells']) for city in (first, next_year, complete)], [27, 27, 27])
        self.assertEqual([len(city['citizen_portraits']) for city in (first, next_year, complete)], [2, 2, 1])
        self.assertEqual([len(city['stationed_units']) for city in (first, next_year, complete)], [1, 1, 2])
        self.assertEqual(self.points['actual-colony-pod-built']['notice']['label'],
                         'GOVERNOR OF SPARTA COMMAND BUILDS COLONY POD.')
        self.assertEqual(first['queue_rows'], complete['queue_rows'])
        support = self.points['new-colony-pod-support']
        self.assertEqual([tab['label'] for tab in support['resource_tabs'] if tab['selected']], ['SUPPORT'])
        self.assertEqual([tab['label'] for tab in complete['resource_tabs'] if tab['selected']], ['RESOURCE'])
        self.assertEqual(support['stationed_units'], complete['stationed_units'])
