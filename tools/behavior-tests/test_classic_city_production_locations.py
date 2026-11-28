from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicCityProductionLocationsTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-city-production-locations.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-city-production-locations.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {point['action']['id']: point['locations'] for point in self.output['trace']}

    def test_original_classic_repeat_and_independent_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_city_production_locations.v1')
        case, = self.suite['cases']
        self.assertEqual([point['action'] for point in self.output['trace']], case['input']['actions'])
        old, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(old['id'], case['input']['landing_prefix'])
        self.assertEqual(self.output['prefix'], old['output'])
        for point in self.trace.values():
            self.assertEqual(point['space'], 'viewport-pixels-top-left')
            self.assertEqual(point['size'], case['input']['viewport'])

    def test_first_visit_tour_and_all_steady_city_controls(self):
        tour = self.trace['city-tour']
        self.assertEqual(tour['view'], 'city-tour')
        self.assertEqual(tour['title']['label'], "GAIA'S LANDING")
        self.assertEqual({name: button['label'] for name, button in tour['guide']['buttons'].items()},
                         {'tour': 'TOUR', 'tour-close': 'CLOSE'})
        self.assertIn('connector_bounds', tour['guide'])
        opened = self.trace['city-open']
        self.assertEqual(opened['view'], 'city')
        self.assertEqual(opened['selected_tab'], 'resource-tab')
        self.assertEqual(len(opened['controls']), 17)
        self.assertEqual(len(opened['queue_rows']), 8)
        self.assertEqual(opened['project']['label'], 'FORMERS')
        self.assertEqual(opened['panes']['city-title-frame'], tour['panes']['city-title-frame'])

    def test_all_production_cards_and_five_painted_options(self):
        opened = self.trace['production-open']
        focused = self.trace['production-focus-energy']
        options = ['SCOUT PATROL', 'COLONY POD', 'FORMERS', 'STOCKPILE ENERGY', 'THE WEATHER PARADIGM']
        for state, index in ((opened, 2), (focused, 3)):
            self.assertEqual(state['view'], 'production-picker')
            self.assertEqual(state['selected_index'], index)
            self.assertEqual([row['index'] for row in state['cards']], list(range(20)))
            self.assertEqual([row['option']['label'] for row in state['cards'] if row['option']], options)
            self.assertEqual([row['index'] for row in state['cards'] if row['focus_outline']], [index])
            self.assertEqual(set(state['buttons']), {'help', 'workshop', 'ok', 'cancel'})
            for row in (item for item in state['cards'] if item['option']):
                self.assertEqual(len(row['option']['detail_bounds']), 2)
                for label in ('icon_bounds', 'label_bounds'):
                    bounds = row['option'][label]
                    self.assertTrue(row['bounds'][0] <= bounds[0] < bounds[2] <= row['bounds'][2])
                    self.assertTrue(row['bounds'][1] <= bounds[1] < bounds[3] <= row['bounds'][3])

    def test_cancel_preserves_formers_and_city_close_restores_map_hud(self):
        self.assertEqual(self.trace['production-cancel'], self.trace['city-open'])
        closed = self.trace['city-close']
        self.assertEqual(closed['view'], 'map')
        earlier_hud = self.output['prefix']['trace'][-1]['locations']
        self.assertEqual({key: value for key, value in closed.items() if key != 'view'}, earlier_hud)


if __name__ == '__main__':
    unittest.main()
