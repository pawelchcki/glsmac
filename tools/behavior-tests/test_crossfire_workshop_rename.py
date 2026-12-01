"""Check original compact name editing, caret paint and Workshop rollback."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-rename.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-rename.json'


class CrossfireWorkshopRenameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point['id']: point for point in cls.output['trace']}
        cls.steps = {step['id']: step for step in case['input']['steps']}

    def elements(self, phase):
        return {row['id']: row for row in self.trace[phase]['paint']['elements']}

    def test_two_fresh_original_runs_and_pinned_world(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_workshop_rename.v1')
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(len(self.trace), 12)
        self.assertEqual(list(self.trace), list(self.steps))
        self.assertEqual([player['id'] for player in self.output['world']['players']], list(range(1, 8)))

    def test_original_default_selection_and_typed_insertion_caret(self):
        for phase in ('name-open', 'name-reopened'):
            original = self.elements(phase)
            self.assertEqual(original['editor']['bounds'], [167, 249, 633, 353])
            self.assertEqual(original['field']['bounds'], [177, 286, 621, 315])
            self.assertTrue(original['field']['focused'])
            self.assertEqual(original['name-selection']['bounds'], [226, 290, 309, 307])
            self.assertTrue(original['name-selection']['selected'])
            self.assertEqual(original['default-name']['label'], 'SCOUT INFANTRY')
        for phase in ('name-typed', 'name-retyped'):
            edited = self.elements(phase)
            self.assertEqual(edited['name-text']['label'], 'TRACE SCOUT')
            self.assertEqual(edited['name-text']['bounds'], [226, 293, 297, 304])
            self.assertEqual(edited['name-caret']['bounds'], [298, 290, 299, 307])
            self.assertTrue(edited['name-caret']['focused'])
            self.assertNotIn('name-selection', edited)
        self.assertEqual(self.elements('name-open'), self.elements('name-reopened'))
        self.assertEqual(self.elements('name-typed'), self.elements('name-retyped'))

    def test_editor_cancel_and_ok_have_separate_native_draft_effects(self):
        original = self.trace['workshop']['draft']
        self.assertEqual(original['custom_name'], '')
        for phase in ('name-open', 'name-typed', 'name-cancel', 'name-reopened', 'name-retyped', 'workshop-reopened'):
            self.assertEqual(self.trace[phase]['draft'], original)
        accepted = self.trace['named-draft']
        self.assertEqual(accepted['draft'], dict(original, custom_name='Trace Scout'))
        self.assertEqual(accepted['paint']['preview'], {'preview_name': 'TRACE SCOUT', 'cost_minerals': 8})
        self.assertEqual(self.trace['workshop-reopened']['paint']['preview'],
                         {'preview_name': 'SCOUT INFANTRY', 'cost_minerals': 8})
        self.assertIsNone(self.trace['workshop-cancel']['draft'])
        self.assertIsNone(self.trace['done']['draft'])

    def test_atomic_editor_actions_land_inside_measured_original_bounds(self):
        for prior, step, role in (
            ('name-typed', 'name-cancel', 'editor-cancel'),
            ('name-retyped', 'named-draft', 'editor-ok'),
        ):
            x, y = self.steps[step]['action']
            left, top, right, bottom = self.elements(prior)[role]['bounds']
            self.assertTrue(left <= x < right and top <= y < bottom)
        rectangles = [bounds for _, _, _, _, space, bounds in walk_geometry(self.output, ('rectangle',))
                      if space == VIEWPORT_SPACE]
        self.assertTrue(all(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600 for x1, y1, x2, y2 in rectangles))
