from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest

from original_locations import HUD_LOCAL, LOCAL, NATIVE, ROOT, UNSPECIFIED, VIEWPORT_SPACE
from original_locations import json_pointer, locations, main, walk_rectangles


class OriginalLocationsTests(unittest.TestCase):
    def test_named_geometry_keeps_local_and_native_spaces_and_excludes_world_arrays(self):
        data = {'space': VIEWPORT_SPACE, 'action': {'id': 'open'}, 'locations': {
            'panel/part~ink': {'label': 'OK', 'bounds': [1, 2, 4, 6], 'glyph_bounds': [2, 3, 4, 5],
                               'local_bounds': [0, 0, 3, 4], 'native_bounds': [1, 0, 4, 4]},
            'battle_rectangles': {'attacker-panel': [0, 0, 100, 100]},
            'panes': {'year': [5, 6, 37, 36]},
            'detail_bounds': [[7, 8, 10, 12], [7, 20, 10, 24]],
            'world': {'owned_tech_ids': [1, 2, 4, 5], 'camera': [2, 3, 4, 5]},
            'context': {'coordinate_space': 'context-menu-origin-top-left',
                        'rows': [{'viewport_bounds': [7, 8, 9, 10], 'bounds': [1, 1, 3, 3]}]},
        }}
        found = {json_pointer(path): (label, point, space, bounds)
                 for path, label, point, space, bounds in walk_rectangles(data)}
        start = '/locations/panel~1part~0ink/'
        self.assertEqual(found[start + 'bounds'], ('OK', 'open', VIEWPORT_SPACE, [1, 2, 4, 6]))
        self.assertEqual(found[start + 'local_bounds'][2], LOCAL)
        self.assertEqual(found[start + 'native_bounds'][2], NATIVE)
        self.assertEqual(found['/locations/battle_rectangles/attacker-panel'][2], HUD_LOCAL)
        self.assertEqual(found['/locations/context/rows/0/bounds'][2], 'context-menu-origin-top-left')
        self.assertEqual(found['/locations/context/rows/0/viewport_bounds'][2], VIEWPORT_SPACE)
        self.assertEqual(found['/locations/panes/year'][2], VIEWPORT_SPACE)
        self.assertEqual(found['/locations/detail_bounds/1'][3], [7, 20, 10, 24])
        self.assertEqual(len(found), 10)
        self.assertEqual(list(walk_rectangles({'bounds': [0, 0, 10, 10]}))[0][3], UNSPECIFIED)
        self.assertEqual(list(walk_rectangles({'bounds': [0, 0, True, 10]})), [])

    def test_original_case_includes_source_pointer_back_to_measured_rectangle(self):
        entry = next(row for row in locations(ROOT) if row['edition'] == 'classic'
                     and row['checkpoint'] == 'enable' and row['label'] == 'SCENARIO EDITOR ACTIVATED.')
        self.assertEqual(entry['case'], 'classic-scenario-editor-brush-and-map-topology')
        self.assertEqual(entry['space'], VIEWPORT_SPACE)
        self.assertEqual(entry['repeat'], 2)
        with (ROOT / Path(entry['source'])).open() as source:
            data = json.load(source)
        for part in entry['pointer'].split('/')[1:]:
            data = data[int(part)] if isinstance(data, list) else data[part.replace('~1', '/').replace('~0', '~')]
        self.assertEqual(data, entry['bounds'])

    def test_cli_filters_case_space_and_original_edition(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--edition', 'classic', '--space', 'context-menu-origin-top-left',
                                   '--match', 'Zoom to Base', '--summary']), 0)
        result = json.loads(output.getvalue())
        self.assertGreater(result['rectangles'], 0)
        self.assertEqual(result['spaces'], {'context-menu-origin-top-left': result['rectangles']})


if __name__ == '__main__':
    unittest.main()
