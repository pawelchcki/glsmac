from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicScenarioEditorTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/classic-scenario-editor.json')
        self.record = read_json(UI / 'observations/smac-gog-classic-scenario-editor.json')
        self.case, = self.suite['cases']
        self.output = validate_observations(self.record, self.suite)[self.case['id']]
        self.points = {step['action']['id']: step['locations'] for step in self.output['trace']}

    def assertViewportBounds(self, bounds):
        left, top, right, bottom = bounds
        self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, bounds)

    def test_fresh_original_repeats_and_independent_landing(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], 'ui.classic_scenario_editor.v1')
        prefix, = read_json(UI / 'observations/smac-gog-classic-landing-locations.json')['observations']
        self.assertEqual(self.output['prefix'], prefix['output'])
        self.assertEqual(self.case['input']['landing_prefix'], prefix['id'])
        self.assertEqual([step['action'] for step in self.output['trace']], self.case['input']['actions'])
        self.assertEqual(len(self.points), 28)
        for frame in self.points.values():
            self.assertEqual(frame['space'], 'viewport-pixels-top-left')
            self.assertEqual(frame['size'], [1024, 768])

    def test_warning_choices_and_enabled_disabled_editor_rows(self):
        warning = self.points['activate']['dialog']
        self.assertEqual(warning, self.points['activate-again']['dialog'])
        self.assertEqual(warning['title']['label'], 'SCENARIO EDITOR')
        self.assertIn('PERMANENTLY MARKED', warning['prompt'][0]['label'])
        yes = self.points['yes-selected']['dialog']
        self.assertEqual([name for name, choice in warning['choices'].items() if choice['selected']], ['no'])
        self.assertEqual([name for name, choice in yes['choices'].items() if choice['selected']], ['yes'])
        self.assertEqual(self.points['scenario'], self.points['scenario-again'])
        self.assertEqual(self.points['scenario'], self.points['scenario-disabled'])
        inactive = self.points['scenario']['menu']['child']
        active = self.points['scenario-active']['menu']['child']
        self.assertEqual([row.get('label') for row in inactive['rows']],
                         [row.get('label') for row in active['rows']])
        self.assertEqual(len(active['rows']), 34)
        self.assertEqual((inactive['rows'][1]['tone'], active['rows'][1]['tone']), ('dark', 'light'))
        self.assertEqual(active['rows'][0]['measured_shortcut']['label'], 'CTRL+K')
        self.assertEqual(self.points['enable']['notice']['label'], 'SCENARIO EDITOR ACTIVATED.')
        self.assertEqual(self.points['disable']['notice']['label'], 'SCENARIO EDITOR DEACTIVATED.')
        self.assertNotIn('editor', self.points['disable'])
        self.assertEqual(self.points['attempt-close']['view'], 'map')
        labels = self.points['attempt-close']['hud']['labels']
        self.assertIn('MISSION YEAR 2101', [label['label'] for label in labels])

    def test_all_editor_cells_and_brush_rows_with_real_ok_and_cancel(self):
        editor = self.points['enable']['editor']
        self.assertEqual([(item['row'], item['column']) for item in editor['tools']],
                         [(row, column) for row in range(5) for column in range(5)])
        self.assertEqual([(item['row'], item['column']) for item in editor['swatches']],
                         [(row, column) for row in range(3) for column in range(2)])
        for item in (*editor['tools'], *editor['swatches']):
            self.assertViewportBounds(item['paint'])
        picker = self.points['brush']['dialog']
        names = ('SINGLE SQUARE', 'CROSS', *(f'RADIUS {radius}' for radius in range(1, 9)))
        self.assertEqual(set(picker['choices']), set(names))
        for ordinal, name in enumerate(names):
            choice = picker['choices'][name]
            self.assertEqual(choice['glyph']['label'], name)
            self.assertEqual(choice['bounds'][1], 273 + 22 * ordinal)
            self.assertViewportBounds(choice['bounds'])
        choices = (('brush', 'SINGLE SQUARE', 0), ('brush-radius-3', 'RADIUS 3', 0),
                   ('brush-reopen', 'RADIUS 3', 3), ('brush-cross-draft', 'CROSS', 3))
        for point, name, value in choices:
            row = self.points[point]
            self.assertEqual([label for label, choice in row['dialog']['choices'].items()
                              if choice['selected']], [name])
            self.assertEqual(row['editor']['status']['brush-value']['value'], value)
        self.assertEqual(self.points['apply-brush']['editor'], self.points['cancel-brush']['editor'])
        self.assertEqual(self.points['cancel-brush']['editor']['status']['brush-value']['value'], 3)

    def test_topology_notices_and_lagging_painted_status(self):
        rows = self.points['edit-map-active']['menu']['child']['rows']
        self.assertEqual(len(rows), 36)
        change, = [row for row in rows if row.get('label') == 'CHANGE BRUSH SIZE']
        self.assertEqual(change['measured_shortcut']['label'], '7')
        self.assertEqual(self.points['toggle-flat']['dialog']['prompt']['label'], 'MAP SET TO FLAT.')
        self.assertEqual(self.points['toggle-round']['dialog']['prompt']['label'], 'MAP SET TO ROUND.')
        for name in ('toggle-flat', 'flat-confirm', 'toggle-round', 'round-confirm'):
            self.assertEqual(self.points[name]['editor']['status']['world']['label'], 'MAP SIZE: 40X80 ROUND')


if __name__ == '__main__':
    unittest.main()
