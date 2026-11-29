"""Asset-free checks for the original Hive Chopper evaluation and return."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_chopper_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-chopper.json'


class OriginalHiveChopperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        cls.fixture = case['input']['fixture']
        cls.record = read_json(REFERENCE)
        cls.points = validate_observations(cls.record, suite)[case['id']]['checkpoints']
        cls.result = cls.points[-1]['state']['chopper_route']
        cls.events = cls.result['events']

    def test_repeat_provenance_and_all_faction_world(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events), self.result)
        resolved = self.points[-1]['state']
        self.assertEqual({row['id'] for row in resolved['players']}, contract.ROSTER)
        self.assertEqual((len(resolved['units']), len(resolved['bases'])), (8, 7))
        self.assertEqual(resolved['presentation']['paint']['elements']['mission-year']['label'], 'MISSION YEAR 2102')
        for point in self.points:
            native = point['state']['presentation']['native']
            self.assertEqual((native['camera'][:3], native['hud_mode']), ([0, 19, 67], 0))

    def test_read_back_visible_actor_and_terrain_then_evaluate(self):
        held, ready, final = [p['state'] for p in self.points]
        self.assertEqual([s['units'][0]['visibility_mask'] for s in (held, ready)], [0, 4])
        self.assertEqual(ready['terrain']['anchors']['scout'][1:3], [2, 6])
        self.assertEqual(ready['terrain']['anchors']['scout'][6] & 4, 4)
        self.assertEqual(self.result['target_tile'], [2, 6])
        self.assertEqual(self.events[self.result['evaluation_event_index']]['option'], 0)
        self.assertEqual((ready['units'][0]['damage'], final['units'][0]['damage']), (9, 8))

    def test_returns_home_before_next_faction_with_same_tile_rewrite(self):
        self.assertEqual(self.result['completed_coordinate_writes'], [
            {'tile': [1, 3], 'spent': 3, 'event_index': 10},
            {'tile': [1, 3], 'spent': 24, 'event_index': 14},
        ])
        ended = self.events[self.result['air_action_return_index']]
        self.assertEqual(ended['kind'], 'air-action-return')
        self.assertEqual((ended['actor']['spent'], ended['actor']['order'], ended['result']), (24, 0, 0))
        self.assertEqual(self.events[self.result['air_action_return_index'] + 1]['faction'], 3)

    def test_rejects_unseen_actor_or_unrelated_tile_change(self):
        for field in ('visibility_mask', 'outside_anchors_sha256'):
            with self.subTest(field=field):
                points = deepcopy(self.points)
                state = points[1]['state']
                if field == 'visibility_mask':
                    state['units'][0][field] = 0
                else:
                    state['terrain'][field] = '0' * 64
                with self.assertRaisesRegex(ProtocolError, 'fixture changed an unrelated'):
                    contract.normalize(points, self.fixture, self.events)

    def test_rejects_committing_entry_or_invented_second_movement(self):
        for field in ('commit', 'movement'):
            with self.subTest(field=field):
                events = deepcopy(self.events)
                if field == 'commit':
                    events[2]['option'] = 1
                else:
                    events[14]['actor']['y'] = 5
                with self.assertRaisesRegex(ProtocolError, 'evaluate the visible Scout|same-tile rewrite'):
                    contract.normalize(self.points, self.fixture, events)

    def test_rejects_replaced_aircraft_or_hud_control(self):
        for field in ('aircraft', 'turn-button'):
            with self.subTest(field=field):
                points = deepcopy(self.points)
                state = points[-1]['state']
                if field == 'aircraft':
                    state['units'][2]['prototype_id'] = 2
                else:
                    state['presentation']['paint']['elements']['turn-complete']['bounds'][0] += 1
                with self.assertRaisesRegex(ProtocolError, 'lost the observed aircraft|camera/HUD'):
                    contract.normalize(points, self.fixture, self.events)


if __name__ == '__main__':
    unittest.main()
