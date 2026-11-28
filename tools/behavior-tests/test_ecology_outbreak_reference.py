from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as guest, ecology_outbreak_contract as contract
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ecology-outbreak.json'
BLOOM = DIRECTORY / 'observations/smacx-gog-2.0-ecology-bloom.json'


class EcologyOutbreakReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.fixtures, self.points, self.worlds = [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            self.rows.append({'output': output})
            self.points.append(points)
            self.fixtures.append(case['input']['fixture'])
            self.worlds.append({p['id']: p['state'] for p in points})
        self.traces = [world['resolved']['outbreak_trace'] for world in self.worlds]

    def test_paired_repeat_shares_the_same_bloom_and_differs_only_in_declared_history(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['profile'], 'ecology-outbreak-v1')
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(reference['map_sha256'], read_json(BLOOM)['reference']['map_sha256'])
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], clean_minerals_input=6), self.fixtures[1])
        self.assertEqual([len(points) for points in self.points], [8, 10])
        contract.compare_cases(self.rows)
        for index, (points, fixture, trace) in enumerate(zip(self.points, self.fixtures, self.traces, strict=True)):
            events = trace['events']
            self.assertEqual(contract.normalize(points, fixture, events), trace)
            self.assertEqual(len(events), 14 if index else 10)
            self.assertEqual(events[-1]['clean_minerals_modifier'], 7 if index else 6)
            self.assertEqual(events[-1]['ecology_accumulator'], 266)
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']} - {contract.NEUTRAL}, contract.bloom.ROSTER)
                self.assertEqual(len(state['bases']), 7)
                self.assertEqual(state['ecology']['cities'][contract.bloom.CITY]['facility_ids'], [1])

    def test_nested_native_creation_returns_two_neutral_units_on_the_original_bloom_tile(self):
        base, result = [trace['events'] for trace in self.traces]
        self.assertEqual(result[:8], base[:8])
        self.assertEqual([event['kind'] for event in result[9:13]], ['wildlife-entry', 'wildlife-return'] * 2)
        self.assertEqual([event['unit_count'] for event in result[9:13]], [7, 8, 8, 9])
        self.assertEqual([(event['slot'], event['prototype_id'], event['morale'], event['damage'])
                          for event in result[9:13] if event['kind'] == 'wildlife-return'], [(7, 19, 1, 0), (8, 8, 1, 0)])
        self.assertEqual([(event['owner'], event['x'], event['y']) for event in result[9:13]], [(0, 20, 62)] * 4)
        for phase in ('eco-return', 'resolved'):
            state = self.worlds[1][phase]
            wildlife = [u for u in state['units'] if u['owner'] == contract.NEUTRAL]
            self.assertEqual([(u['prototype'], u['x'], u['y']) for u in wildlife], [('fungal-tower', 20, 62), ('mind-worms', 20, 62)])
            self.assertFalse(any(u['owner'] == contract.NEUTRAL for u in self.worlds[0][phase]['units']))
            changes = state['ecology']['terrain']['changes_from_entry']
            self.assertEqual([c['after'][1:3] for c in changes], contract.NATIVE_VISION)
            target = next(c['after'] for c in changes if c['after'][1:3] == contract.TARGET)
            self.assertEqual((target[6], target[8], target[9]), (3, 0, 34))

    def test_warning_and_first_interlude_agree_and_second_story_precedes_births(self):
        safe, born = self.worlds
        for phase in contract.COMMON_SCENES:
            self.assertEqual(safe[phase]['ecology_presentation'], born[phase]['ecology_presentation'])
        self.assertEqual(born['fungus-warning']['ecology_presentation']['elements']['message']['bounds'], [389, 293, 629, 307])
        self.assertEqual(born['first-story']['ecology_presentation']['elements']['story-text']['bounds'], [25, 194, 630, 569])
        self.assertEqual(born['second-story']['ecology_presentation']['elements']['story-text']['bounds'], [25, 184, 641, 576])
        for phase in contract.scenes(6):
            self.assertEqual(len(born[phase]['units']), 7)
            self.assertEqual(born[phase]['ecology']['terrain']['fungus_tiles'], [[20, 62]])
        for world in (safe, born):
            hud = world['resolved']['ecology_presentation']['elements']
            self.assertEqual((hud['terrain']['label'], hud['tile-coordinates']['label']), ('XENOFUNGUS', '(20,62)'))

    def test_guard_rejects_birth_with_wrong_slot_displaced_visibility_or_forged_story_control(self):
        fixture, points = self.fixtures[1], self.points[1]
        events = deepcopy(self.traces[1]['events'])
        events[10]['slot'] = 8
        with self.assertRaisesRegex(ProtocolError, 'live returned unit changed'):
            contract.normalize(points, fixture, events)
        world = deepcopy(points)
        world[-1]['state']['ecology']['terrain']['changes_from_entry'].pop()
        with self.assertRaisesRegex(ProtocolError, 'different terrain or visibility location'):
            contract.normalize(world, fixture, self.traces[1]['events'])
        world = deepcopy(points)
        story = next(point for point in world if point['id'] == 'second-story')
        story['state']['ecology_presentation']['elements']['story-text']['bounds'] = [1, 2, 89, 90]
        with self.assertRaisesRegex(ProtocolError, 'missed its measured control or story page'):
            contract.normalize(world, fixture, self.traces[1]['events'])


if __name__ == '__main__':
    unittest.main()
