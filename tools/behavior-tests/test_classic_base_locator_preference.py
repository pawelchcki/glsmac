from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
RECENTER = "ZOOM-TO-BASE DOESN'T RECENTER MAP."


class ClassicBaseLocatorPreferenceTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-base-locator-preference.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-base-locator-preference.json')
        output, = validate_observations(self.record, self.suite).values()
        self.output = output
        self.trace = {step['action']['id']: step['locations'] for step in output['trace']}

    def setting(self, identity):
        rows = self.trace[identity]['rows']
        result, = [row for row in rows if row['label'].replace('’', "'") == RECENTER]
        return result

    def test_matching_classic_executable_prefix_and_route(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_base_locator_preference.v1')
        prior, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        case, = self.suite['cases']
        self.assertEqual(self.output['prefix'], prior['output'])
        self.assertEqual(case['input']['landing_prefix'], prior['id'])
        self.assertEqual([step['action'] for step in self.output['trace']], case['input']['actions'])
        self.assertEqual(case['input']['minimap_targets'], {'north': [875, 622], 'south': [955, 710]})
        for view in self.trace.values():
            self.assertEqual(view['space'], 'viewport-pixels-top-left')
            self.assertEqual(view['size'], case['input']['viewport'])

    def test_original_preference_changes_and_survives_reopen(self):
        original = self.setting('advanced-open')
        updated = self.setting('preference-enabled')
        self.assertFalse(original['checked'])
        self.assertTrue(updated['checked'])
        self.assertEqual(updated, self.setting('advanced-reopen'))
        self.assertEqual(updated['label_bounds'], [441, 359, 691, 374])
        self.assertEqual(original['checkbox_bounds'], [419, 356, 435, 372])
        self.assertEqual(updated['checkbox_bounds'], [418, 355, 436, 373])

    def test_both_locator_zoom_routes_restore_the_same_visible_position(self):
        self.assertEqual(self.trace['locator-after'], self.trace['locator-before'])
        self.assertEqual(self.trace['zoom-after'], self.trace['zoom-before'])
        locator = self.trace['locator-before']
        self.assertEqual(locator['view'], 'locator')
        self.assertEqual(locator['title']['text'], 'SELECT BASE TO FIND')
        self.assertEqual(len(locator['buttons']), 6)
        self.assertEqual(locator['buttons']['zoom']['bounds'], [514, 324, 629, 344])
        self.assertEqual(self.trace['zoom-before']['title']['label'], "GAIA'S LANDING")
        original = self.trace['tutorial-ok']
        self.assertIsNone(self.trace['pan-before']['base_label'])
        self.assertEqual(self.trace['pan-after'], self.trace['pan-before'])
        for route in ('return-before', 'preference-ok', 'advanced-close', 'return-after'):
            self.assertEqual(self.trace[route], original)
        self.assertEqual(original['base_label'], {'label': "GAIA'S LANDING", 'bounds': [0, 0, 81, 11],
                                                 'space': 'initial-base-label-origin-top-left'})


if __name__ == '__main__':
    unittest.main()
