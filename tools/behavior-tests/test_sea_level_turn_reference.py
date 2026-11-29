from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, sea_level_turn_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-sea-level-turn.json'


class SeaLevelTurnReferenceTests(unittest.TestCase):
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

    def test_repeat_pair_differs_in_one_initial_schedule_field(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(dict(self.fixtures[0], initial_progress=19), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [4, 5])
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']}, contract.bloom.ROSTER)
                self.assertEqual((len(state['bases']), len(state['units'])), (7, 7))
                self.assertEqual(state['terrain']['tile_count'], 1600)
        contract.compare_cases(self.rows)

    def test_scheduling_precedes_native_climate_return_and_actual_notice(self):
        control, raised = [trace['events'] for trace in self.traces]
        self.assertEqual([row['kind'] for row in control], ['schedule-check', 'progress-write'])
        self.assertEqual([row['kind'] for row in raised],
                         ['schedule-check', 'progress-write', 'climate-entry', 'climate-return', 'sea-rise-notice'])
        self.assertTrue(all((row['turn'], row['active_slot']) == (2, 7) for row in control + raised))
        self.assertEqual([row['climate']['progress'] for row in control], [18, 19])
        self.assertEqual([row['climate']['progress'] for row in raised], [19, 20, 0, 0, 0])
        self.assertEqual([row['climate']['sea_level'] for row in raised], [0, 0, 1, 1, 1])
        self.assertEqual(raised[2]['tiles'], [[96, 60]] * 3 + [[96, 64]])
        self.assertEqual(raised[3]['tiles'], [[72, 60]] * 3 + [[96, 64]])
        before, after = [state['settled-map'] for state in self.states]
        self.assertEqual(contract.differences(before, after), {tuple(tile) for tile in contract.LOWLAND})
        self.assertEqual([row[4:7] for row in before['lowland_tiles']['records']], [[60, 1, 2]] * 3 + [[64, 1, 2]])
        self.assertEqual([row[4:7] for row in after['lowland_tiles']['records']], [[60, 65, 2]] * 3 + [[64, 1, 2]])
        base = [next(city for city in state['bases'] if city['id'] == contract.CITY_ID) for state in (before, after)]
        self.assertEqual([city['worked_tile_mask'] for city in base], [1, 3])
        self.assertEqual([city['population'] for city in base], [1, 1])

    def test_notice_and_selected_lowland_huds_match_native_surface_locations(self):
        control, raised = self.states
        self.assertNotIn('sea-rise-warning', control)
        warning = raised['sea-rise-warning']['sea_level_presentation']['elements']
        self.assertEqual(warning['caption']['bounds'], [430, 266, 590, 276])
        self.assertEqual(warning['message']['bounds'], [389, 293, 670, 308])
        self.assertEqual(warning['ok']['bounds'], [182, 422, 840, 442])
        self.assertEqual(warning['illustration']['bounds'], [177, 287, 377, 406])
        land, water = [state['selected-lowland']['sea_level_presentation']['elements'] for state in (control, raised)]
        self.assertEqual(land['elevation']['label'], 'ELEV: 10M')
        self.assertEqual(land['endangered']['bounds'], [147, 639, 230, 648])
        self.assertEqual(water['terrain']['label'], 'OCEAN SHELF')
        self.assertEqual(water['depth']['label'], 'DEPTH: 37M')
        self.assertEqual(water['depth']['bounds'], [147, 639, 209, 650])
        for hud in (land, water):
            self.assertEqual(hud['tile-coordinates']['bounds'], [189, 681, 232, 692])
            self.assertEqual(hud['mission-year']['bounds'], [789, 729, 889, 738])

    def test_guard_rejects_native_reordering_and_a_forged_world_or_hud(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(trace['events'])
        events[2], events[3] = events[3], events[2]
        with self.assertRaisesRegex(ProtocolError, 'verified climate and notice call chronology'):
            contract.normalize(points, fixture, events)
        changed = deepcopy(points)
        changed[-1]['state']['picked_tile']['tile'] = [19, 67]
        with self.assertRaisesRegex(ProtocolError, 'settled location'):
            contract.normalize(changed, fixture, trace['events'])
        changed = deepcopy(self.rows)
        settled = next(point['state'] for point in changed[1]['output']['checkpoints'] if point['id'] == 'settled-map')
        settled['units'][0]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'outside the observed tiles and Gaian labor effect'):
            contract.compare_cases(changed)


if __name__ == '__main__':
    unittest.main()
