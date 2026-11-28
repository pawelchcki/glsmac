from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
DETAIL = 'DETAILED RIGHT-CLICK MENUS.'


class ClassicContextMenuLocationsTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-context-menu-locations.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-context-menu-locations.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {step['action']['id']: step['locations'] for step in self.output['trace']}

    def test_repeat_fingerprint_and_independent_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_context_menu_locations.v1')
        prior, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        case, = self.suite['cases']
        self.assertEqual(self.output['prefix'], prior['output'])
        self.assertEqual(case['input']['landing_prefix'], prior['id'])
        self.assertEqual([step['action'] for step in self.output['trace']], case['input']['actions'])
        self.assertTrue(all(point['size'] == [1024, 768] and point['space'] == 'viewport-pixels-top-left'
                            for point in self.trace.values()))

    def test_both_measured_preferences_and_the_original_context_row_sets(self):
        for identity, enabled in (('advanced-open', False), ('detailed-on', True), ('advanced-reopen', True),
                                  ('advanced-restore', True), ('detailed-off', False)):
            row, = [row for row in self.trace[identity]['rows'] if row['label'] == DETAIL]
            self.assertEqual(row['checked'], enabled)
        simple = self.trace['simple-context']
        detailed = self.trace['detailed-context']
        self.assertEqual(self.trace['restored-context'], simple)
        self.assertEqual(simple['anchor'], 'pointer-plus-two')
        self.assertEqual(detailed['anchor'], 'viewport-top')
        for point, count in ((simple, 21), (detailed, 24)):
            self.assertEqual(point['coordinate_space'], 'context-menu-origin-top-left')
            self.assertEqual(point['bounds'], [0, 0, 253, count * 20])
            self.assertEqual(len(point['rows']), count)
            for index, row in enumerate(point['rows']):
                self.assertEqual(row['bounds'], [0, index * 20, 253, (index + 1) * 20])
        first_labels = {entry['label'] for entry in simple['rows'] if 'label' in entry}
        extra_labels = {entry['label'] for entry in detailed['rows'] if 'label' in entry} - first_labels
        self.assertEqual(extra_labels, {'SET DELIVERY ROUTE', 'NAME LANDMARK'})

    def test_real_zoom_uses_measured_row_and_restores_original_city_and_hud(self):
        row, = [item for item in self.trace['detailed-context']['rows'] if item.get('label') == 'ZOOM TO BASE']
        self.assertEqual(row['bounds'], [0, 60, 253, 80])
        entered = self.trace['zoom-to-base']
        self.assertEqual(entered['view'], 'city-tour')
        self.assertEqual(entered['title']['label'], "GAIA'S LANDING")
        self.assertEqual(self.trace['city-ready']['project']['label'], 'FORMERS')
        for step in ('close-simple', 'commit-detailed', 'advanced-close', 'city-close', 'commit-simple', 'close-context'):
            state = self.trace[step]
            self.assertEqual(state['view'], 'map')
            self.assertEqual({key: value for key, value in state.items() if key != 'view'},
                             self.output['prefix']['trace'][-1]['locations'])


if __name__ == '__main__':
    unittest.main()
