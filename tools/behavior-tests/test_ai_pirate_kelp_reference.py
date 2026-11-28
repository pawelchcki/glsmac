from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_pirate_kelp_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-pirate-kelp.json'
NAVAL = DIRECTORY / 'observations/smacx-gog-2.0-ai-pirate-naval.json'


class AIPirateKelpReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.states = {point['state']['turn']: point['state'] for point in self.points}
        self.trace = self.states[5]['pirate_kelp_work']
        self.events = self.trace['events']

    def test_two_repeats_bind_the_coastal_map_roster_and_declared_sea_former(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        prior = read_json(NAVAL)['reference']
        self.assertEqual(metadata['profile'], 'ai-pirate-kelp-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        for key in ('map_sha256', 'roster_input_sha256'):
            self.assertEqual(metadata[key], prior[key])
        for key in ('adapter_sha256', 'pirates_bonus_sha256'):
            self.assertRegex(metadata[key], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['source_bonus'], {'faction': 'PIRATES', 'starting_unit_id': 4, 'technology': 'Ecology'})
        self.assertEqual(self.states[1]['research']['player:7']['owned_tech_ids'], [5, 6, 36])
        self.assertEqual(list(self.states), list(range(1, 6)))
        for state in self.states.values():
            self.assertEqual({p['id']: p['faction'] for p in state['players']},
                             {f'player:{i}': name for i, name in contract.naval.FACTIONS.items()})
            owners = {p['id'] for p in state['players']}
            self.assertEqual(set(state['research']), owners)
            self.assertEqual({b['owner'] for b in state['bases']}, owners)
            self.assertEqual({u['owner'] for u in state['units']}, owners)

    def test_original_sea_former_sails_and_chooses_kelp_on_the_same_round(self):
        self.assertEqual(len(self.events), 33)
        self.assertEqual(self.trace['hull']['domain'], 1)
        self.assertEqual((self.trace['hull']['chassis_id'], self.trace['hull']['name']), (3, 'sea-formers'))
        self.assertEqual(self.events[0]['tile'], [2, 76])
        self.assertEqual((self.events[1]['kind'], self.events[1]['order_code']), ('navigation-order-write', 24))
        self.assertEqual((self.events[4]['kind'], self.events[4]['tile'], self.events[4]['movement_spent_thirds']),
                         ('unit-action-return', [2, 78], 3))
        assign = self.events[8]
        self.assertEqual((assign['kind'], assign['tile'], assign['turn'], assign['order_code']), ('ai-assignment', [2, 78], 1, 4))
        self.assertEqual(self.trace['action'], {'id': 0, 'land_name': 'Farm', 'sea_name': 'Kelp Farm', 'item_bit': 0x8000})
        self.assertEqual([tuple((contract.actor(state)[key] for key in ('x', 'y'))) for state in self.states.values()],
                         [(2, 76)] + [(2, 78)] * 4)

    def test_four_original_actions_install_only_the_kelp_bit_at_sea(self):
        returns = [event for event in self.events if event['kind'] == 'terraform-return']
        self.assertEqual([(r['turn'], r['result'], r['work_counter'], r['tile_items']) for r in returns],
                         [(1, 0, 2, 0x101002), (2, 0, 4, 0x101002), (3, 0, 6, 0x101002), (4, 1, 0, 0x109002)])
        self.assertEqual([r['movement_spent_thirds'] for r in returns], [12] * 4)
        tiles = [self.states[t]['sea_former_tiles']['work'] for t in (4, 5)]
        self.assertEqual(tiles[0]['items'] ^ tiles[1]['items'], 0x8000)
        for tile in tiles:
            self.assertEqual((tile['xy'], tile['altitude'], tile['contour'], tile['territory_owner']), ([2, 78], 2, 50, 7))
        self.assertEqual((contract.actor(self.states[5])['order_code'], contract.actor(self.states[5])['work_counter']), (0, 0))

    def raw_rows(self):
        rows = []
        projection = {'order': 'order_code', 'work': 'work_counter', 'spent': 'movement_spent_thirds', 'items': 'tile_items'}
        for event in self.events:
            row = dict(kind=event['kind'], turn=event['turn'], active=7, owner=7, slot=6, home=-1, design=4,
                       x=event['tile'][0], y=event['tile'][1])
            row.update({field: event[name] for field, name in projection.items()})
            row.update({field: event[field] for field in ('action', 'mode', 'result') if field in event})
            rows.append(row)
        return rows

    def test_rejects_wrong_sea_owner_arrival_action_or_added_tile_bit(self):
        rows = self.raw_rows()
        self.assertEqual(contract.normalize(rows, self.points, self.trace['action'], self.trace['hull']), self.trace)
        for index, key, value, message in ((0, 'owner', 2, 'exact owned Sea Former'),
                                          (3, 'y', 76, 'departure, arrival'),
                                          (10, 'action', 5, 'verified water assignment'),
                                          (-2, 'items', 0x109042, 'completion bit')):
            with self.subTest(key=key):
                corrupted = deepcopy(rows)
                corrupted[index][key] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(corrupted, self.points, self.trace['action'], self.trace['hull'])


if __name__ == '__main__':
    unittest.main()
