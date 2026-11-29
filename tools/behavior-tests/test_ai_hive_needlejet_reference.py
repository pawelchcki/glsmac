"""Asset-free checks for the original Hive Gun Penetrator flight."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_needlejet_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-needlejet.json'


class OriginalHiveNeedlejetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        cls.record = read_json(REFERENCE)
        cls.fixture = case['input']['fixture']
        cls.points = validate_observations(cls.record, suite)[case['id']]['checkpoints']
        cls.result = cls.points[-1]['state']['needlejet_route']
        cls.events = cls.result['events']

    def test_repeat_provenance_and_all_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['hive_source_sha256'],
                         '12b70b4af3d02aed573b5d470be1badb18c56d82750b309f82d52813b1e126a0')
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events), self.result)
        for point in self.points:
            state = point['state']
            self.assertEqual({row['id'] for row in state['players']}, contract.ROSTER)
            self.assertEqual(set(state['diplomacy']['relationships']), contract.ROSTER)
            self.assertEqual((len(state['units']), len(state['bases']), state['terrain']['tile_count']), (8, 7, 1600))

    def test_declared_recipe_and_vacant_capital_readback(self):
        held, ready, final = [p['state'] for p in self.points]
        self.assertEqual([phase['units'][2]['prototype_id'] for phase in (held, ready, final)], [2, 128, 128])
        self.assertEqual(ready['design'], contract.DESIGN)
        self.assertEqual([phase['units'][0]['visibility_mask'] for phase in (held, ready)], [0, 4])
        self.assertEqual([phase['terrain']['sites']['gaia'][9] & 3 for phase in (held, ready, final)], [1, 1, 1])
        self.assertEqual([phase['units'][0]['damage'] for phase in (held, ready, final)], [0, 0, 0])

    def test_six_evaluations_precede_native_westward_flight(self):
        self.assertEqual([row['tile'] for row in self.result['evaluated_targets']],
                         [[21, 67], [12, 8], [37, 53], [32, 20], [9, 13], [14, 60]])
        self.assertEqual(self.result['commit_entries'], 0)
        self.assertEqual([row['tile'] for row in self.result['flight']], contract.PATH)
        self.assertEqual([row['movement_spent_thirds'] for row in self.result['flight']], list(range(3, 31, 3)))
        self.assertEqual((self.events[106]['kind'], self.events[106]['result']), ('air-action-return', 0))
        self.assertEqual((self.events[107]['kind'], self.events[107]['faction']), ('enemy-turn', 3))

    def test_map_label_and_hud_have_measured_bounds(self):
        for idx, point in enumerate(self.points):
            native = point['state']['presentation']['native']
            paint = point['state']['presentation']['paint']
            elements = paint['elements']
            self.assertEqual((native['camera'][:3], native['battle_rectangles']), ([0, 19, 67], {}))
            self.assertEqual(elements['gaia-city']['bounds'], [488, 331, 569, 342])
            self.assertEqual(elements['turn-complete']['bounds'], [839, 579, 957, 589])
            self.assertEqual(elements['mission-year']['label'], f'MISSION YEAR {2102 if idx == 2 else 2101}')

    def test_rejects_extra_fixture_touch_or_substituted_design(self):
        for selector, message in (('tile', 'unrelated tile'), ('design', 'unrelated actor')):
            with self.subTest(selector=selector):
                points = deepcopy(self.points)
                state = points[1]['state']
                if selector == 'tile':
                    state['terrain']['outside_sites_sha256'] = '0' * 64
                else:
                    state['design']['components'][0] = 6
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(points, self.fixture, self.events)

    def test_rejects_committing_entry_or_invented_flight(self):
        for selector, message in (('option', 'commits an attack'), ('spent', 'spent movement')):
            with self.subTest(selector=selector):
                events = deepcopy(self.events)
                if selector == 'option':
                    events[self.result['evaluated_targets'][0]['event_index']]['option'] = 1
                else:
                    events[self.result['flight'][-1]['event_index']]['actor']['spent'] -= 3
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(self.points, self.fixture, events)


if __name__ == '__main__':
    unittest.main()
