from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, flooded_shore_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-flooded-shore.json'


class FloodedShoreReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.traces, self.fixtures = [], [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = {point['id']: point['state'] for point in points}
            self.rows.append({'output': output})
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(states['selected-shore']['flooded_shore_trace'])

    def test_two_original_repeats_share_the_map_and_original_scout_placement(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], initial_progress=19), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [5, 6])
        contract.compare_cases(self.rows)
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            for point in points:
                s = point['state']
                self.assertEqual({p['id'] for p in s['players']}, contract.rising.bloom.ROSTER)
                self.assertEqual((len(s['bases']), s['terrain']['tile_count']), (7, 1600))
            scout, = contract.scout_units(points[1]['state'])
            self.assertEqual((scout['x'], scout['y'], scout['order_code'], scout['movement_spent_thirds']), (21, 67, 2, 1))

    def test_original_clearing_precedes_unit_removal_and_then_shelf_classification(self):
        control, raised = [trace['events'] for trace in self.traces]
        self.assertEqual([event['kind'] for event in control], ['schedule-check', 'progress-write'])
        self.assertEqual([event['kind'] for event in raised],
                         ['schedule-check', 'progress-write', 'climate-entry', 'improvement-clear',
                          'vehicle-remove-entry', 'vehicle-remove-return', 'climate-return', 'sea-rise-notice'])
        self.assertEqual([row['shore_items'] for row in raised], [1085446] * 3 + [1052674] * 2 + [1052672] * 3)
        self.assertEqual([row['tiles'][1] for row in raised], [[96, 60]] * 6 + [[72, 60]] * 2)
        self.assertEqual(raised[4]['slot'], 0)
        self.assertEqual(raised[4]['gaian_units'], [contract.SCOUT])
        self.assertEqual(raised[5]['gaian_units'], [])
        self.assertEqual([row['units'] for row in raised], [7] * 5 + [6] * 3)
        below, flooded = [states['settled-map'] for states in self.states]
        self.assertEqual(contract.rising.differences(below, flooded), {(21, 67)})
        self.assertEqual(flooded['terrain']['land_to_water'], [[21, 67]])
        self.assertEqual([unit['native_slot'] for unit in flooded['units']], list(range(6)))
        self.assertEqual([unit['owner'] for unit in flooded['units']], [unit['owner'] for unit in below['units'][1:]])
        self.assertEqual(flooded['lowland_tiles']['records'][1][8], 1)
        self.assertEqual(flooded['lowland_tiles']['records'][1][9] & 2, 0)

    def test_original_selects_the_surviving_scout_or_shows_the_empty_shelf(self):
        control, flooded = self.states
        notice = flooded['sea-rise-warning']['sea_level_presentation']['elements']
        self.assertEqual(notice['message']['bounds'], [389, 293, 670, 308])
        self.assertEqual(notice['ok']['bounds'], [182, 422, 840, 442])
        land, sea = [s['selected-shore']['sea_level_presentation']['elements'] for s in self.states]
        self.assertEqual(land['improvements']['bounds'], [147, 667, 210, 678])
        self.assertEqual(land['unit-name']['bounds'], [37, 642, 106, 651])
        self.assertEqual(land['unit-orders'], {'label': 'NO ORDERS', 'bounds': [15, 712, 70, 721],
                                               'measurement': 'glyph-pixels'})
        self.assertEqual(sea['coordinates']['bounds'], [189, 681, 232, 692])
        self.assertEqual(sea['depth']['label'], 'DEPTH: 37M')
        self.assertEqual(sea['depth']['bounds'], [147, 639, 209, 650])
        self.assertEqual([contract.scout_units(control[key])[0]['order_code'] for key in ('settled-map', 'selected-shore')],
                         [2, 0])

    def test_guard_rejects_reordered_native_store_and_an_unrelated_vehicle_mutation(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(trace['events'])
        events[3], events[4] = events[4], events[3]
        with self.assertRaisesRegex(ProtocolError, 'native clear and removal chronology'):
            contract.normalize(points, fixture, events)
        wrong = deepcopy(self.points[0])
        contract.scout_units(wrong[-1]['state'])[0]['order_code'] = 2
        with self.assertRaisesRegex(ProtocolError, 'clear Hold'):
            contract.normalize(wrong, self.fixtures[0], self.traces[0]['events'])
        world = deepcopy(self.rows)
        target = next(point['state'] for point in world[1]['output']['checkpoints'] if point['id'] == 'settled-map')
        target['units'][0]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'outside its observed tile and unit removal'):
            contract.compare_cases(world)


if __name__ == '__main__':
    unittest.main()
