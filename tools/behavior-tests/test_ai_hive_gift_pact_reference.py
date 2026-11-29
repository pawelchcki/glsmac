from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_gift_pact_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-gift-pact.json'


class HiveGiftPactReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.fixture = case['input']['fixture']
        self.states = {point['id']: point['state'] for point in self.points}

    def test_exact_repeat_uses_verified_original_treaty_and_all_seven_factions(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        accepted = contract.prefix.ACCEPTANCE_RECORD
        self.assertEqual(reference['treaty_record_sha256'], sha256(accepted.read_bytes()).hexdigest())
        known = read_json(accepted)['observations'][0]['output']['trace'][2]['state']
        treaty = self.states['treaty-further-business']
        self.assertEqual(treaty['diplomacy'], known['diplomacy'])
        self.assertEqual(treaty['research'], known['research'])
        self.assertEqual(len(self.points), 19)
        self.assertEqual(set(self.fixture), {'kind', 'profile', 'width', 'height', 'terrain', 'faction', 'difficulty',
                                             'reference_rng_seed', 'contact_words', 'offer'})
        for state in self.states.values():
            self.assertEqual({row['id'] for row in state['players']}, contract.prefix.bloom.ROSTER)
            self.assertEqual(set(state['diplomacy']['relationships']), contract.prefix.bloom.ROSTER)
            self.assertEqual(contract.physical(state), contract.physical(treaty))
            self.assertEqual(contract.gift.credits(state['diplomacy']['relationships']), [11, 10])

    def test_technology_pact_and_map_sharing_first_appear_at_distinct_actions(self):
        expected = (
            ('all-research-selected', 2, 7, 0, 0x0100020E, [21, 21]),
            ('gift-received', 6, 2, 0, 0x0100020E, [21, 21]),
            ('goodwill-selected', 6, 2, 0, 0x0100020E, [21, 21]),
            ('pact-accepted', 6, 2, 0, 0x0100020F, [21, 21]),
            ('map-upload-notice', 6, 2, 0, 0x0100020F, [42, 42]),
            ('pact-summary-notice', 6, 2, 0, 0x0100020F, [42, 42]),
            ('pact-further-business', 6, 2, 1, 0x0100020F, [42, 42]),
            ('returned-to-map', 6, 2, 1, 0x8900020F, [42, 42]),
        )
        for phase, tech, friction, patience, status, shared in expected:
            with self.subTest(phase=phase):
                state = self.states[phase]
                rows = state['diplomacy']['relationships']
                self.assertEqual(state['ecology_ownership']['native_mask'], tech)
                self.assertEqual(state['research']['player:1']['owned_tech_ids'], [6])
                self.assertEqual(state['research']['player:2']['owned_tech_ids'], [6, 43] if tech == 6 else [43])
                self.assertEqual(rows['player:2']['friction'][1], friction)
                self.assertEqual(rows['player:2']['patience'][1], patience)
                self.assertEqual(contract.prefix.bilateral(rows), [status] * 2)
                self.assertEqual(state['map_knowledge']['visible_tile_count_by_player'], [*shared, *([21] * 5)])

    def test_both_directions_gain_exactly_21_native_tiles_and_know_partner_capital(self):
        census = self.states['map-upload-notice']['map_knowledge']
        later = self.states['returned-to-map']
        self.assertEqual(census, later['map_knowledge'])
        self.assertEqual(census['traded_maps_masks_by_player'], [4, 6, 0, 0, 0, 0, 0])
        masks = contract.expand_masks(census)
        self.assertEqual(len(masks), 1600)
        self.assertEqual(masks.count(6), 42)
        summary = contract.normalize(self.points, self.fixture)
        self.assertEqual(summary, later['gift_pact'])
        self.assertEqual(list(map(len, summary['shared_tiles'].values())), [21, 21])
        self.assertIn([1, 3], summary['shared_tiles']['gaia'])
        self.assertIn([19, 67], summary['shared_tiles']['hive'])
        for base in census['base_visibility'][:2]:
            self.assertEqual(base['mask'], 6)
            self.assertEqual(base['reported_population_bytes'][1:3], [1, 1])

    def test_original_choices_acknowledgments_and_pact_summary_have_measured_bounds(self):
        choices = (
            ('all-research-selected', 'all-research', [211, 349, 808, 369]),
            ('goodwill-selected', 'offer-goodwill', [211, 327, 808, 347]),
        )
        for phase, identity, bounds in choices:
            view = self.states[phase]['pact_presentation']
            selected, = [row for row in view['paint']['choices'] if row['highlighted']]
            self.assertEqual((selected['id'], selected['bounds']), (identity, bounds))
            self.assertEqual(view['native_geometry']['native_list']['selected'], selected['index'])
        pact = self.states['pact-accepted']['pact_presentation']
        self.assertEqual(pact['paint']['status'], {'label': 'DIPLOMATIC STATUS: PACT', 'bounds': [343, 609, 499, 618]})
        summary = self.states['pact-summary-notice']['pact_presentation']
        self.assertEqual(summary['paint']['ok'], [211, 434, 811, 454])
        self.assertEqual(summary['paint']['message_frame'], [205, 319, 819, 428])
        self.assertEqual(summary['native_geometry']['focused_widget']['id'], 'world-map-control')
        visible = [node['id'] for node in summary['native_geometry']['popup_widgets'] if node['subtree_visible']]
        self.assertEqual(visible, ['diplomacy-popup'])
        further = self.states['pact-further-business']['pact_presentation']['paint']['choices']
        self.assertEqual(further[2]['id'], 'cancel-pact')
        self.assertEqual(further[2]['bounds'], [211, 349, 808, 369])
        self.assertEqual(self.states['returned-to-map']['pact_presentation']['paint']['commlink_button'], [908, 533, 1014, 547])

    def test_guard_rejects_premature_share_unrelated_tile_change_or_wrong_native_ownership(self):
        def state_for(points, identity):
            return next(point['state'] for point in points if point['id'] == identity)

        wrong = deepcopy(self.points)
        state_for(wrong, 'pact-accepted')['map_knowledge'] = self.states['map-upload-notice']['map_knowledge']
        with self.assertRaisesRegex(ProtocolError, 'map sharing or native technology'):
            contract.normalize(wrong, self.fixture)

        wrong = deepcopy(self.points)
        state_for(wrong, 'gift-received')['ecology_ownership']['native_mask'] = 2
        with self.assertRaisesRegex(ProtocolError, 'map sharing or native technology'):
            contract.normalize(wrong, self.fixture)

        wrong = deepcopy(self.points)
        groups = state_for(wrong, 'map-upload-notice')['map_knowledge']['nonzero_tile_masks']
        groups[-1]['indices'].pop()
        with self.assertRaisesRegex(ProtocolError, 'tile or base-knowledge census'):
            contract.normalize(wrong, self.fixture)

        wrong = deepcopy(self.points)
        native = state_for(wrong, 'returned-to-map')['diplomacy']['relationships']
        native['player:7']['status'][4] ^= 1
        with self.assertRaisesRegex(ProtocolError, 'directed status or relationship'):
            contract.normalize(wrong, self.fixture)
