from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_joint_attack_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-joint-attack.json'


class HiveJointAttackReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}
        self.fixture = case['input']['fixture']

    def test_exact_repeat_uses_the_original_treaty_and_all_seven_factions(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['treaty_record_sha256'], sha256(contract.TREATY_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(len(self.points), 13)
        prior = read_json(contract.TREATY_RECORD)['observations'][0]['output']['trace'][2]['state']
        treaty = self.states['treaty-further-business']
        self.assertEqual(treaty['diplomacy'], prior['diplomacy'])
        self.assertEqual(treaty['research'], prior['research'])
        for state in self.states.values():
            self.assertEqual({row['id'] for row in state['players']}, contract.prefix.bloom.ROSTER)
            self.assertEqual(set(state['diplomacy']['relationships']), contract.prefix.bloom.ROSTER)
            self.assertEqual(contract.projection(state), contract.projection(treaty))

    def test_only_the_four_declared_words_change_before_original_acceptance(self):
        original = self.states['treaty-further-business']['diplomacy']['relationships']
        declared = self.states['third-party-readback']['diplomacy']['relationships']
        expected = deepcopy(original)
        for row in contract.RELATIONS:
            owner, peer = f"player:{row['from']}", row['to']
            self.assertEqual(original[owner]['status'][peer], 0)
            expected[owner]['status'][peer] = row['initial_status']
        self.assertEqual(declared, expected)
        for phase in ('target-list', 'research-price', 'transmit-selected'):
            self.assertEqual(self.states[phase]['diplomacy']['relationships'], declared)
            self.assertEqual(self.states[phase]['ecology_ownership'], {'native_mask': 2})

    def test_confirming_research_transmission_changes_technology_and_directed_vendetta(self):
        for phase in ('hive-accepts-request', 'joint-further-business', 'returned-to-map'):
            with self.subTest(phase=phase):
                state = self.states[phase]
                relationships = state['diplomacy']['relationships']
                self.assertEqual(contract.target_relations(relationships), [0x80000158, 0x80000118])
                self.assertTrue(all(word & 0x10 for word in contract.target_relations(relationships)))
                self.assertEqual([relationships['player:1']['status'][3], relationships['player:3']['status'][1]], [24, 24])
                self.assertEqual(relationships['player:2']['native_counter'][3], 50)
                self.assertEqual([relationships[f'player:{slot}']['energy'] for slot in (1, 2, 3)], [11, 10, 10])
                self.assertEqual(state['research']['player:1']['owned_tech_ids'], [6])
                self.assertEqual(state['research']['player:2']['owned_tech_ids'], [6, 43])
                self.assertEqual(state['ecology_ownership'], {'native_mask': 6})
        self.assertEqual(contract.normalize(self.points, self.fixture), self.states['returned-to-map']['hive_joint_attack'])

    def test_university_target_list_has_independent_native_ok_cancel_and_highlight(self):
        view = self.states['target-list']['attack_presentation']
        native, paint = view['native_geometry'], view['paint']
        self.assertEqual(native['native_list'], {'count': 1, 'selected': 0})
        row, = paint['choices']
        self.assertEqual((row['id'], row['bounds'], row['highlighted']), ('university', [211, 305, 808, 325], True))
        nodes = {row['id']: row for row in native['popup_widgets']}
        for role, bounds, registry_index in (
            ('ok', [211, 505, 509, 525], 1), ('cancel', [513, 505, 811, 525], 0),
        ):
            node = nodes[f'dialog-0/{role}']
            self.assertEqual(paint[role], bounds)
            self.assertEqual(node['viewport_bounds'], bounds)
            self.assertEqual(node['registry_index'], registry_index)
        selected = self.states['joint-selected']['attack_presentation']['paint']['choices'][-1]
        self.assertEqual((selected['id'], selected['bounds'], selected['highlighted']),
                         ('joint-attack', [211, 437, 808, 457], True))
        choices = self.states['joint-further-business']['attack_presentation']['paint']['choices']
        self.assertEqual(choices[2]['id'], 'battle-plans')
        self.assertEqual(self.states['returned-to-map']['attack_presentation']['paint']['commlink_button'],
                         [908, 533, 1014, 547])

    def test_guard_rejects_early_vendetta_and_fabricated_native_or_painted_changes(self):
        def edit(phase, update):
            points = deepcopy(self.points)
            state = next(point['state'] for point in points if point['id'] == phase)
            update(state)
            return contract.normalize(points, self.fixture)

        def set_early_vendetta(state):
            state['diplomacy']['relationships']['player:2']['status'][3] = 0x80000158

        def remove_unrelated_tile_knowledge(state):
            state['map_knowledge']['visible_tile_count_by_player'][6] = 20

        with self.assertRaisesRegex(ProtocolError, 'relationship fields'):
            edit('transmit-selected', set_early_vendetta)
        with self.assertRaisesRegex(ProtocolError, 'separate OK and Cancel'):
            edit('target-list', lambda state: state['attack_presentation']['paint'].update(cancel=[211, 505, 509, 525]))
        with self.assertRaisesRegex(ProtocolError, 'all-player world or map knowledge'):
            edit('returned-to-map', remove_unrelated_tile_knowledge)
