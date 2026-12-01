"""Verify the original compact Workshop and observed draft/Cancel lifecycle."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import LOCAL, NATIVE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-viewport.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-viewport.json'


class CrossfireCompactWorkshopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        cls.case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point['id']: point for point in cls.output['trace']}
        cls.steps = {step['id']: step for step in cls.case['input']['steps']}

    def elements(self, phase):
        return {row['id']: row for row in self.trace[phase]['paint']['elements']}

    def contains(self, bounds, point):
        left, top, right, bottom = bounds
        x, y = point
        return left <= x < right and top <= y < bottom

    def test_pinned_original_runs_use_a_physical_small_display(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_workshop_viewport.v1')
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(list(self.trace), list(self.steps))
        self.assertEqual(len(self.trace), 11)
        world = self.output['world']
        self.assertEqual([player['id'] for player in world['players']], list(range(1, 8)))
        self.assertEqual((len(world['bases']), len(world['units'])), (7, 7))

    def test_original_tour_workshop_and_map_lifecycle(self):
        self.assertEqual([p['modal_state'] for p in self.trace.values()], [0, 1, 1, 2, 1, 2, 2, 1, 0, 1, 0])
        self.assertTrue(self.contains(self.elements('tour')['tour-continue']['bounds'], self.steps['workshop']['action']))
        self.assertEqual(self.elements('workshop')['title']['label'], 'DESIGN WORKSHOP')
        for point in self.trace.values():
            self.assertIs(point['registration'][0]['subtree_visible'], point['modal_state'] != 0)
        for phase in ('map', 'canceled', 'done'):
            self.assertIsNone(self.trace[phase]['native_window'])
            self.assertIsNone(self.trace[phase]['draft'])
            self.assertEqual(set(self.elements(phase)), {'menu', 'commlink', 'turn', 'year'})
        self.assertTrue(self.contains(self.elements('colony-draft')['cancel']['bounds'], self.steps['canceled']['action']))
        self.assertTrue(self.contains(self.elements('reopened')['done']['bounds'], self.steps['done']['action']))

    def test_weapon_picker_highlights_actual_colony_cell_and_draft_is_discarded(self):
        for phase, selected in (('weapon-picker', 'weapon-0-0'), ('picker-reopened', 'weapon-0-0'),
                                ('colony-hover', 'weapon-3-2')):
            elements = self.elements(phase)
            cells = {identity: row for identity, row in elements.items() if 'row' in row and 'column' in row}
            self.assertEqual(len(cells), 20)
            self.assertEqual(sum(cell['clipped'] for cell in cells.values()), 5)
            self.assertEqual([identity for identity, cell in cells.items() if cell['selected']], [selected])
            self.assertEqual(cells['weapon-3-2']['label'], 'COLONY MODULE')
        self.assertTrue(self.contains(self.elements('colony-hover')['weapon-3-2']['bounds'],
                                      self.steps['colony-draft']['action']))
        original = self.trace['workshop']['draft']
        self.assertEqual((original['slot'], original['weapon_id']), (64, 0))
        self.assertEqual(self.trace['colony-draft']['draft'], dict(original, weapon_id=17))
        self.assertEqual(self.trace['picker-escaped']['draft'], original)
        self.assertEqual(self.trace['reopened']['draft'], original)
        for phase, preview in (('workshop', ('SCOUT INFANTRY', 8)), ('colony-draft', ('COLONY POD', 24)),
                               ('reopened', ('SCOUT INFANTRY', 8))):
            name, cost = preview
            self.assertEqual(self.trace[phase]['paint']['preview'], {'preview_name': name, 'cost_minerals': cost})

    def test_native_registered_controls_and_visible_paint_have_separate_locations(self):
        open_state = self.trace['workshop']
        self.assertEqual(open_state['native_window']['native_client_bounds'], [104, 0, 727, 387])
        self.assertEqual(open_state['native_window']['local_surface'], [0, 0, 623, 387])
        self.assertEqual(len(open_state['native_controls']), 13)
        native_weapon = open_state['native_controls']['weapon-slot']
        self.assertEqual(native_weapon, {'local_bounds': [30, 101, 129, 186], 'native_client_bounds': [134, 101, 233, 186]})
        self.assertTrue(self.contains(self.elements('workshop')['weapon-slot']['bounds'],
                                      self.steps['weapon-picker']['action']))
        boxes = list(walk_geometry(self.output, ('rectangle',)))
        self.assertTrue({VIEWPORT_SPACE, NATIVE, LOCAL} <= {space for _, _, _, _, space, _ in boxes})
        window_spaces = {space for _, path, _, _, space, _ in boxes
                         if path[-2:] == ('native_window', 'native_client_bounds')}
        self.assertEqual(window_spaces, {NATIVE})
        self.assertTrue(all(0 <= x < right <= 800 and 0 <= y < bottom <= 600
                            for _, _, _, _, space, (x, y, right, bottom) in boxes if space == VIEWPORT_SPACE))
