from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
TUTORIAL = 'TUTORIAL MESSAGES.'


class ClassicTutorialPreferenceTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-tutorial-preference.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-tutorial-preference.json')
        self.outputs = validate_observations(self.record, self.suite)
        self.cancel, self.confirm = ({step['action']['id']: step['locations'] for step in output['trace']}
                                     for output in self.outputs.values())

    def test_exact_original_repeats_and_independent_prefix(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_tutorial_preference.v1')
        prior, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        for case in self.suite['cases']:
            output = self.outputs[case['id']]
            self.assertEqual([step['action'] for step in output['trace']], case['input']['actions'])
            self.assertEqual(output['prefix'], prior['output'])
            self.assertEqual(case['input']['landing_prefix'], prior['id'])
            self.assertTrue(all(step['locations']['space'] == 'viewport-pixels-top-left' and
                                step['locations']['size'] == case['input']['viewport'] for step in output['trace']))

    def test_checkbox_edit_reopen_and_exact_geometry(self):
        self.assertEqual(self.cancel['preferences-open'], self.confirm['preferences-open'])
        self.assertEqual(self.cancel['draft-disable'], self.confirm['draft-disable'])
        self.assertEqual(self.cancel['preferences-reopen'], self.cancel['preferences-open'])
        self.assertEqual(self.confirm['preferences-reopen'], self.confirm['draft-disable'])
        on, = [row for row in self.cancel['preferences-open']['rows'] if row['label'] == TUTORIAL]
        off, = [row for row in self.cancel['draft-disable']['rows'] if row['label'] == TUTORIAL]
        self.assertTrue(on['checked'])
        self.assertFalse(off['checked'])
        self.assertEqual(on['label_bounds'], off['label_bounds'])
        self.assertEqual(on['checkbox_bounds'], [418, 163, 436, 181])
        self.assertEqual(off['checkbox_bounds'], [419, 164, 435, 180])
        self.assertEqual(self.cancel['preferences-open']['rows'][1:], self.cancel['draft-disable']['rows'][1:])

    def test_cancel_preserves_two_guides_and_ok_reaches_the_same_underlying_windows(self):
        city = self.cancel['city-with-guide']
        workshop = self.cancel['workshop-with-guide']
        self.assertEqual(city['view'], 'city-tour')
        self.assertEqual(city['guide']['buttons']['tour-close']['label'], 'CLOSE')
        self.assertEqual(workshop['view'], 'workshop-guide')
        self.assertEqual([element['bounds'] for element in workshop['elements'] if element['id'] == 'tour-continue'],
                         [[327, 725, 624, 745]])
        self.assertEqual(self.confirm['city-ready'], self.cancel['city-ready'])
        self.assertEqual(self.confirm['workshop-ready'], self.cancel['workshop-ready'])
        self.assertEqual(self.confirm['city-ready']['project']['label'], 'FORMERS')
        self.assertEqual(self.confirm['workshop-ready']['draft'], {'name': 'SCOUT INFANTRY', 'cost_minerals': 10})

    def test_map_hud_after_every_close(self):
        for state in (self.cancel, self.confirm):
            map_views = [step for step in state.values() if step['view'] == 'map']
            self.assertEqual(len(map_views), 4)
            self.assertTrue(all(view == state['preferences-close'] for view in map_views))


if __name__ == '__main__':
    unittest.main()
