from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, ecology_neutral_turn_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.BASELINE.with_name('smacx-gog-2.0-ecology-neutral-turn.json')


class NeutralTurnReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        self.baseline = read_json(contract.BASELINE)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.fixture = case['input']['fixture']
        self.states = [row['state'] for row in self.points]
        self.trace = self.states[-1]['neutral_turn_trace']
        self.prefix = contract.known_outbreak(self.baseline)['outbreak_trace']['events']

    def test_two_fresh_runs_link_the_exact_independent_outbreak(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['profile'], 'ecology-neutral-turn-v1')
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(reference['map_sha256'], self.baseline['reference']['map_sha256'])
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.trace['baseline_adapter_sha256'], self.baseline['reference']['adapter_sha256'])
        self.assertEqual(self.trace['birth_events_verified'], 14)
        self.assertEqual(contract.normalize(self.points, self.fixture, self.prefix + self.trace['events'], self.baseline),
                         self.trace)
        for point in self.points:
            state = point['state']
            self.assertEqual({row['id'] for row in state['players']}, contract.outbreak.bloom.ROSTER | {contract.outbreak.NEUTRAL})
            self.assertEqual((len(state['bases']), len(state['units'])), (7, 9))

    def test_two_native_phase_returns_match_the_placement_and_clear_the_order(self):
        route = [contract.settled_units(state) for state in self.states]
        self.assertEqual(route, [[contract.tower(morale=1), contract.worm([20, 62])],
                                [contract.tower(), contract.worm([21, 61], spent=3)],
                                [contract.tower(), contract.worm([22, 60], spent=3)]])
        for i, year in enumerate((3, 4)):
            offset = i * 18
            events = self.trace['events'][offset:offset + 18]
            self.assertEqual([event['faction'] for event in events[:6]], list(range(2, 8)))
            self.assertEqual((events[6]['turn'], events[6]['active']), (year, 0))
            start = contract.ROUTE[i]
            self.assertEqual(events[7]['unit'], contract.worm(start))
            self.assertEqual(events[8]['unit'], contract.worm(start, order=88))
            self.assertEqual(events[8]['result'], 0)
            self.assertEqual([event['write'] for event in events[9:17]], ['lift-x', 'lift-y', 'drop-x', 'drop-y'] * 2)
            self.assertTrue(all(event['unit']['spent'] == 3 for event in events[9:17]))
            self.assertEqual(events[-1]['units'], route[i + 1])

    def test_native_tiles_and_measured_hud_distinguish_tower_site_and_worms_destinations(self):
        for i, state in enumerate(self.states):
            tiles = state['neutral_tiles']['route']
            self.assertEqual([r[1:3] for r in tiles], [[20, 62], [21, 61], [22, 60]])
            self.assertEqual([r[9] for r in tiles], [[34, 0, 0], [34, 2, 0], [34, 0, 2]][i])
            self.assertEqual(tiles[0][6], 3)
            if i:
                self.assertEqual(tiles[i][6], 1)
                elements = state['ecology_presentation']['elements']
                self.assertEqual(elements['terrain']['bounds'], [147, 653, 211, 664])
                self.assertEqual(elements['tile-coordinates']['bounds'], [189, 681, 232, 692])
                self.assertEqual(elements['turn-complete']['bounds'], [839, 579, 957, 589])
                self.assertEqual(elements['mission-year']['bounds'], [789, 729, 888 + i, 738])

    def test_guard_rejects_displaced_tower_missing_position_write_and_changed_planner_order(self):
        events = self.prefix + self.trace['events']
        world = deepcopy(self.points)
        tower = next(row for row in world[-1]['state']['units'] if row['native_slot'] == contract.TOWER)
        tower['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'different settled tower or worms position'):
            contract.normalize(world, self.fixture, events, self.baseline)
        altered = deepcopy(events)
        altered.pop(len(self.prefix) + 10)
        with self.assertRaisesRegex(ProtocolError, 'native phase count'):
            contract.normalize(self.points, self.fixture, altered, self.baseline)
        altered = deepcopy(events)
        altered[len(self.prefix) + 8]['unit']['order'] = 0
        with self.assertRaisesRegex(ProtocolError, 'stationary order change'):
            contract.normalize(self.points, self.fixture, altered, self.baseline)


if __name__ == '__main__':
    unittest.main()
