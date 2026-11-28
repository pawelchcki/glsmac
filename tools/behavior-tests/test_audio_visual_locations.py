"""Check original Audio/Visual Preferences location and state evidence without assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import ProtocolError
from ui import audio_visual_locations_contract as contract


DIRECTORY = Path(__file__).parent / 'ui'


class AudioVisualLocationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = compare.read_json(DIRECTORY / 'cases/audio-visual-locations.json')
        cls.path = DIRECTORY / 'observations/smacx-gog-2.0-audio-visual-locations.json'
        cls.record = compare.read_json(cls.path)
        cls.output, = compare.validate_observations(cls.record, suite).values()

    def test_measured_preferences_windows_buttons_and_slider_thumbs(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'e2a669910e626eab4aa68cb6b56ec801bf217ce9e7bf30c50dd705bf0a96bca9')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        open_panels = [point['panel'] for point in self.output['trace'] if point['panel']]
        self.assertEqual(len(open_panels), 3)
        for panel in open_panels:
            self.assertEqual(panel['native_window_bounds'], [162, 150, 940, 540])
            self.assertEqual(panel['checkbox_list']['native_bounds'], [418, 160, 875, 441])
            self.assertEqual(len(panel['buttons']), 14)
            tab = panel['buttons']['AUDIO/VISUAL PREFERENCES']
            self.assertEqual(tab['painted_bounds'], [195, 248, 409, 268])
            self.assertTrue(tab['highlighted'])
            self.assertTrue(tab['selected'])
            self.assertEqual(panel['buttons']['CANCEL']['painted_bounds'], [195, 510, 409, 530])
            self.assertEqual([panel['sliders'][label]['value'] for label in contract.VOLUMES], [127, 85, 95, 63])
            self.assertEqual(panel['sliders']['MUSIC']['painted_thumb_bounds'], [698, 505, 716, 523])
        self.assertEqual([panel['buttons']['MAIN']['native_bounds'] for panel in open_panels],
                         [[421, 440, 541, 460]] * 3)
        self.assertEqual([panel['buttons']['MAIN']['painted_bounds'][1] for panel in open_panels],
                         [440, 441, 440])
        self.assertEqual([panel['sliders']['MAIN']['painted_thumb_bounds'] for panel in open_panels],
                         [[833, 439, 851, 457], [833, 441, 851, 457], [833, 439, 851, 457]])

    def test_pending_checkbox_toggles_and_cancels_without_moving_its_label(self):
        trace = self.output['trace']
        self.assertEqual([point['action'] for point in trace if point['panel'] is None],
                         ['initial', 'cancel', 'close'])
        original, shifted, reopened = [point['panel']['checkbox_list']['rows'] for point in trace if point['panel']]
        self.assertEqual(original[:-1], shifted[:-1])
        self.assertEqual(original, reopened)
        self.assertEqual([rows[-1]['checked'] for rows in (original, shifted, reopened)], [False, True, False])
        self.assertEqual(original[-1]['label_glyphs'], shifted[-1]['label_glyphs'])

    def test_retained_hidden_panel_and_fabricated_thumb_paint_are_rejected(self):
        output = deepcopy(self.output)
        output['trace'][3]['panel'] = output['trace'][1]['panel']
        with self.assertRaisesRegex(ProtocolError, 'Closed Audio/Visual'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][1]['panel']['sliders']['VOICE']['painted_thumb_bounds'][2] += 1
        with self.assertRaisesRegex(ProtocolError, 'thumb paint disagrees'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
