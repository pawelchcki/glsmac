from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name('ui')


def location_rectangles(node):
    if isinstance(node, dict):
        for name, child in node.items():
            if name in ('bounds', 'glyph_bounds', 'frame_bounds', 'menu_bounds', 'menu_control', 'right_glyph_bounds'):
                if child is not None:
                    yield child
            else:
                yield from location_rectangles(child)
    elif isinstance(node, list):
        for child in node:
            yield from location_rectangles(child)


class ResignLocationsTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/resign-locations.json')
        self.record = read_json(UI / 'observations/smacx-gog-2.0-resign-locations.json')
        results = validate_observations(self.record, self.suite)
        self.decline = results['resign-default-decline']
        self.confirm = results['resign-confirm-and-archives']

    def test_reference_is_bound_to_both_original_routes(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], 'ui.resign_locations.v1')
        self.assertEqual(self.record['reference']['executable_sha256'], EXECUTABLE_SHA256)
        for case, output in zip(self.suite['cases'], (self.decline, self.confirm), strict=True):
            self.assertEqual(output['size'], case['input']['viewport'])
            self.assertEqual(output['space'], 'viewport-pixels-top-left')
            self.assertEqual([step['input'] for step in output['trace'][1:]], case['input']['actions'])
            for left, top, right, bottom in location_rectangles(output['trace']):
                self.assertTrue(0 <= left < right <= 1024)
                self.assertTrue(0 <= top < bottom <= 768)

    def test_menu_and_default_decline(self):
        declined = self.decline['trace']
        self.assertEqual(declined[:4], self.confirm['trace'][:4])
        self.assertEqual([point['id'] for point in declined],
                         ['map-ready', 'game-menu', 'game-cascade', 'confirm-default', 'declined'])
        self.assertEqual(len(declined[1]['paint']['headers']), 9)
        child = declined[2]['paint']['child']
        action = next(row for row in child['rows'] if row.get('label') == 'RESIGN')
        self.assertEqual(action['bounds'], [140, 602, 421, 622])
        left, top, right, bottom = action['bounds']
        x, y = declined[3]['input']
        self.assertTrue(left <= x < right and top <= y < bottom)
        self.assertEqual(len(declined[-1]['paint']['headers']), 9)
        self.assertIsNone(declined[-1]['paint']['child'])
        self.assertEqual(self.decline['world'], self.confirm['world'])
        self.assertEqual(len(self.decline['world']['players']), 7)
        self.assertEqual(len(self.decline['world']['units']), 7)
        self.assertEqual(len(self.decline['world']['bases']), 7)

    def test_confirmation_focus_and_readouts(self):
        first, yes, score, archives = self.confirm['trace'][3:]
        self.assertEqual([point['id'] for point in (first, yes, score, archives)],
                         ['confirm-default', 'confirm-yes', 'score', 'archives'])
        self.assertEqual(first['paint']['prompt']['label'], 'ARE YOU READY TO RETIRE?')
        choices = first['paint']['choices']
        self.assertEqual([row['bounds'] for row in choices], [[272, 320, 749, 340], [272, 342, 749, 362]])
        self.assertEqual([row['selected'] for row in choices], [True, False])
        self.assertEqual([row['selected'] for row in yes['paint']['choices']], [False, True])
        self.assertEqual(first['paint']['ok']['bounds'], [272, 372, 749, 392])
        self.assertEqual([(row['label']['label'], row['value']['label']) for row in score['paint']['rows']],
                         [('POPULATION', '+1'), ('TECHNOLOGY', '+1'), ('ALPHA CENTAURI SCORE', '2')])
        self.assertEqual([(row['label'], row['bounds']) for row in score['paint']['controls']],
                         [('DATALINKS', [265, 510, 511, 530]), ('CLOSE', [513, 510, 759, 530])])
        self.assertEqual(len(score['paint']['hud_icons']), 7)
        self.assertEqual([icon['index'] for icon in score['paint']['hud_icons'] if icon['highlighted']], [6])
        self.assertEqual(score['paint']['hud_caption']['label'], 'GAIAN ALPHA CENTAURI SCORE, M.Y. 2101')

    def test_archives_paint_and_native_modal_guard(self):
        archives = self.confirm['trace'][-1]['paint']
        self.assertEqual([line['label'] for line in archives['title']], ['WELCOME TO THE', 'PLANETARY ARCHIVES'])
        self.assertEqual(archives['title_of_work']['label'], "LADY DEIRDRE'S BIG BOOK OF RECYCLING TANKS HUMOR")
        self.assertEqual(archives['rating']['label'], 'ALPHA CENTAURI RATING: 0%')
        self.assertEqual(archives['art'], {'book': [189, 223, 366, 368], 'divider': [419, 113, 421, 644],
                                          'portrait': [247, 523, 302, 624]})
        self.assertEqual(archives['close']['bounds'], [768, 649, 888, 669])
        for output, modal_states in ((self.decline, [0, 0, 1, 1, 0]), (self.confirm, [0, 0, 1, 1, 1, 1, 1])):
            self.assertEqual([step['native'] for step in output['trace']],
                             [{'turn': 1, 'human_mask': 2, 'alive_mask': 255, 'modal_flag': modal}
                              for modal in modal_states])


if __name__ == '__main__':
    unittest.main()
