from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, flooded_city_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-flooded-city.json'


class FloodedCityReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.traces, self.fixtures = [], [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = [point['state'] for point in points]
            self.rows.append({'output': output})
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(states[-1]['flooded_city_trace'])

    def test_twice_recorded_pair_differs_only_in_preinstalled_pressure_dome(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], pressure_dome_preinstalled=True), self.fixtures[1])
        contract.compare_cases(self.rows)
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            self.assertEqual(len(points), 5)
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']}, contract.ROSTER)
                self.assertEqual((len(state['bases']), len(state['units']), state['terrain']['tile_count']), (7, 7, 1600))

    def test_original_population_write_precedes_the_actual_emergency_dome_and_flood_return(self):
        emergency, guarded = [trace['events'] for trace in self.traces]
        self.assertEqual([event['kind'] for event in emergency],
                         ['schedule-check', 'progress-write', 'climate-entry', 'population-write',
                          'emergency-dome-installed', 'submerged-count-write', 'climate-return', 'sea-rise-notice'])
        self.assertEqual([event['kind'] for event in guarded],
                         ['schedule-check', 'progress-write', 'climate-entry', 'climate-return', 'sea-rise-notice'])
        self.assertEqual([event['city']['population'] for event in emergency], [6, 6, 6, 3, 3, 3, 3, 3])
        self.assertEqual([event['city']['population'] for event in guarded], [6] * 5)
        self.assertEqual((emergency[3]['facility'], emergency[3]['base_slot']), (26, 0))
        self.assertEqual([event['city']['pressure_dome'] for event in emergency], [False] * 4 + [True] * 4)
        self.assertEqual([event['city']['submerged_count'] for event in emergency], [0] * 5 + [1, 0, 0])
        self.assertEqual([event['tiles'][-1] for event in emergency], [[96, 60]] * 6 + [[72, 60]] * 2)

    def test_actual_city_panel_agrees_with_native_survival_and_portrait_counts(self):
        for index, states in enumerate(self.states):
            guarded = index == 1
            notice = states[2]['sea_level_presentation']['elements']
            self.assertEqual(notice['message']['bounds'], [389, 293, 670, 308])
            self.assertEqual(notice['ok']['bounds'], [182, 422, 840, 442])
            settled = states[3]
            terrain = settled['terrain']
            self.assertEqual(terrain['land_to_water'], [[19, 67]])
            hud = settled['sea_level_presentation']['elements']
            self.assertEqual(hud['depth']['label'], 'DEPTH: 13M')
            self.assertEqual(hud['terrain']['bounds'], [147, 625, 213, 634])
            view = states[-1]['city_presentation']
            self.assertEqual(view['elements']['pressure-dome']['bounds'], [720, 126, 806, 135])
            self.assertEqual(view['elements']['nutrient-intake-and-consumption']['label'],
                             '003-012' if guarded else '003-006')
            self.assertEqual([row['bounds'] for row in view['portraits']],
                             [[269 + 48 * i, 628, 307 + 48 * i, 676] for i in range(6 if guarded else 3)])
            unit, = [u for u in settled['units'] if u['owner'] == 'player:1']
            self.assertEqual((unit['prototype'], unit['x'], unit['y'], unit['damage']), ('scout-patrol', 19, 67, 0))
            self.assertEqual(contract.city(settled)['resources'], {'minerals': 11, 'nutrients': 7 if guarded else 13})
        self.assertEqual(self.states[0][3]['terrain'], self.states[1][3]['terrain'])

    def test_guards_reject_out_of_order_casualties_false_facility_and_lost_opponent(self):
        points, fixture, trace = self.points[0], self.fixtures[0], self.traces[0]
        wrong_events = deepcopy(trace['events'])
        wrong_events[3], wrong_events[4] = wrong_events[4], wrong_events[3]
        with self.assertRaisesRegex(ProtocolError, 'native casualty and emergency Dome chronology'):
            contract.normalize(points, fixture, wrong_events)
        wrong_world = deepcopy(points)
        wrong_world[-1]['state']['ecology']['cities'][contract.CITY_ID]['facility_ids'] = [1]
        with self.assertRaisesRegex(ProtocolError, 'population, provisions or installed Dome'):
            contract.normalize(wrong_world, fixture, trace['events'])
        wrong_pair = deepcopy(self.rows)
        wrong_pair[1]['output']['checkpoints'][3]['state']['units'][1]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'outside the measured city effects'):
            contract.compare_cases(wrong_pair)


if __name__ == '__main__':
    unittest.main()
