from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_battle_plans_contract as contract
from state_trace import ai_turn_order_win as executable
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-battle-plans.json'


class HiveBattlePlansReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        output = validate_observations(self.record, suite)[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}
        self.fixture = case['input']['fixture']
        old = read_json(contract.AGREEMENT_RECORD)['observations'][0]['output']['checkpoints'][-2]
        self.assertEqual(old['id'], 'joint-further-business')
        self.prior = old['state']

    def test_exact_repeat_binds_the_original_agreement_and_all_seven_factions(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['agreement_record_sha256'], sha256(contract.AGREEMENT_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(len(self.points), 10)
        self.assertEqual(self.fixture['third_party_relations'], contract.joint.RELATIONS)
        for state in self.states.values():
            self.assertEqual({row['id'] for row in state['players']}, contract.joint.prefix.bloom.ROSTER)
            self.assertEqual(set(state['diplomacy']['relationships']), contract.joint.prefix.bloom.ROSTER)
        self.assertEqual(contract.normalize(self.points, self.fixture, self.prior),
                         self.states['map-my2102']['battle_plans'])

    def test_actual_map_exchange_precedes_plan_deferral_and_preserves_treaty(self):
        baseline = self.states['joint-further-business']['map_knowledge']
        for phase in ('battle-plans-selected', 'map-exchange-offer', 'map-exchange-selected'):
            self.assertEqual(self.states[phase]['map_knowledge'], baseline)
        refused = self.states['maps-shared-plans-deferred']
        shared = refused['map_knowledge']
        self.assertEqual(shared['visible_tile_count_by_player'], [42, 42, 21, 21, 21, 21, 21])
        self.assertEqual(shared['traded_maps_masks_by_player'], [4, 6, 0, 0, 0, 0, 0])
        extra = contract.pact.check_map(baseline, shared)
        self.assertEqual([len(extra[side]) for side in ('gaia', 'hive')], [21, 21])
        for phase in ('return-further-business', 'map-my2101', 'turn-warning', 'turn-affirmative-selected'):
            self.assertEqual(self.states[phase]['map_knowledge'], shared)
        diplom = refused['diplomacy']['relationships']
        self.assertEqual(contract.joint.prefix.bilateral(diplom), [0x0100020E, 0x0100028E])
        self.assertFalse(any(word & 1 for word in contract.joint.prefix.bilateral(diplom)))
        paint = refused['plans_presentation']['paint']
        self.assertEqual(paint['choices'], [])
        self.assertEqual([point['label'] for point in paint['topics']], ['NOT PREPARED TO COORDINATE', 'PERHAPS'])

    def test_exchange_and_turn_warning_highlights_have_measured_controls(self):
        for phase, index in (('map-exchange-offer', 0), ('map-exchange-selected', 1)):
            view = self.states[phase]['plans_presentation']
            self.assertEqual(view['native_geometry']['native_list'], {'count': 2, 'selected': index})
            self.assertEqual([row['index'] for row in view['paint']['choices'] if row['highlighted']], [index])
            self.assertEqual(view['paint']['choices'][1]['bounds'], [211, 327, 808, 347])
        for phase, selection in (('turn-warning', 'cancel'), ('turn-affirmative-selected', 'yes')):
            view = self.states[phase]['plans_presentation']
            self.assertIsNone(view['native_geometry'])
            paint = view['paint']
            active = [identity for identity, row in paint['choices'].items() if row['selected']]
            self.assertEqual(active, [selection])
            self.assertEqual(paint['choices']['cancel']['bounds'], [272, 340, 749, 360])
            self.assertEqual(paint['choices']['yes']['bounds'], [272, 362, 749, 382])
            self.assertEqual(paint['ok']['bounds'], [272, 392, 749, 412])
            native = self.states[phase]['diplomacy']
            self.assertEqual((native['session'], native['modal']), (0, 1))
        for phase, year in contract.MAPS.items():
            paint = self.states[phase]['plans_presentation']['paint']
            self.assertEqual(paint['commlink_button'], [908, 533, 1014, 547])
            self.assertEqual(paint['turn_complete']['bounds'], [783, 572, 1016, 595])
            self.assertEqual(paint['calendar']['label'], f'MISSION YEAR {year}')

    def test_real_next_round_retains_vendetta_and_resolves_all_seven_original_actors(self):
        before, after = [self.states[phase] for phase in ('map-my2101', 'map-my2102')]
        self.assertEqual(after['turn'], 2)
        contract.after_round(before, after)
        old, new = [state['diplomacy']['relationships'] for state in (before, after)]
        self.assertEqual([old['player:2']['native_counter'][3], new['player:2']['native_counter'][3]], [50, 49])
        self.assertEqual(contract.joint.target_relations(new), [0x80000058, 0x80000018])
        units = {row['owner']: row for row in after['units']}
        self.assertEqual({owner: (row['x'], row['y'], row['order_code'], row['movement_spent_thirds'])
                          for owner, row in units.items()}, contract.ROUND_SCOUTS)
        self.assertTrue(all(row['damage'] == 0 for row in units.values()))
        self.assertEqual(after['map_knowledge']['visible_tile_count_by_player'], [42, 42, 21, 22, 25, 22, 22])

    def test_contract_rejects_early_maps_fictitious_target_or_changed_round_counter(self):
        for phase, domain, key, value, error in (
            ('map-exchange-selected', 'map_knowledge', 'visible_tile_count_by_player',
             [42, 42, 21, 21, 21, 21, 21], 'before-round state'),
            ('map-my2102', 'diplomacy', 'peer_slot', 2, 'first opposing round relationship fields'),
        ):
            points = deepcopy(self.points)
            state = next(point['state'] for point in points if point['id'] == phase)
            state[domain][key] = value
            with self.assertRaisesRegex(ProtocolError, error):
                contract.normalize(points, self.fixture, self.prior)

        points = deepcopy(self.points)
        deferred = next(point['state'] for point in points if point['id'] == 'maps-shared-plans-deferred')
        deferred['plans_presentation']['paint']['choices'] = [{'id': 'fabricated-target', 'label': 'UNIVERSITY'}]
        with self.assertRaisesRegex(ProtocolError, 'painted choices'):
            contract.normalize(points, self.fixture, self.prior)
