"""Verify the original compact Datalinks category routes and recorded locations."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-datalinks-compact-sweep.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-datalinks-compact-sweep.json'
LARGE_SWEEP = UI / 'observations/smacx-gog-2.0-datalinks-category-sweep.json'


class CrossfireCompactDatalinksSweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = read_json(CASES)
        cls.case, = data['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, data).values()
        cls.trace = cls.output['trace']
        cls.opened = cls.trace[1]
        cls.views = cls.trace[2:-1]

    def test_reference_pins_the_original_physical_display_and_world(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_datalinks_compact_sweep.v1')
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        world = self.output['world']
        self.assertEqual([row['id'] for row in world['players']], list(range(1, 8)))
        self.assertEqual((len(world['bases']), len(world['units'])), (7, 7))
        self.assertEqual(len(self.trace), 19)

    def test_all_original_category_routes_record_selection_and_article_titles(self):
        expected = self.case['input']['categories']
        large = read_json(LARGE_SWEEP)['observations'][0]['output']['trace']
        article_titles = {step['id']: step['paint']['article']['title'] for step in large[1:-1]}
        self.assertEqual([row['label'] for row in self.opened['category_controls']], expected)
        self.assertEqual([step['library']['title']['label'] for step in self.views], expected)
        for phase, label in zip(self.views, expected, strict=True):
            with self.subTest(category=label):
                tabs = phase['category_controls']
                selected, = (tab for tab in tabs if tab['selected'])
                self.assertEqual(selected['label'], label)
                self.assertEqual(phase['id'], f"category-{selected['column']}-{selected['row']}")
                self.assertEqual(phase['native']['category'],
                                 selected['row'] if selected['column'] == 0 else 15 - selected['row'])
                self.assertEqual(phase['native']['list']['top'], 0)
                self.assertEqual(phase['article']['title']['label'], article_titles[phase['id']])
        self.assertEqual(self.opened['article']['title']['label'], 'ZONE OF CONTROL')

    def test_short_original_lists_keep_row_slots_and_hide_their_scrollbars(self):
        by_category = {phase['library']['title']['label']: phase for phase in self.views}
        reactor = by_category['REACTOR TYPES']
        self.assertEqual(reactor['native']['list'], {'top': 0, 'visible_row_slots': 20, 'count': 4})
        self.assertFalse(reactor['scrollbar_visible'])
        self.assertTrue(by_category['ALL CATEGORIES']['scrollbar_visible'])
        for phase in (self.opened, *self.views):
            library = phase['library']
            scrollbars = {key for key in library if key.startswith('scroll_')}
            self.assertEqual(scrollbars, {'scroll_up', 'scroll_down', 'scroll_thumb'}
                             if phase['scrollbar_visible'] else set())
            native_scroll = any(node['id'] == 'library-scroll' and node['subtree_visible']
                                for node in phase['registry']['widgets'])
            self.assertEqual(native_scroll, phase['scrollbar_visible'])

    def test_original_close_and_painted_geometry(self):
        for phase in (self.trace[0], self.trace[-1]):
            self.assertEqual(phase['native'], {'visible': False})
            self.assertFalse(phase['registry']['widgets'][0]['subtree_visible'])
            self.assertEqual(phase['map_controls']['menu']['label'], 'MENU')
        for phase in (self.opened, *self.views):
            self.assertTrue(phase['registry']['widgets'][0]['subtree_visible'])
            self.assertEqual([phase['footer'][control]['label'] for control in ('back', 'exit')], ['BACK', 'EXIT'])
        rectangles = [row for row in walk_geometry(self.output, ('rectangle',)) if row[4] == VIEWPORT_SPACE]
        self.assertEqual(len(rectangles), 1134)
        self.assertTrue(all(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600
                            for _, _, _, _, _, (x1, y1, x2, y2) in rectangles))
