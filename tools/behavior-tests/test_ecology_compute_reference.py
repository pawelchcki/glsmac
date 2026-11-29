from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, ecology_compute_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ecology-compute.json'


class EcologyComputeReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.points, self.states, self.fixtures, self.traces = [], [], [], []
        self.rows = []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = [point['state'] for point in points]
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(states[-1]['ecology_computation_trace'])
            self.rows.append({'output': output})

    def test_repeat_pair_differs_only_in_the_declared_facility(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(dict(self.fixtures[0], centauri_preserve_installed=True), self.fixtures[1])
        contract.compare_cases(self.rows)
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            self.assertEqual(len(trace['events']), 14)

    def test_original_mineral_routine_records_reduced_intermediate_and_the_same_zero_return(self):
        self.assertEqual([trace['intermediate_damage'] for trace in self.traces],
                         [[27, 27, 27, 39], [14, 14, 14, 20]])
        for trace in self.traces:
            rows = trace['events']
            stores = [row for row in rows if row['kind'] == 'mineral-damage-write']
            self.assertEqual([row['source'] for row in stores], contract.SOURCES)
            self.assertEqual([row['mineral_intake'] for row in stores], [17, 17, 17, 25])
            self.assertEqual([row['adjusted_mineral_intake'] for row in stores], [25, 25, 25, 37])
            self.assertTrue(all(row['damage'] == 0 and row['clean_minerals_modifier'] == 0
                                and row['ecology_accumulator'] == 0 for row in rows[-2:]))
            self.assertEqual(trace['settled_damage'], 0)

    def test_original_all_player_world_carries_locations_terrain_and_painted_damage_zero(self):
        for states in self.states:
            for index, state in enumerate(states):
                self.assertEqual({row['id'] for row in state['players']}, contract.bloom.ROSTER)
                self.assertEqual((len(state['bases']), len(state['units'])), (7, 7 if index < 2 else 8))
                self.assertEqual(state['ecology']['terrain']['fungus_tiles'], [])
                city = state['mineral_ecology_city']
                self.assertEqual(city['tiles'][0]['tile'], [19, 67])
                self.assertEqual(len({tuple(row['tile']) for row in city['tiles']}), 21)
                gaian_units = [(u['native_slot'], u['prototype'], u['x'], u['y']) for u in state['units']
                               if u['owner'] == contract.GAIANS]
                expected = [(0, 'scout-patrol', 19, 67)]
                if index >= 2:
                    expected.append((7, 'formers', 19, 67))
                self.assertEqual(gaian_units, expected)
            elements = states[-1]['ecology_presentation']['elements']
            self.assertEqual(elements['damage-caption']['label'], 'ECO-DAMAGE:')
            self.assertEqual(elements['damage-value']['label'], '0')
            self.assertEqual(elements['damage-caption']['bounds'], [183, 488, 257, 499])
            self.assertEqual(elements['damage-value']['bounds'], [264, 488, 271, 497])
            self.assertEqual(elements['mineral-caption']['bounds'], [351, 355, 409, 364])
            self.assertEqual(elements['damage-caption']['measurement'], 'glyph-pixels')

    def test_guard_rejects_erased_intermediate_or_supposed_final_positive_damage(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        altered = deepcopy(trace['events'])
        altered[10]['damage'] = 39
        with self.assertRaisesRegex(ProtocolError, 'intermediate mitigation'):
            contract.normalize(points, fixture, altered)
        altered = deepcopy(trace['events'])
        altered[-2]['damage'] = 20
        with self.assertRaisesRegex(ProtocolError, 'did not consume the actual calculated'):
            contract.normalize(points, fixture, altered)
        world = deepcopy(self.rows)
        world[1]['output']['checkpoints'][2]['state']['units'][-1]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'paired mitigation worlds mismatch'):
            contract.compare_cases(world)


if __name__ == '__main__':
    unittest.main()
