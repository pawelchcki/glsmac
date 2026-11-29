"""Validate seven original Classic report destinations at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name('ui')
CASE = UI / 'cases/classic-report-icons.json'
RECORD = UI / 'observations/smac-gog-classic-report-icons.json'
CLASSIC = '0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01'
DESTINATIONS = (
    ('laboratory', 'LABORATORY SUMMARY'),
    ('energy-banks', 'SPARTAN FEDERATION BUDGET'),
    ('base-operations', 'SPARTAN BASE OPERATIONS'),
    ('secret-projects', 'SPARTAN SECRET PROJECT REPORTS'),
    ('satellite-survey', 'SPARTAN SATELLITE SURVEY'),
    ('security-nexus', 'SPARTAN SECURITY NEXUS'),
    ('score', 'SPARTAN ALPHA CENTAURI SCORE'),
)


class ClassicReportIconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = read_json(CASE)
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, cls.case).values()
        cls.trace = {point['id']: point for point in cls.original['trace']}
        cls.steps = cls.case['cases'][0]['input']['steps']

    def view(self, phase):
        return self.trace[phase]['locations']

    def assert_contains(self, bounds, point):
        left, top, right, bottom = bounds
        x, y = point
        self.assertTrue(left <= x < right and top <= y < bottom, (bounds, point))

    def test_repeat_pins_original_resolution_and_all_players(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['kind'], 'original-executable')
        self.assertEqual(reference['executable_sha256'], CLASSIC)
        self.assertEqual(reference['contract'], 'ui.classic_report_icons.v1')
        self.assertEqual((self.original['space'], self.original['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.original['source'], {
            'case': 'classic-conquer-rover-fresh-save-resume', 'sha256': CLASSIC,
            'launch_checkpoints': 7, 'save_checkpoints': 5,
        })
        self.assertEqual(list(self.trace), [step['id'] for step in self.steps])
        self.assertEqual(len(self.trace), 12)
        world = self.trace['map-loaded']['world']
        self.assertEqual((len(world['players']), len(world['bases']), len(world['units'])), (7, 6, 9))
        self.assertTrue(all(point['world'] == world for point in self.trace.values()))

    def test_every_report_icon_opens_and_selects_its_original_destination(self):
        old = self.view('initial-energy')
        titles = [title for _, title in DESTINATIONS]
        steps = {step['id']: step for step in self.steps}
        for slot, (phase, title) in enumerate(DESTINATIONS):
            with self.subTest(title=title):
                self.assert_contains(old['report_icons'][slot]['bounds'], steps[phase]['action'])
                report = self.view(phase)
                self.assertEqual(report['report'], title)
                self.assertEqual(report['selected_index'], slot)
                icons = report['report_icons']
                self.assertEqual([icon['index'] for icon in icons], list(range(7)))
                self.assertEqual([icon['label'] for icon in icons], titles)
                self.assertEqual([icon['index'] for icon in icons if icon['selected']], [slot])
                self.assertIn(title, [element['label'] for element in report['elements']])
                old = report
        self.assertEqual([steps[phase]['action'][0] for phase, _ in DESTINATIONS],
                         [275 + 39 * slot for slot in range(7)])

    def test_report_content_and_close_come_from_original_paint(self):
        expected = {
            'laboratory': {'BIOGENETICS', 'INFORMATION NETWORKS'},
            'base-operations': {'SPARTA COMMAND', 'IRONHOLM', 'BUNKER 118'},
            'secret-projects': {'PROJECT DESCRIPTION', 'BASE LOCATOR'},
            'satellite-survey': {'ORBITAL SPACEFLIGHT NOT YET ACHIEVED.'},
            'security-nexus': {'FORMERS', 'SCOUT PATROL', 'UNITY ROVER', 'PLANTING/TERRAFORMING'},
            'score': {'1 OBJECTIVES ACHIEVED'},
            'closed-map': {'MENU', 'COMMLINK', 'TURN COMPLETE', 'MISSION YEAR 2169'},
        }
        for phase, labels in expected.items():
            with self.subTest(phase=phase):
                self.assertTrue(labels <= {element['label'] for element in self.view(phase)['elements']})
        self.assertEqual(self.view('initial-energy'), self.view('energy-banks'))
        self.assertEqual(self.view('energy-banks')['reserves'], 91)
        close = next(element for element in self.view('score')['elements'] if element['id'] == 'close')
        self.assert_contains(close['bounds'], self.steps[-1]['action'])

    def test_report_geometry_is_indexed_at_the_actual_viewport_size(self):
        rectangles = list(walk_geometry(self.original, ('rectangle',)))
        self.assertGreater(len(rectangles), 200)
        for _, _, _, checkpoint, space, (left, top, right, bottom) in rectangles:
            self.assertIn(checkpoint, self.trace)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
