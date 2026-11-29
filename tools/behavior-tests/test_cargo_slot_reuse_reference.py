from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, cargo_slot_reuse_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-cargo-slot-reuse.json'


class CargoSlotReuseReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.fixtures, self.traces = [], [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = {row['id']: row['state'] for row in points}
            self.rows.append({'output': output})
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(points[-1]['state']['cargo_slot_reuse_trace'])

    def test_repeat_two_is_bound_to_the_original_scout_move_and_all_factions(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(metadata['prefix_record_sha256'], hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], declared_minerals=31), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [3, 7])
        prefix = validate_observations(read_json(contract.PREFIX_RECORD), read_json(contract.post.CASES))
        expected = prefix[contract.PREFIX_CASE]['checkpoints'][-1]['state']
        for points, fixture, trace in zip(self.points, self.fixtures, self.traces, strict=True):
            self.assertEqual(points[0]['state'], expected)
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            for point in points:
                state = point['state']
                self.assertEqual({row['id'] for row in state['players']}, contract.post.prior.bloom.ROSTER)
                self.assertEqual(len(state['bases']), 7)
                self.assertEqual(state['terrain']['tile_count'], 1600)
        contract.compare_cases(self.rows)

    def test_original_creates_slot_seven_after_stock_consumption(self):
        control, replacement = [trace['events'] for trace in self.traces]
        self.assertEqual([row['kind'] for row in control], ['base-production-entry', 'base-production-return'])
        self.assertEqual([row['minerals'] for row in control], [1, 2])
        self.assertEqual([row['kind'] for row in replacement],
                         ['base-production-entry', 'vehicle-create-entry', 'vehicle-create-return', 'base-production-return'])
        self.assertEqual([row['minerals'] for row in replacement], [31, 0, 0, 0])
        self.assertEqual([row['units'] for row in replacement], [7, 7, 8, 8])
        self.assertEqual(replacement[2]['slot'], 7)
        self.assertEqual(replacement[2]['gaian'], [contract.SCOUT, contract.SHIP_ACTOR])
        for row in control + replacement:
            self.assertEqual(row['gaian'][0]['transport_link'], 7)
            self.assertEqual(row['gaian'][0]['order'], 0)

    def test_original_board_command_changes_painted_cargo_and_preserves_raw_link(self):
        control, build = self.states
        boot = build['new-round']['cargo_slot_reuse_presentation']['elements']
        self.assertEqual(boot['production-notice']['bounds'], [294, 589, 471, 599])
        self.assertNotIn('production-notice', control['new-round']['cargo_slot_reuse_presentation']['elements'])
        empty, boarded = [build[name] for name in ('inspect-empty', 'board-scout')]
        for count, checkpoint in enumerate((empty, boarded)):
            native = checkpoint['cargo_native']
            self.assertEqual(native['selection'], [1, 7])
            self.assertEqual((native['actors'][0]['order'], native['actors'][0]['transport_link']), (count, 7))
            visible = checkpoint['cargo_slot_reuse_presentation']['elements']
            self.assertEqual(visible['cargo'], {'label': f'CARGO: {count}/2', 'bounds': [15, 712, 70, 723],
                                                'measurement': 'glyph-pixels'})
            self.assertEqual(visible['stack-focus']['bounds'], [209, 707, 274, 755])
        command, = [r for r in build['action-menu']['cargo_slot_reuse_presentation']['menu']
                    if r['id'] == 'command-board']
        self.assertEqual((command['label'], command['tone'], command['bounds']),
                         ('SENTRY/BOARD TRANSPORT', 'light', [140, 361, 418, 381]))

    def test_guard_rejects_early_cargo_and_reordered_allocation(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        wrong = deepcopy(points)
        inspected = next(r['state'] for r in wrong if r['id'] == 'inspect-empty')
        inspected['cargo_slot_reuse_presentation']['elements']['cargo']['label'] = 'CARGO: 1/2'
        with self.assertRaisesRegex(ProtocolError, 'cargo or original viewport'):
            contract.normalize(wrong, fixture, trace['events'])
        events = deepcopy(trace['events'])
        events[1], events[2] = events[2], events[1]
        with self.assertRaisesRegex(ProtocolError, 'production and allocation chronology'):
            contract.normalize(points, fixture, events)
        world = deepcopy(self.rows)
        state = next(r['state'] for r in world[1]['output']['checkpoints'] if r['id'] == 'new-round')
        state['units'][2]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'beyond the stock or ship'):
            contract.compare_cases(world)
