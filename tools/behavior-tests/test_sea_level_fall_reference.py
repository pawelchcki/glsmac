from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, sea_level_fall_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-sea-level-fall.json'


class SeaLevelFallReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.traces, self.fixtures = [], [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = {p['id']: p['state'] for p in points}
            self.rows.append({'output': output})
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(states['selected-lowland']['sea_level_trace'])

    def test_exact_repeats_keep_the_same_prepared_shoreline_and_one_schedule_difference(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(dict(self.fixtures[0], initial_progress=19), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [4, 5])
        contract.compare_cases(self.rows)
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']}, contract.bloom.ROSTER)
                self.assertEqual((len(state['bases']), len(state['units']), state['terrain']['tile_count']), (7, 7, 1600))

    def test_original_sea_level_and_actual_climate_return_expose_only_the_declared_shelf(self):
        control, fall = [trace['events'] for trace in self.traces]
        self.assertEqual([row['kind'] for row in control], ['schedule-check', 'progress-write'])
        self.assertEqual([row['kind'] for row in fall],
                         ['schedule-check', 'progress-write', 'climate-entry', 'climate-return', 'sea-fall-notice'])
        self.assertEqual([row['climate']['progress'] for row in control], [18, 19])
        self.assertEqual([row['climate']['progress'] for row in fall], [19, 20, 0, 0, 0])
        self.assertEqual([row['climate']['sea_level'] for row in fall], [0, 0, -1, -1, -1])
        self.assertEqual([row['climate']['pending'] for row in fall], [-1, -1, 0, 0, 0])
        self.assertEqual(fall[2]['tiles'], [[72, 59]] * 3 + [[96, 64]])
        self.assertEqual(fall[3]['tiles'], [[96, 59]] * 3 + [[96, 64]])
        before, after = [states['settled-map'] for states in self.states]
        self.assertEqual(contract.rising.differences(before, after), {tuple(tile) for tile in contract.SHELF})
        self.assertEqual(after['terrain']['water_to_land'], contract.SHELF)
        self.assertEqual([row[4:7] for row in before['lowland_tiles']['records']], [[59, 65, 2]] * 3 + [[64, 1, 2]])
        self.assertEqual([row[4:7] for row in after['lowland_tiles']['records']], [[59, 1, 2]] * 3 + [[64, 1, 2]])
        cities = [next(city for city in s['bases'] if city['id'] == contract.CITY_ID) for s in (before, after)]
        self.assertEqual([city['worked_tile_mask'] for city in cities], [3, 1])
        self.assertEqual([city['resources'] for city in cities], [{'minerals': 10, 'nutrients': 2},
                                                                 {'minerals': 10, 'nutrients': 1}])

    def test_notice_and_native_picked_tile_match_the_actual_original_hud_positions(self):
        control, fall = self.states
        self.assertNotIn('sea-fall-warning', control)
        notice = fall['sea-fall-warning']['sea_level_presentation']['elements']
        self.assertEqual(notice['caption']['bounds'], [430, 266, 590, 276])
        self.assertEqual(notice['message']['bounds'], [389, 293, 673, 308])
        self.assertEqual(notice['ok']['bounds'], [182, 422, 840, 442])
        self.assertEqual(notice['illustration']['bounds'], [177, 287, 377, 406])
        shelf, land = [states['selected-lowland']['sea_level_presentation']['elements'] for states in (control, fall)]
        self.assertEqual(shelf['terrain']['label'], 'OCEAN SHELF')
        self.assertEqual(shelf['depth']['label'], 'DEPTH: 38M')
        self.assertEqual(shelf['endangered']['bounds'], [147, 653, 230, 662])
        self.assertEqual(land['terrain']['label'], 'FLAT & ARID')
        self.assertEqual(land['elevation']['bounds'], [147, 625, 199, 634])
        for hud in (shelf, land):
            self.assertEqual(hud['tile-coordinates']['bounds'], [189, 681, 232, 692])
            self.assertEqual(hud['mission-year']['bounds'], [789, 729, 889, 738])

    def test_guard_rejects_wrong_sea_direction_and_forged_tiles_or_city_nutrients(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(trace['events'])
        events[2]['climate']['sea_level'] = 1
        with self.assertRaisesRegex(ProtocolError, 'verified climate and notice call chronology'):
            contract.normalize(points, fixture, events)
        changed = deepcopy(points)
        changed[-1]['state']['terrain']['water_to_land'] = []
        with self.assertRaisesRegex(ProtocolError, 'shelf emergence'):
            contract.normalize(changed, fixture, trace['events'])
        changed = deepcopy(self.rows)
        settled = next(point['state'] for point in changed[1]['output']['checkpoints'] if point['id'] == 'settled-map')
        settled['bases'][0]['resources']['nutrients'] = 2
        with self.assertRaisesRegex(ProtocolError, 'outside the observed shelf and Gaian base effects'):
            contract.compare_cases(changed)


if __name__ == '__main__':
    unittest.main()
