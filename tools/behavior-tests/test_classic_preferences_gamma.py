from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicPreferencesGammaTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-preferences-gamma.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-preferences-gamma.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.points = {point['action']['id']: point['locations'] for point in self.output['trace']}

    def test_original_classic_prefix_and_all_actions(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_preferences_gamma.v1')
        older, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.output['prefix'], older['output'])
        case, = self.suite['cases']
        self.assertEqual(case['input']['landing_prefix'], older['id'])
        self.assertEqual([point['action'] for point in self.output['trace']], case['input']['actions'])
        self.assertTrue(all(point['space'] == 'viewport-pixels-top-left' and point['size'] == case['input']['viewport']
                            for point in self.points.values()))

    def test_remaining_preference_rows_and_volume_controls(self):
        views = {'basic': ('PREFERENCES', 8), 'advanced': ('ADV. PREFERENCES', 12),
                 'automation': ('AUTOMATION PREFERENCES', 14), 'audio-visual': ('AUDIO/VISUAL PREFERENCES', 8)}
        for name, (selected, row_count) in views.items():
            panel = self.points[name]
            self.assertEqual(panel['view'], name)
            self.assertEqual(panel['frame'], [185, 150, 885, 540])
            self.assertEqual(len(panel['rows']), row_count)
            self.assertEqual(len(panel['controls']), 10)
            self.assertEqual([label for label, child in panel['controls'].items() if child['highlighted']], [selected])
            self.assertEqual(len(set(row['label'] for row in panel['rows'])), row_count)
        self.assertEqual(self.points['automation']['rows'][-1]['label'], 'ALWAYS INVESTIGATE MONOLITH.')
        audio = self.points['audio-visual']['volume']
        self.assertEqual(set(audio), {'MAIN ON', 'VOICE ON', 'SFX ON', 'MUSIC ON'})
        for row in audio.values():
            left, thumb, right = row['left_arrow'], row['thumb'], row['right_arrow']
            self.assertTrue(left[2] <= thumb[0] < thumb[2] <= right[0])
            self.assertLessEqual(row['track'][0], thumb[0])
            self.assertGreaterEqual(row['track'][2], thumb[2])
            self.assertTrue(row['highlighted'])

    def test_gamma_preview_observes_one_step_and_cancel_restoration(self):
        opened = self.points['gamma-open']
        edited = self.points['gamma-change']
        self.assertEqual(opened['value']['label'], '1.000000')
        self.assertEqual(edited['value']['label'], '1.010000')
        self.assertEqual(opened['slider'], {'track': [394, 407, 630, 431], 'thumb': [459, 409, 480, 429],
                                            'left-arrow': [397, 410, 415, 428], 'right-arrow': [609, 410, 627, 428]})
        self.assertEqual(edited['slider'], opened['slider'])
        self.assertEqual(edited['preview_bounds'], [394, 368, 630, 401])
        self.assertEqual([point['gray'] for point in opened['samples']], [1, 56, 106, 156, 226, 232])
        self.assertEqual([point['gray'] for point in edited['samples']], [1, 57, 107, 157, 227, 233])
        self.assertEqual(self.points['gamma-reopen'], opened)
        self.assertEqual(self.points['gamma-cancel'], self.points['audio-visual'])
        self.assertEqual(self.points['gamma-recancel'], self.points['audio-visual'])
        closed = self.points['prefs-cancel']
        self.assertEqual(closed['view'], 'map')
        self.assertEqual({key: value for key, value in closed.items() if key != 'view'},
                         self.output['prefix']['trace'][-1]['locations'])


if __name__ == '__main__':
    unittest.main()
