"""Check the original compact Workshop rejection of an intrinsic design rename."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-workshop-duplicate-apply.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-workshop-duplicate-apply.json'


class CrossfireWorkshopDuplicateApplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(CASES)
        cls.case, = cases['cases']
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {step['id']: step for step in cls.output['trace']}

    def elements(self, phase):
        return {entry['id']: entry for entry in self.trace[phase]['paint']['elements']}

    def test_two_pinned_original_runs_and_opening_world(self):
        ref = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(ref['executable_sha256'], EXECUTABLE_SHA256)
        self.assertEqual(ref['contract'], 'ui.crossfire_workshop_duplicate_apply.v1')
        self.assertEqual((self.output['space'], self.output['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual([player['id'] for player in self.output['world']['players']], list(range(1, 8)))
        self.assertEqual(list(self.trace), [step['id'] for step in self.case['input']['steps']])
        self.assertEqual(len(self.trace), 9)

    def test_original_alert_and_ok_have_measured_locations(self):
        alert = self.elements('apply-warning')
        self.assertEqual(alert['alert']['bounds'], [140, 202, 660, 399])
        self.assertEqual(alert['title']['label'], 'OPERATIONS DIRECTOR')
        self.assertEqual(alert['title']['bounds'], [316, 215, 480, 225])
        self.assertEqual(alert['portrait']['bounds'], [149, 236, 347, 356])
        self.assertIn('SCOUT PATROL', alert['message-line-1']['label'])
        self.assertEqual(alert['message-line-2']['label'], 'BE RENAMED.')
        self.assertEqual(alert['alert-ok']['label'], 'OK')
        self.assertEqual(alert['alert-ok']['bounds'], [152, 369, 646, 389])
        left, top, right, bottom = alert['alert-ok']['bounds']
        selected = next(step for step in self.case['input']['steps'] if step['id'] == 'intrinsic-selected')
        x, y = selected['action']
        self.assertTrue(left <= x < right and top <= y < bottom)

    def test_apply_returns_to_existing_stock_design_and_keeps_prototypes(self):
        phases = ('workshop', 'named-draft', 'apply-warning', 'intrinsic-selected')
        draft, named, warning, intrinsic = (self.trace[stage]['draft'] for stage in phases)
        self.assertEqual((draft['slot'], draft['custom_name']), (64, ''))
        self.assertEqual(named, dict(draft, custom_name='Trace Scout'))
        self.assertEqual(warning, named)
        self.assertEqual(intrinsic, dict(draft, slot=2))
        self.assertEqual(self.elements('intrinsic-selected')['intrinsic-name']['label'], 'SCOUT PATROL')
        self.assertEqual(self.elements('intrinsic-selected')['intrinsic-quote']['label'], 'COST: 8')
        self.assertEqual([self.trace[stage]['modal_state'] for stage in (*phases, 'done')], [1, 1, 2, 1, 0])
        self.assertTrue(any(row['slot'] == 2 and row['name'] == 'Scout Patrol' for row in self.output['prototypes']))
        self.assertTrue(all(row['name'] != 'Trace Scout' for row in self.output['prototypes']))
