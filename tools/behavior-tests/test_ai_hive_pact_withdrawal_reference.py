from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_pact_withdrawal_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-pact-withdrawal.json'


class HivePactWithdrawalReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.fixture = case['input']['fixture']
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}
        previous = validate_observations(read_json(contract.CANCELLATION_RECORD), read_json(contract.cancel.CASES))
        self.unexposed = {point['id']: point['state'] for point in previous[contract.UNEXPOSED_CASE]['checkpoints']}

    def test_exact_repeat_starts_from_the_accepted_original_pact_and_notice(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(reference['cancellation_record_sha256'], sha256(contract.CANCELLATION_RECORD.read_bytes()).hexdigest())
        self.assertEqual(len(self.points), 9)
        self.assertEqual(self.fixture['placements'], {'origin': [1, 3], 'exposed': [18, 66]})
        for phase, recorded in self.unexposed.items():
            self.assertEqual(self.states[phase]['pact_presentation'], recorded['pact_presentation'])
            self.assertEqual(self.states[phase]['diplomacy'], recorded['diplomacy'])
        normalized = contract.normalize(self.points, self.fixture, self.unexposed)
        self.assertEqual(normalized, self.states['returned-to-map']['pact_withdrawal'])

    def test_treaty_precedes_the_same_native_scouts_return_during_notice(self):
        expected = (
            ('pact-further-business', [1, 3], 0x0100020F),
            ('exposed-scout-fixture', [18, 66], 0x0100020F),
            ('dissolve-selected', [18, 66], 0x0100020F),
            ('dissolved-reply', [18, 66], 0x0000020E),
            ('operations-notice', [1, 3], 0x0000020E),
            ('returned-to-map', [1, 3], 0x8800020E),
        )
        for phase, position, status in expected:
            with self.subTest(phase=phase):
                state = self.states[phase]
                native = state['withdrawal_locations']['units']
                self.assertEqual(len(native), 7)
                scout = native[1]
                self.assertEqual((scout['id'], scout['slot'], scout['owner_slot'], scout['position']),
                                 (contract.SUBJECT, 1, 2, position))
                self.assertEqual(scout['visibility_mask'], 0)
                self.assertEqual(contract.cancel.prefix.bilateral(state['diplomacy']['relationships']), [status] * 2)

    def test_vehicle_present_flags_move_while_both_territory_and_visibility_stay(self):
        for phase, capital_vehicle, gaian_vehicle, gaian_nibble in (
            ('pact-further-business', True, False, 0),
            ('exposed-scout-fixture', False, True, 2),
            ('dissolved-reply', False, True, 2),
            ('operations-notice', True, False, 2),
            ('returned-to-map', True, False, 2),
        ):
            with self.subTest(phase=phase):
                state = self.states[phase]
                locations = state['withdrawal_locations']
                source, target = [locations['tiles'][role] for role in ('origin', 'exposed')]
                self.assertEqual((source['address_offset_bytes'], target['address_offset_bytes']), (2640, 58476))
                self.assertEqual((source['territory_owner_slot'], target['territory_owner_slot']), (2, 1))
                self.assertEqual((source['visibility_mask'], target['visibility_mask']), (6, 6))
                self.assertEqual(bool(source['items'] & 2), capital_vehicle)
                self.assertEqual(bool(target['items'] & 2), gaian_vehicle)
                self.assertEqual(target['occupant_slot'], gaian_nibble)
                self.assertEqual(locations['other_tile_count'], 1598)

    def test_operations_notice_controls_and_all_other_world_data_remain_verified(self):
        baseline = self.states['pact-further-business']
        others = baseline['withdrawal_locations']['other_tiles_sha256']
        for state in self.states.values():
            self.assertEqual(contract.projection(state), contract.projection(baseline))
            self.assertEqual(contract.shared_knowledge(state), contract.shared_knowledge(baseline))
            census = state['withdrawal_locations']
            self.assertEqual(census['other_tiles_sha256'], others)
            self.assertEqual(census['units'][:1] + census['units'][2:],
                             baseline['withdrawal_locations']['units'][:1] + baseline['withdrawal_locations']['units'][2:])
        notice = self.states['operations-notice']['pact_presentation']
        self.assertEqual(notice['paint']['frames']['message-frame'], [205, 137, 819, 186])
        self.assertEqual(notice['paint']['ok'], [211, 505, 811, 525])
        native_widgets = {row['id']: row for row in notice['native_geometry']['popup_widgets']}
        self.assertEqual(native_widgets['dialog-0/ok']['viewport_bounds'], notice['paint']['ok'])

    def test_guard_rejects_an_early_relocation_or_invented_tile_cleanup(self):
        def normalize_after_edit(phase, mutate):
            points = deepcopy(self.points)
            state = next(point['state'] for point in points if point['id'] == phase)
            mutate(state['withdrawal_locations'])
            return contract.normalize(points, self.fixture, self.unexposed)

        with self.assertRaisesRegex(ProtocolError, 'unit or tile movement differed'):
            normalize_after_edit('dissolved-reply', lambda loc: loc['units'][1].update(position=[1, 3]))
        with self.assertRaisesRegex(ProtocolError, 'unit or tile movement differed'):
            normalize_after_edit('returned-to-map', lambda loc: loc['tiles']['exposed'].update(occupant_slot=0))
        with self.assertRaisesRegex(ProtocolError, 'unit or tile movement differed'):
            normalize_after_edit('returned-to-map', lambda loc: loc.update(other_tiles_sha256='0' * 64))
