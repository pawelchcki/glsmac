"""Verify the original compact roster and Vehicle Presets route."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import LOCAL, NATIVE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-roster.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-roster.json'
BASELINE = UI / 'observations/smacx-gog-2.0-crossfire-workshop-viewport.json'


class CrossfireWorkshopRosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {row['id']: row for row in cls.output['trace']}
        cls.steps = {row['id']: row for row in case['input']['steps']}

    def elements(self, phase):
        return {item['id']: item for item in self.trace[phase]['paint']['elements']}

    def assert_inside(self, phase, identity, step):
        left, top, right, bottom = self.elements(phase)[identity]['bounds']
        x, y = self.steps[step]['action']
        self.assertTrue(left <= x < right and top <= y < bottom)

    def test_physical_small_display_and_pinned_all_player_opening(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(list(self.trace), list(self.steps))
        self.assertEqual(len(self.trace), 14)
        baseline = read_json(BASELINE)['observations'][0]['output']
        self.assertEqual(self.output['world'], baseline['world'])
        self.assertEqual(self.output['prototypes'], baseline['prototypes'])
        self.assertEqual([player['id'] for player in self.output['world']['players']], list(range(1, 8)))

    def test_actual_arrows_scroll_measured_cells_and_preserve_native_draft(self):
        phases = ('workshop', 'scroll-right', 'scroll-right-again', 'left-first', 'left-second')
        self.assertEqual([self.trace[phase]['draft'] for phase in phases], [self.trace['workshop']['draft']] * 5)
        pages = [self.trace[phase]['paint']['roster'] for phase in phases]
        self.assertEqual([page[0]['label'] for page in pages], ['EMPTY SLOT #63', 'EMPTY SLOT #64', '* COLON',
                                                                 '* COLON', 'EMPTY SLOT #64'])
        self.assertEqual([[row['column'] for row in page if row['selected']] for page in pages], [[5], [4], [3], [3], [4]])
        for page in pages:
            self.assertEqual(len(page), 10)
            self.assertEqual([row['label'] for row in page if row['occupied']], ['* COLON', '* FORME', '* SCOUT'])
        self.assertEqual(pages[1][:-1], [dict(cell, column=i) for i, cell in enumerate(pages[0][1:])])
        self.assertEqual(pages[2][:-1], [dict(cell, column=i) for i, cell in enumerate(pages[1][1:])])
        self.assertEqual(pages[3], pages[2])
        self.assertEqual(pages[4], pages[1])
        for index, destination in enumerate(phases[1:]):
            direction = 'roster-right' if index < 2 else 'roster-left'
            self.assert_inside(phases[index], direction, destination)
        self.assertEqual(self.elements('workshop')['roster-left']['bounds'], [13, 544, 24, 581])
        self.assertEqual(self.elements('workshop')['roster-right']['bounds'], [524, 544, 535, 582])

    def test_stock_formers_and_transport_warning_keep_the_original_recipe(self):
        selection = self.trace['select-formers']
        warning = self.trace['transport-warning']
        dismissed = self.trace['warning-dismissed']
        self.assert_inside('left-second', 'roster-2', 'select-formers')
        self.assertTrue(self.elements('select-formers')['roster-2']['selected'])
        self.assertEqual((selection['draft']['slot'], selection['draft']['weapon_id']), (1, 18))
        self.assertEqual(selection['paint']['preview'], {'preview_name': 'FORMERS', 'cost_minerals': 16,
                                                         'prototype_status_visible': False})
        self.assertEqual(selection['draft'], warning['draft'])
        self.assertEqual(selection['draft'], dismissed['draft'])
        self.assertEqual(selection['paint']['preview'], dismissed['paint']['preview'])
        self.assertEqual(warning['modal_state'], 2)
        self.assert_inside('select-formers', 'preset-6-0', 'transport-warning')
        self.assert_inside('transport-warning', 'warning-ok', 'warning-dismissed')
        items = self.elements('transport-warning')
        self.assertTrue(items['preset-6-0']['highlighted'])
        self.assertEqual(items['warning']['bounds'], [140, 202, 660, 399])
        self.assertEqual(items['warning-title']['label'], 'CHIEF ENGINEER')
        self.assertEqual(items['warning-message-line-2']['label'], 'CURRENT TECHNOLOGY.')
        self.assertEqual(items['warning-ok']['bounds'], [152, 369, 646, 389])

    def test_garrison_rewrites_the_draft_and_cancel_restores_opening(self):
        draft = self.trace['warning-dismissed']['draft']
        preset = self.trace['apply-garrison-preset']
        self.assert_inside('warning-dismissed', 'preset-0-0', 'apply-garrison-preset')
        self.assertEqual(preset['draft'], dict(draft, weapon_id=0))
        self.assertEqual(preset['paint']['preview'], {'preview_name': 'SCOUT INFANTRY', 'cost_minerals': 8,
                                                      'prototype_status_visible': False})
        self.assertEqual(preset['paint']['roster'], self.trace['warning-dismissed']['paint']['roster'])
        self.assert_inside('apply-garrison-preset', 'cancel', 'cancel')
        self.assertIsNone(self.trace['cancel']['draft'])
        self.assertIsNone(self.trace['cancel']['native_window'])
        self.assertEqual(self.trace['reopen']['draft'], self.trace['workshop']['draft'])
        self.assertEqual(self.trace['reopen']['paint']['roster'], self.trace['workshop']['paint']['roster'])
        self.assertEqual(self.trace['reopen']['paint']['preview'], self.trace['workshop']['paint']['preview'])
        self.assert_inside('reopen', 'done', 'done')
        self.assertIsNone(self.trace['done']['draft'])
        formers, = [row for row in self.output['prototypes'] if row['slot'] == 1]
        self.assertEqual((formers['name'], formers['weapon_id']), ('Formers', 18))

    def test_presets_and_roster_bounds_are_measured_in_rendered_pixels(self):
        open_state = self.trace['workshop']
        self.assertEqual(open_state['native_window']['native_client_bounds'], [104, 0, 727, 387])
        self.assertEqual(open_state['native_window']['local_surface'], [0, 0, 623, 387])
        visible = self.elements('workshop')
        self.assertEqual(len([row for row in visible.values() if row['parent'] == 'presets' and row['role'] == 'button']), 14)
        self.assertEqual(len([row for row in visible.values() if row['parent'] == 'roster' and row['role'] == 'option']), 10)
        for point in self.trace.values():
            self.assertIs(point['registration'][0]['subtree_visible'], point['modal_state'] != 0)
            elements = point['paint']['elements']
            identities = {row['id'] for row in elements}
            self.assertEqual(len(identities), len(elements))
            for row in elements:
                left, top, right, bottom = row['bounds']
                self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600, row)
                if row['parent'] is not None:
                    self.assertIn(row['parent'], identities)
        spaces = {space for _, _, _, _, space, _ in walk_geometry(self.output, ('rectangle',))}
        self.assertTrue({VIEWPORT_SPACE, NATIVE, LOCAL} <= spaces)


if __name__ == '__main__':
    unittest.main()
