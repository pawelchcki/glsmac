from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_pirate_naval_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-pirate-naval.json'
COAST = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-founding.json'


class AIPirateNavalReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.checkpoints = {point['id']: point['state'] for point in self.points}
        self.worlds = {turn: self.checkpoints[f'year-{2100 + turn}'] for turn in range(1, 5)}
        self.trace = self.worlds[4]['pirate_naval_trace']
        self.events = self.trace['events']
        self.tile_reads = {year: {tuple(row['xy']): row for row in self.trace['water_routes'][design]}
                           for year, design in ((3, 'unity_gunship'), (4, 'transport_foil'))}

    def test_two_repeats_use_the_same_coast_and_declare_the_roster_substitution(self):
        coast = read_json(COAST)
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-pirate-naval-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], coast['reference']['map_sha256'])
        for field in ('adapter_sha256', 'roster_input_sha256'):
            self.assertRegex(metadata[field], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['roster_substitution'], {'slot': 7, 'before': 'PEACE', 'after': 'PIRATES'})
        self.assertEqual(list(self.worlds), [1, 2, 3, 4])
        for state in self.worlds.values():
            self.assertEqual({p['id']: p['faction'] for p in state['players']},
                             {f'player:{i}': faction for i, faction in contract.FACTIONS.items()})
            self.assertEqual(set(state['research']), {p['id'] for p in state['players']})
            self.assertEqual({b['owner'] for b in state['bases']}, set(state['research']))
            self.assertEqual({u['owner'] for u in state['units']}, set(state['research']))

    def test_original_starting_sea_pod_and_gunship_precede_the_second_water_base(self):
        initial, after = self.worlds[1], self.worlds[2]
        self.assertEqual([(u['prototype'], u['native_slot'], u['x'], u['y']) for u in initial['units']
                          if u['owner'] == contract.PIRATES], [('sea-escape-pod', 6, 2, 76), ('unity-gunship', 7, 2, 76)])
        self.assertEqual([u['prototype'] for u in after['units'] if u['owner'] == contract.PIRATES], ['unity-gunship'])
        self.assertEqual([(row['xy'], row['altitude'], row['contour'], row['base_present'])
                          for row in after['pirate_sites']['bases']], [([2, 76], 2, 50, True), ([37, 75], 2, 50, True)])

    def test_original_ai_selects_and_builds_transport_with_the_capital_as_home(self):
        self.assertEqual((self.trace['owner'], self.trace['base'], self.trace['transport_slot']),
                         ('player:7', 'base:player:7:2:76:0', 8))
        choose = self.events[:4]
        self.assertEqual([row['kind'] for row in choose], list(contract.QUEUES))
        self.assertEqual([row['project_id'] for row in choose], [2, 2, 2, 3])
        self.assertEqual([row['selected'] for row in choose[1:3]], [3, 3])
        city = contract.city(self.worlds[3])
        self.assertEqual((city['project'], city['resources']['minerals']), ({'id': 3, 'name': 'transport-foil'}, 1))
        before = deepcopy(self.checkpoints['held-before-minerals'])
        contract.city(before)['resources']['minerals'] = self.fixture['transport_mineral_input']['after']
        self.assertEqual(before, self.checkpoints['after-mineral-input'])
        birth, returned = [row for row in self.events if row['kind'] in contract.BIRTH]
        self.assertEqual((birth['count'], birth['project_id'], birth['minerals']), (8, 3, 2))
        self.assertEqual((returned['count'], returned['home'], returned['slot'], returned['design']), (9, 6, 8, 3))
        self.assertEqual(contract.ship(self.worlds[4], 3)['home_base'], self.trace['base'])
        hull = self.worlds[4]['naval_designs']['3']
        self.assertEqual((hull['name'], hull['chassis_id'], hull['domain']), ('transport-foil', 3, 1))

    def test_water_gunship_motion_and_native_stationary_transport_actions(self):
        self.assertEqual(len(self.events), 50)
        gunship = [row for row in self.events if row['kind'] == 'unit-action-return' and row['turn'] == 2]
        self.assertEqual([(r['x'], r['y'], r['spent']) for r in gunship],
                         [(1, 75, 3), (1, 73, 6), (1, 71, 9), (0, 72, 12)])
        self.assertEqual([row['xy'] for row in self.trace['water_routes']['unity_gunship']],
                         [[2, 76], [1, 75], [1, 73], [1, 71], [0, 72]])
        self.assertEqual([row['xy'] for row in self.trace['water_routes']['transport_foil']], [[2, 76]])
        transport = self.events[-4:]
        self.assertEqual([(r['kind'], r['x'], r['y'], r['spent'], r['order']) for r in transport],
                         [('unit-action-entry', 2, 76, 0, 0), ('unit-action-return', 2, 76, 9, 2),
                          ('unit-action-entry', 2, 76, 9, 2), ('unit-action-return', 2, 76, 9, 24)])
        self.assertEqual({(row['altitude'], row['contour']) for r in self.trace['water_routes'].values() for row in r}, {(2, 50)})

    def test_guards_reject_corrupted_queue_birth_and_route(self):
        self.assertEqual(contract.normalize(self.events, self.points, self.tile_reads), self.trace)
        for index, field, value, message in ((2, 'selected', 2, 'chosen and queued'),
                                             (45, 'home', -1, 'birth disagreed'),
                                             (5, 'write', 'drop-x', 'lift and drop order'),
                                             (49, 'order', 0, 'stationary actions changed')):
            with self.subTest(field=field):
                bad = deepcopy(self.events)
                bad[index][field] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(bad, self.points, self.tile_reads)
        tiles = deepcopy(self.tile_reads)
        tiles[3][1, 75]['altitude'] = 3
        with self.assertRaisesRegex(ProtocolError, 'outside native water'):
            contract.normalize(self.events, self.points, tiles)


if __name__ == '__main__':
    unittest.main()
