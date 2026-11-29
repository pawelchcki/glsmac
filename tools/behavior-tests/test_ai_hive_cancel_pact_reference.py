from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_cancel_pact_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-cancel-pact.json'


class HiveCancelPactReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        accepted = validate_observations(self.record, suite)
        self.points, self.states, self.fixtures, self.outputs = {}, {}, {}, []
        for case in suite['cases']:
            output = accepted[case['id']]
            validate_reference_output(output, case['input'])
            fixture = case['input']['fixture']
            branch = fixture['answer']
            self.outputs.append({'output': output})
            self.points[branch] = output['checkpoints']
            self.states[branch] = {point['id']: point['state'] for point in self.points[branch]}
            self.fixtures[branch] = fixture

    def test_two_independent_captures_bind_the_original_shared_confirmation(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['pact_record_sha256'], sha256(contract.PACT_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual([len(self.points[branch]) for branch in ('retain', 'dissolve')], [6, 8])
        self.assertEqual(dict(self.fixtures['retain'], answer='dissolve'), self.fixtures['dissolve'])
        contract.compare_cases(self.outputs)
        prior = read_json(contract.PACT_RECORD)['observations'][0]['output']['checkpoints'][-2]
        self.assertEqual(prior['id'], 'pact-further-business')
        for branch in ('retain', 'dissolve'):
            self.assertEqual(self.states[branch]['pact-further-business'], prior['state'])
            self.assertEqual(contract.normalize(self.points[branch], self.fixtures[branch]),
                             self.states[branch]['returned-to-map']['cancel_pact'])

    def test_declining_retains_pact_and_only_confirmation_ends_it(self):
        retain, dissolve = [self.states[branch] for branch in ('retain', 'dissolve')]
        expected = (
            (retain, 'retained-reply', 0x0100020F, 1),
            (retain, 'returned-to-map', 0x8900020F, 1),
            (dissolve, 'dissolve-selected', 0x0100020F, 1),
            (dissolve, 'dissolved-reply', 0x0000020E, 1),
            (dissolve, 'operations-notice', 0x0000020E, 1),
            (dissolve, 'dissolved-further-business', 0x0000020E, 2),
            (dissolve, 'returned-to-map', 0x8800020E, 2),
        )
        for states, phase, word, patience in expected:
            with self.subTest(phase=phase, word=word):
                native = states[phase]['diplomacy']
                relationships = native['relationships']
                self.assertEqual(contract.prefix.bilateral(relationships), [word] * 2)
                self.assertEqual(relationships['player:2']['patience'][1], patience)
                self.assertEqual(relationships['player:2']['friction'][1], 2)
                self.assertEqual(native['session'], int(phase != 'returned-to-map'))

    def test_units_technology_capital_and_every_tile_mask_are_retained(self):
        for branch, states in self.states.items():
            baseline = states['pact-further-business']
            knowledge = baseline['map_knowledge']
            self.assertEqual(len(contract.pact.expand_masks(knowledge)), 1600)
            self.assertEqual(knowledge['visible_tile_count_by_player'], [42, 42, 21, 21, 21, 21, 21])
            self.assertEqual(knowledge['traded_maps_masks_by_player'], [4, 6, 0, 0, 0, 0, 0])
            for phase, state in states.items():
                with self.subTest(branch=branch, phase=phase):
                    self.assertEqual(state['map_knowledge'], knowledge)
                    self.assertEqual(contract.projection(state), contract.projection(baseline))
                    self.assertEqual({row['id'] for row in state['players']}, contract.prefix.bloom.ROSTER)
                    self.assertEqual(set(state['diplomacy']['relationships']), contract.prefix.bloom.ROSTER)
                    self.assertEqual(state['ecology_ownership'], {'native_mask': 6})

    def test_confirmation_highlights_and_operations_notice_have_measured_geometry(self):
        retain, dissolve = [self.states[branch] for branch in ('retain', 'dissolve')]
        for states, phase, selection in ((retain, 'cancellation-confirmation', 0), (dissolve, 'dissolve-selected', 1)):
            view = states[phase]['pact_presentation']
            self.assertEqual(view['native_geometry']['native_list'], {'count': 2, 'selected': selection})
            rows = view['paint']['choices']
            self.assertEqual([row['id'] for row in rows], ['retain-pact', 'dissolve-pact'])
            self.assertEqual([row['bounds'] for row in rows], [[211, 305, 808, 325], [211, 327, 808, 347]])
            self.assertEqual([row['index'] for row in rows if row['highlighted']], [selection])
        operations = dissolve['operations-notice']['pact_presentation']
        self.assertEqual(operations['paint']['title']['label'], 'OPERATIONS DIRECTOR')
        self.assertEqual(operations['paint']['frames']['message-frame'], [205, 137, 819, 186])
        self.assertEqual(operations['paint']['ok'], [211, 505, 811, 525])
        self.assertIsNone(operations['native_geometry']['native_list'])
        self.assertEqual(operations['paint']['choices'], [])
        for states, phase, choices in ((retain, 'retained-further-business', 4),
                                       (dissolve, 'dissolved-further-business', 3)):
            view = states[phase]['pact_presentation']
            self.assertEqual(len(view['paint']['choices']), choices)
            self.assertEqual('cancel-pact' in [row['id'] for row in view['paint']['choices']], choices == 4)
            self.assertEqual(states['returned-to-map']['pact_presentation']['paint']['commlink_button'],
                             [908, 533, 1014, 547])

    def test_guard_rejects_an_early_break_false_visibility_or_removed_unit(self):
        fixture = self.fixtures['dissolve']

        def change_at(points, identity):
            return next(point['state'] for point in points if point['id'] == identity)

        points = deepcopy(self.points['dissolve'])
        early = change_at(points, 'dissolve-selected')['diplomacy']['relationships']
        early['player:1']['status'][2] = 0x0000020E
        with self.assertRaisesRegex(ProtocolError, 'relationship fields'):
            contract.normalize(points, fixture)

        for mutation in ('tiles', 'unit'):
            points = deepcopy(self.points['dissolve'])
            result = change_at(points, 'returned-to-map')
            if mutation == 'tiles':
                result['map_knowledge']['visible_tile_count_by_player'][0] = 21
            else:
                result['units'].pop()
            with self.assertRaisesRegex(ProtocolError, 'all-player world or map knowledge'):
                contract.normalize(points, fixture)
