from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name('ui')
DISTRIBUTIONS = ('economy', 'psych', 'labs')


class SocialEnergyAllocationTests(unittest.TestCase):
    def setUp(self):
        self.suite = read_json(UI / 'cases/social-energy-allocation.json')
        self.record = read_json(UI / 'observations/smacx-gog-2.0-social-energy-allocation.json')
        self.output, = validate_observations(self.record, self.suite).values()
        self.trace = {point['action']['id']: point for point in self.output['trace']}

    def ratios(self, point):
        percentages = self.trace[point]['native']['percentages']['1']
        return tuple(percentages[kind] for kind in DISTRIBUTIONS)

    def test_repeated_route_and_all_player_coverage(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], 'ui.social_energy_allocation.v1')
        self.assertEqual(self.record['reference']['executable_sha256'], EXECUTABLE_SHA256)
        case, = self.suite['cases']
        self.assertEqual(self.output['size'], case['input']['viewport'])
        self.assertEqual(self.output['space'], 'viewport-pixels-top-left')
        self.assertEqual([point['action'] for point in self.trace.values()],
                         [{'id': 'initial'}, *case['input']['actions']])
        world = self.output['world']
        self.assertEqual(world['turn'], 1)
        self.assertEqual([row['id'] for row in world['players']], list(range(1, 8)))
        for section in ('units', 'bases'):
            self.assertEqual(sorted(row['owner'] for row in world[section]), list(range(1, 8)))
        initial = self.trace['initial']['native']['percentages']
        self.assertEqual(set(initial), set('1234567'))
        self.assertEqual(set(self.output['factions']), set('1234567'))
        for point in self.trace.values():
            rows = point['native']['percentages']
            self.assertEqual({owner: rows[owner] for owner in '234567'},
                             {owner: initial[owner] for owner in '234567'})
            self.assertTrue(all(sum(value.values()) == 100 for value in rows.values()))

    def test_live_fields_reset_cancel_and_commit(self):
        expected = {
            'initial': (50, 0, 50), 'open': (50, 0, 50), 'lock-labs': (50, 0, 50),
            'raise-psych': (40, 10, 50), 'reset': (50, 0, 50), 'raise-psych-after-reset': (30, 20, 50),
            'cancel': (50, 0, 50), 'reopen-after-cancel': (50, 0, 50),
            'raise-psych-for-commit': (40, 10, 50), 'ok': (40, 10, 50),
            'reopen-after-ok': (40, 10, 50), 'unlock-labs': (40, 10, 50), 'lower-labs': (50, 10, 40),
        }
        self.assertEqual({point: self.ratios(point) for point in self.trace}, expected)
        self.assertEqual([point['native']['locks']['labs'] for point in self.trace.values()],
                         [False, False, True, True, True, True, True, True, True, True, True, False, False])
        for point in self.trace.values():
            self.assertFalse(point['native']['locks']['psych'])
            self.assertFalse(point['native']['locks']['economy'])

    def test_native_and_painted_control_locations_and_visibility(self):
        for name, point in self.trace.items():
            native = point['native']
            if name in {'initial', 'cancel', 'ok'}:
                self.assertEqual(point['view'], 'map')
                self.assertIsNone(point['paint'])
                self.assertEqual(native['allocation_owner_entry_count'], 97)
                self.assertEqual([entry['id'] for entry in native['controls']], ['labs-lock', 'psych-lock', 'economy-lock'])
                self.assertTrue(all(not entry['subtree_visible'] for entry in native['controls']))
                self.assertEqual(native['dialog_controls'], [])
                continue
            self.assertEqual(point['view'], 'social-engineering')
            self.assertEqual(native['allocation_owner_entry_count'], 103)
            self.assertEqual(len(native['controls']), 9)
            self.assertEqual(len(native['dialog_controls']), 18)
            for row in native['controls']:
                distribution, role = row['id'].split('-', 1)
                paint = point['paint']['lanes'][distribution]
                amount = native['percentages']['1'][distribution]
                self.assertTrue(row['subtree_visible'])
                self.assertEqual(row['viewport_bounds'], paint[role])
                self.assertEqual(paint['locked'], native['locks'][distribution])
                self.assertEqual(paint['caption']['text'], f'{distribution.upper()} {amount}%')
            for row in native['dialog_controls']:
                self.assertTrue(row['subtree_visible'])
                self.assertEqual(row['viewport_bounds'], point['paint']['buttons'][row['id']]['bounds'])
        opened = self.trace['open']['paint']
        self.assertEqual(opened['buttons']['reset']['bounds'], [430, 515, 592, 535])
        self.assertEqual(opened['lanes']['labs']['lock'], [516, 739, 540, 753])
        self.assertEqual(opened['lanes']['psych']['increase'], [487, 709, 507, 729])

    def test_painted_tracks_fills_and_active_arrows(self):
        opened = self.trace['open']['paint']['lanes']
        self.assertEqual(opened['psych']['bar_track'], [289, 739, 507, 753])
        self.assertIsNone(opened['psych']['bar_fill'])
        advances = (('raise-psych', 311), ('raise-psych-after-reset', 333), ('raise-psych-for-commit', 311))
        for point, right in advances:
            row = self.trace[point]['paint']['lanes']['psych']
            self.assertEqual(row['highlighted_arrows'], ['increase'])
            self.assertEqual(row['bar_fill'], [289, 739, right, 753])
        row = self.trace['lower-labs']['paint']['lanes']['labs']
        self.assertEqual(row['bar_track'], [540, 739, 758, 753])
        self.assertEqual(row['bar_fill'], [540, 739, 628, 753])
        self.assertEqual(row['highlighted_arrows'], ['decrease'])


if __name__ == '__main__':
    unittest.main()
