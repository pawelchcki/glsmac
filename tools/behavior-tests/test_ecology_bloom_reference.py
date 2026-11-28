from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, ecology_bloom_contract as contract
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ecology-bloom.json'
ARID = DIRECTORY / 'observations/smacx-gog-2.0-ai-base-capture.json'


class EcologyBloomReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows = []
        self.fixtures = []
        self.points = []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            self.rows.append({'output': output})
            self.fixtures.append(case['input']['fixture'])
            self.points.append(output['checkpoints'])
        self.worlds = [{point['id']: point['state'] for point in points} for points in self.points]
        self.traces = [world['resolved']['ecology_trace'] for world in self.worlds]

    def test_two_original_worlds_share_the_same_entry_and_visibility_fixture(self):
        self.assertEqual(self.record['repeat'], 2)
        ref = self.record['reference']
        self.assertEqual(ref['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(ref['profile'], 'ecology-bloom-v1')
        self.assertEqual(ref['map_sha256'], read_json(ARID)['reference']['map_sha256'])
        self.assertRegex(ref['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], ecological_damage_input=200), self.fixtures[1])
        contract.compare_cases(self.rows)
        for points, trace, fixture in zip(self.points, self.traces, self.fixtures, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            for point in points:
                state = point['state']
                ecology = state['ecology']
                self.assertEqual({player['id'] for player in state['players']}, contract.ROSTER)
                self.assertEqual(len(state['units']), 7)
                self.assertEqual(ecology['cities'][contract.CITY]['facility_ids'], [1])
                self.assertEqual(ecology['terrain']['tile_count'], 1600)
                self.assertRegex(ecology['terrain']['census_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual([len(points) for points in self.points], [5, 8])

    def test_actual_turn_and_native_damage_counters_bracket_one_world_tile_change(self):
        safe, stressed = self.traces
        self.assertEqual(len(safe['events']), 10)
        self.assertEqual(len(stressed['events']), 10)
        self.assertEqual(safe['events'][:8], stressed['events'][:8])
        self.assertIsNone(safe['bloom_tile'])
        self.assertEqual(stressed['bloom_tile'], [20, 62])
        positive = stressed['events'][7:]
        self.assertEqual([(row['kind'], row['turn'], row['active']) for row in positive],
                         [('eco-entry', 2, 1), ('eco-input', 2, 1), ('eco-return', 2, 1)])
        self.assertEqual([(row['damage'], row['clean_minerals_modifier'], row['ecology_accumulator']) for row in positive],
                         [(0, 0, 0), (200, 0, 0), (200, 1, 266)])
        control = self.worlds[0]['resolved']['ecology']['terrain']
        terrain = self.worlds[1]['resolved']['ecology']['terrain']
        self.assertEqual(control['fungus_tiles'], [])
        self.assertEqual(terrain['fungus_tiles'], [[20, 62]])
        old, = terrain['changes_from_entry']
        self.assertEqual(old['before'][1:3], [20, 62])
        self.assertEqual(old['after'][6], 2)
        self.assertEqual(old['after'][9], 32)
        safe_change, = control['changes_from_entry']
        self.assertEqual(safe_change['before'], old['before'])
        self.assertEqual(safe_change['after'][9], 0)

    def test_original_interlude_warning_and_selected_terrain_have_measured_bounds(self):
        world = self.worlds[1]
        stages = [world[name]['ecology_presentation']['elements'] for name in
                  ('interlude-cover', 'interlude-story', 'fungus-warning', 'eco-return', 'resolved')]
        cover, story, warning, banner, resolved = stages
        self.assertEqual(cover['title']['bounds'], [471, 293, 549, 305])
        self.assertEqual(cover['date']['label'], '2102')
        self.assertEqual(cover['ok']['bounds'], [211, 482, 811, 502])
        self.assertEqual(story['story-text']['bounds'], [25, 194, 630, 569])
        self.assertEqual(warning['caption']['label'], 'OPERATIONS DIRECTOR')
        self.assertEqual(warning['message']['label'], contract.WARNING)
        self.assertEqual(warning['message']['bounds'], [389, 293, 629, 307])
        self.assertEqual(banner['map-warning']['bounds'], [413, 528, 610, 539])
        self.assertEqual(resolved['terrain']['label'], 'XENOFUNGUS')
        self.assertEqual(resolved['tile-coordinates']['label'], '(20,62)')
        for phase in contract.SCENES:
            self.assertEqual(world[phase]['ecology']['terrain']['fungus_tiles'], [[20, 62]])
            self.assertEqual(contract.city_and_owner(world[phase]),
                             {'damage': 200, 'clean_minerals_modifier': 1, 'ecology_accumulator': 266})
        self.assertEqual(set(self.worlds[0]['resolved']['ecology_presentation']['elements']), {'mission-year'})

    def test_guard_rejects_extra_terrain_damage_forged_counter_or_moved_control(self):
        points = deepcopy(self.points[1])
        events = self.traces[1]['events']
        points[-1]['state']['ecology']['terrain']['fungus_tiles'].append([19, 67])
        with self.assertRaisesRegex(ProtocolError, 'single observed world-tile'):
            contract.normalize(points, self.fixtures[1], events)
        changed = deepcopy(events)
        changed[-1]['ecology_accumulator'] -= 1
        with self.assertRaisesRegex(ProtocolError, 'counter disagreed'):
            contract.normalize(self.points[1], self.fixtures[1], changed)
        points = deepcopy(self.points[1])
        points[3]['state']['ecology_presentation']['elements']['ok']['bounds'] = [10, 15, 50, 90]
        with self.assertRaisesRegex(ProtocolError, 'click missed'):
            contract.normalize(points, self.fixtures[1], events)
        rows = deepcopy(self.rows)
        rows[1]['output']['checkpoints'][-1]['state']['research']['player:7']['accumulated'] += 1
        with self.assertRaisesRegex(ProtocolError, 'another all-player world field'):
            contract.compare_cases(rows)


if __name__ == '__main__':
    unittest.main()
