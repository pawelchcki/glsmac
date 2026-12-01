"""Verify the original compact Workshop component grids and gated second ability."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-components.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-components.json'


class CrossfireWorkshopComponentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        cls.case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point['id']: point for point in cls.output['trace']}

    def elements(self, phase):
        return {row['id']: row for row in self.trace[phase]['paint']['elements']}

    def test_repeat_provenance_and_all_original_actor_locations(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_workshop_components.v1')
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual([player['id'] for player in self.output['world']['players']], list(range(1, 8)))
        self.assertEqual((len(self.output['world']['bases']), len(self.output['world']['units'])), (7, 7))
        self.assertEqual(list(self.trace), [step['id'] for step in self.case['input']['steps']])

    def test_component_glyphs_and_painted_frame_counts_differ(self):
        for phase, count, title, statistic in (
            ('chassis', 9, 'INFANTRY', 'LAND 1'),
            ('shielding', 14, 'NO ARMOR', 'SHIELDING 1'),
            ('reactor', 4, 'FISSION PLANT', 'POWER 1'),
        ):
            with self.subTest(view=phase):
                elements = self.elements(phase)
                cells = [row for row in elements.values() if 'row' in row and 'column' in row]
                self.assertEqual(len(cells), count)
                self.assertEqual([row['id'] for row in cells if row['selected']], [f'{phase}-0-0'])
                self.assertEqual(elements[f'{phase}-0-0-label']['label'], title)
                self.assertEqual(elements[f'{phase}-0-0-statistic']['label'], statistic)
                self.assertEqual(sum(row['id'].endswith('-silhouette') for row in elements.values()), count - 1)
                self.assertEqual(self.trace[phase]['modal_state'], 2)
                self.assertTrue(self.trace[phase]['registration'][0]['subtree_visible'])
                self.assertEqual(self.trace[f'{phase}-returned']['modal_state'], 1)

    def test_first_ability_option_and_second_ability_warning(self):
        first, second = self.elements('ability-1'), self.elements('ability-2')
        self.assertEqual(first['dialog']['bounds'], [187, 252, 613, 349])
        self.assertEqual(first['dialog-title']['label'], 'SELECT SPECIAL ABILITY')
        self.assertEqual(first['choice-label']['label'], 'NO SPECIAL ABILITY')
        self.assertTrue(first['choice']['selected'])
        self.assertEqual([first[key]['label'] for key in ('dialog-ok', 'dialog-cancel')], ['OK', 'CANCEL'])
        self.assertEqual(second['dialog']['bounds'], [140, 202, 660, 399])
        self.assertEqual(second['dialog-title']['label'], 'CHIEF ENGINEER')
        self.assertIn('TWO SPECIAL ABILITIES', second['prerequisite-line-1']['label'])
        self.assertIn('NEURAL GRAFTING', second['prerequisite-line-2']['label'])
        self.assertEqual(second['portrait']['bounds'], [149, 236, 347, 356])
        self.assertEqual(second['dialog-ok']['label'], 'OK')
        self.assertEqual([self.trace[phase]['modal_state'] for phase in (
            'ability-1', 'ability-1-returned', 'ability-2', 'ability-2-returned', 'done')], [2, 1, 2, 1, 0])
        draft = self.trace['workshop']['draft']
        self.assertEqual(draft['ability_flags'], 0)
        self.assertTrue(all(point['draft'] == draft for point in self.trace.values() if point['modal_state']))

    def test_original_paint_stays_in_viewport_and_each_card_contains_its_click(self):
        roles = {'chassis': 'chassis', 'shielding': 'armor', 'reactor': 'reactor',
                 'ability-1': 'ability-1', 'ability-2': 'ability-2'}
        for step in self.case['input']['steps']:
            if step['id'] in roles:
                left, top, right, bottom = self.elements('workshop')[roles[step['id']]]['bounds']
                x, y = step['action']
                self.assertTrue(left <= x < right and top <= y < bottom)
        paint = [bounds for _, _, _, _, space, bounds in walk_geometry(self.output, ('rectangle',))
                 if space == VIEWPORT_SPACE]
        self.assertGreater(len(paint), 1_000)
        self.assertTrue(all(0 <= x < right <= 800 and 0 <= y < bottom <= 600 for x, y, right, bottom in paint))
