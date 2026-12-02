"""Verify the recorded original compact Social Engineering session."""

from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import LOCAL, NATIVE, VIEWPORT_SPACE, element_metadata, walk_geometry


UI = Path(__file__).with_name('ui')
CASES = UI / 'cases/crossfire-social-viewport.json'
RECORD = UI / 'observations/smacx-gog-2.0-crossfire-social-viewport.json'
CROSSFIRE = '01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf'
RATES = ('economy', 'psych', 'labs')
PHASES = (
    ('map', (50, 0, 50), None),
    ('tour', (50, 0, 50), False),
    ('social', (50, 0, 50), False),
    ('labs-locked', (50, 0, 50), True),
    ('psych-raised', (40, 10, 50), True),
    ('canceled', (50, 0, 50), None),
    ('reopened', (50, 0, 50), True),
    ('raised-before-reset', (40, 10, 50), True),
    ('reset', (50, 0, 50), True),
    ('raised-after-reset', (30, 20, 50), True),
    ('applied', (30, 20, 50), None),
    ('reopened-after-ok', (30, 20, 50), True),
    ('closed-map', (30, 20, 50), None),
)


class CrossfireSocialViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point['id']: point for point in cls.original['trace']}

    def test_provenance_display_and_opening_world(self):
        source = self.record['reference']
        self.assertEqual((self.record['repeat'], source['executable_sha256']), (2, CROSSFIRE))
        self.assertEqual((source['engine_version'], source['contract']),
                         ('wine-11.20', 'ui.crossfire_social_viewport.v1'))
        self.assertEqual(source['adapter_sha256'],
                         '879c6fbc2861947195c081fda070a368c6a97919ee86fdcf1808d59bf26476b3')
        self.assertEqual((self.original['space'], self.original['size']), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.original['desktop'], {'current': [800, 600], 'maximum': [800, 600]})
        self.assertEqual(tuple(self.trace), tuple(phase for phase, _, _ in PHASES))
        self.assertEqual(set(self.original['native_factions']), {str(slot) for slot in range(1, 8)})
        world = self.original['world']
        self.assertEqual([len(world[key]) for key in ('players', 'units', 'bases')], [7, 7, 7])
        for state in self.trace.values():
            self.assertEqual(state['allocations'].keys(), self.original['native_factions'].keys())
            for slot in range(2, 8):
                self.assertEqual(state['allocations'][str(slot)], self.trace['map']['allocations'][str(slot)])

    def test_cancel_reset_and_ok_retain_measured_rates_and_lock(self):
        for phase, rates, locked in PHASES:
            with self.subTest(phase=phase):
                state = self.trace[phase]
                self.assertEqual(tuple(state['allocations']['1'][key] for key in RATES), rates)
                if locked is None:
                    self.assertIsNone(state['draft'])
                    self.assertNotIn('registration', state)
                    self.assertEqual(state['paint'], self.trace['map']['paint'])
                    continue
                self.assertEqual(state['registration']['allocation_locks'],
                                 {'economy': False, 'labs': locked, 'psych': False})
                if phase == 'tour':
                    continue
                painted = state['paint']['allocations']
                self.assertEqual(tuple(painted[key]['percent'] for key in RATES), rates)
                self.assertEqual(tuple(painted[key]['locked'] for key in RATES), (False, False, locked))
                self.assertEqual(painted['psych']['bar_fill'] is not None, rates[1] > 0)
        self.assertEqual(self.trace['raised-after-reset']['paint'], self.trace['reopened-after-ok']['paint'])

    def test_original_tour_policies_ratings_and_registered_controls(self):
        self.assertEqual([row['id'] for row in self.trace['tour']['paint']['elements']], [
            'tour', 'tour-message', 'tour-start', 'tour-start-label',
            'tour-continue', 'tour-continue-label',
        ])
        state = self.trace['social']
        paint = state['paint']
        self.assertEqual(paint['panel_frame'], [18, 33, 778, 337])
        self.assertEqual([row['heading']['label'] for row in paint['policies']],
                         ['POLITICS', 'ECONOMICS', 'VALUES', 'FUTURE SOCIETY'])
        self.assertEqual([len(row['cells']) for row in paint['policies']], [4] * 4)
        self.assertEqual([row['cells'][0]['selected_option']['label'] for row in paint['policies']],
                         ['FRONTIER', 'SIMPLE', 'SURVIVAL', 'NONE'])
        self.assertEqual([(row['label']['label'], row['value']['label']) for row in paint['society']['ratings']], [
            ('ECONOMY', '0'), ('EFFIC', '+2'), ('SUPPORT', '0'), ('MORALE', '-1'), ('POLICE', '-1'),
            ('GROWTH', '0'), ('PLANET', '+1'), ('PROBE', '0'), ('INDUSTRY', '0'), ('RESEARCH', '0'),
        ])
        self.assertEqual(state['draft']['ratings'], [0, 2, 0, 0, -1, -1, 0, 1, 0, 0, 0])
        tree = state['registration']
        self.assertEqual([len(tree[key]) for key in ('widgets', 'allocation_widgets')], [18, 9])
        self.assertEqual(tree['allocation_owner']['native_client_bounds'], [0, 343, 800, 600])
        self.assertEqual(tree['widgets'][0]['native_client_bounds'], [0, 33, 833, 387])
        self.assertEqual([point['label'] for point in paint['footer']], ['OK', 'RESET', 'CANCEL'])

    def test_location_index_preserves_painted_local_and_client_spaces(self):
        rows = list(walk_geometry(self.original, ('rectangle',)))
        counts = Counter(row[4] for row in rows)
        self.assertEqual(set(counts), {VIEWPORT_SPACE, LOCAL, NATIVE})
        self.assertGreater(counts[VIEWPORT_SPACE], 800)
        for phase, locked in (('social', False), ('labs-locked', True)):
            _, path, _, _, space, bounds = next(
                row for row in rows if row[3] == phase and row[1][-3:] == ('allocations', 'labs', 'lock')
            )
            self.assertEqual((space, bounds), (VIEWPORT_SPACE, [366, 571, 390, 585]))
            self.assertEqual(element_metadata(self.original, path, space), {
                'element_state': {'locked': locked}, 'viewport_size': [800, 600],
            })
        for _, path, _, _, space, bounds in rows:
            if space != VIEWPORT_SPACE:
                continue
            self.assertEqual(element_metadata(self.original, path, space)['viewport_size'], [800, 600])
            self.assertTrue(0 <= bounds[0] < bounds[2] <= 800 and 0 <= bounds[1] < bounds[3] <= 600)
