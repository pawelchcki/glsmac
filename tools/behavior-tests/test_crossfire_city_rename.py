"""Verify original compact city Rename selection, native name and map paint."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-city-rename.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-city-rename.json'


class CrossfireCityRenameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        cls.spec = cases['cases'][0]['input']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {row['id']: row for row in cls.output['trace']}

    def elements(self, phase):
        return {element['id']: element for element in self.trace[phase]['paint']['elements']}

    def test_two_pinned_original_runs_and_complete_opening(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_city_rename.v1')
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual(list(self.trace), [point['id'] for point in self.spec['steps']])
        self.assertEqual(len(self.trace), 12)
        world = self.output['world']
        self.assertEqual([player['id'] for player in world['players']], list(range(1, 8)))
        self.assertEqual((len(world['bases']), len(world['units'])), (7, 7))

    def test_measured_name_editor_default_and_typed_text(self):
        first = self.elements('rename-open')
        self.assertEqual(first, self.elements('rename-reopened'))
        self.assertEqual(first['name-dialog']['bounds'], [167, 240, 633, 361])
        self.assertEqual(first['title']['label'], 'CHIEF LIBRARIAN')
        self.assertEqual(first['selection']['bounds'], [226, 302, 314, 319])
        self.assertTrue(first['selection']['selected'])
        self.assertEqual(first['original-name']['label'], "GAIA'S LANDING")
        for phase in ('rename-typed', 'rename-retyped'):
            edited = self.elements(phase)
            self.assertEqual(edited['typed-name']['label'], 'TRACE PORT')
            self.assertTrue(edited['caret']['focused'])
            self.assertEqual(edited['caret']['bounds'], [289, 302, 290, 319])
            self.assertEqual(self.trace[phase]['native_modal'], 1)
            text_right = edited['typed-name']['bounds'][2]
            self.assertGreaterEqual(edited['caret']['bounds'][0], text_right)
            self.assertNotIn('selection', edited)
            controls = self.trace[phase]['paint']['controls']
            self.assertEqual([controls[role]['label'] for role in ('ok', 'cancel')], ['OK', 'CANCEL'])

    def test_cancel_preserves_native_name_and_confirm_changes_city_and_map(self):
        ordered = list(self.trace)
        changed = ordered.index('rename-confirmed')
        before, after = ordered[:changed], ordered[changed:]
        for phase in before:
            self.assertEqual(self.trace[phase]['name'], "Gaia's Landing")
        for phase in after:
            self.assertEqual(self.trace[phase]['name'], 'Trace Port')
        initial = self.trace['map']['paint']
        for phase in ('renamed-map', 'closed-city'):
            actual = self.trace[phase]
            self.assertEqual(actual['paint']['base_label'], {'label': 'TRACE PORT', 'bounds': [404, 235, 460, 244]})
            self.assertEqual(actual['paint']['production_label'], initial['production_label'])
            self.assertEqual(actual['native']['queues'], self.trace['map']['native']['queues'])
            self.assertEqual(actual['native']['stock_minerals'], 9)
        self.assertEqual(self.trace['city-reopened']['native']['name'], 'Trace Port')
