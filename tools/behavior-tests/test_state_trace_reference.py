"""Integrity of genuine all-player evidence; never candidate agreement."""
import hashlib
from pathlib import Path
import unittest

import compare
from protocol import decode_json
from state_trace.schema import validate_reference_output

DIRECTORY = Path(__file__).parent / 'state_trace'
SUITES = ('natural-startup', 'natural-startup-economy-research')


class ReferenceTraceTests(unittest.TestCase):
    def test_all_player_identity_controls_are_frozen_without_full_parity_claim(self):
        directory = DIRECTORY / 'all-player-identity'
        manifest_path = directory / 'manifest-v1.json'
        self.assertEqual(hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                         'db2dede186561db7d37f4007e8a88eec22cb37af736c81636207de92e8498c88')
        manifest = decode_json(manifest_path.read_text())
        for relative, digest in manifest['files'].items():
            with self.subTest(path=relative):
                path = Path(relative)
                self.assertFalse(path.is_absolute())
                self.assertNotIn('..', path.parts)
                self.assertEqual(hashlib.sha256((directory / path).read_bytes()).hexdigest(), digest)
        suite = compare.read_json(directory / 'cases-v1.json')
        record = compare.read_json(directory / 'observations-v1.json')
        outputs = compare.validate_observations(record, suite)
        self.assertEqual(record['repeat'], 2)
        self.assertEqual(len(outputs), 2)
        for output in outputs.values():
            self.assertEqual(len(output['after_launch']['players']), 7)

    def test_bounded_setup_controls_are_frozen_outside_passing_totals(self):
        directory = DIRECTORY / 'setup-controls'
        manifest_path = directory / 'manifest-v1.json'
        self.assertEqual(hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                         'fb863b7120863b98fe7879a9fa71639f135da8f9ecba6ad30370a171cbff7abd')
        manifest = decode_json(manifest_path.read_text())
        self.assertEqual(manifest['status'], 'accepted-original-repeat2-bounded-setup-controls')
        self.assertIs(manifest['candidate_inspected_or_executed'], False)
        self.assertIs(manifest['passing_catalog'], False)
        self.assertEqual(manifest['original_only_adapters_included'], [])
        self.assertEqual(len(manifest['files']), 10)
        for relative, digest in manifest['files'].items():
            with self.subTest(path=relative):
                path = Path(relative)
                self.assertFalse(path.is_absolute())
                self.assertNotIn('..', path.parts)
                self.assertEqual(hashlib.sha256((directory / path).read_bytes()).hexdigest(), digest)
        count = 0
        for path in sorted((directory / 'cases').glob('*.json')):
            suite = compare.read_json(path)
            record = compare.read_json(directory / 'observations' / path.name)
            outputs = compare.validate_observations(record, suite)
            self.assertEqual(record['repeat'], 2)
            self.assertEqual(set(outputs), {case['id'] for case in suite['cases']})
            count += len(suite['cases'])
        self.assertEqual(count, manifest['case_count'])
        self.assertEqual(count, 8)

    def test_explicit_world_original_artifacts_and_plan_are_frozen(self):
        manifest_path = DIRECTORY / 'explicit-world-reference-manifest.json'
        self.assertEqual(hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                         '749b288db5253f929628cb2a010f742e11faca8d7df3f66e71420884a355df02')
        manifest = decode_json(manifest_path.read_text())
        self.assertEqual(manifest['status'], 'accepted-original-repeat2')
        self.assertIs(manifest['candidate_executed'], False)
        for relative, digest in manifest['files'].items():
            with self.subTest(path=relative):
                path = Path(relative)
                self.assertFalse(path.is_absolute())
                self.assertNotIn('..', path.parts)
                self.assertEqual(hashlib.sha256((DIRECTORY / path).read_bytes()).hexdigest(), digest)
        suite = compare.read_json(DIRECTORY / 'cases/explicit-seven-world-v2.json')
        record = compare.read_json(DIRECTORY / 'observations/smacx-gog-2.0-explicit-seven-world-v2-native-defaults.json')
        outputs = compare.validate_observations(record, suite)
        self.assertEqual(record['repeat'], 2)
        self.assertEqual(len(suite['cases']), 3)
        points = [point for case in suite['cases']
                  for point in validate_reference_output(outputs[case['id']], case['input'])]
        self.assertEqual(len(points), 7)
        for point in points:
            for domain in ('players', 'units', 'bases'):
                self.assertEqual(len(point['state'][domain]), 7)

    def test_frozen_manifest_and_original_artifact_hashes(self):
        manifest_path = DIRECTORY / 'reference-manifest.json'
        self.assertEqual(hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                         'd60ecb152b3291ae7711b0cc3b159bc5d99861cecaff42fcc05b03306f9db778')
        manifest = decode_json(manifest_path.read_text())
        self.assertEqual(manifest['status'], 'accepted-original-repeat2')
        self.assertIs(manifest['candidate_executed'], False)
        self.assertEqual(len(manifest['records']), 2)
        for relative, digest in manifest['files'].items():
            with self.subTest(path=relative):
                path = Path(relative)
                self.assertFalse(path.is_absolute())
                self.assertNotIn('..', path.parts)
                # Original adapters are opaque bytes here, never imported or executed.
                self.assertEqual(hashlib.sha256((DIRECTORY / path).read_bytes()).hexdigest(), digest)

    def test_all_player_records_bind_inputs_and_cover_every_checkpoint(self):
        for name in SUITES:
            with self.subTest(suite=name):
                suite = compare.read_json(DIRECTORY / 'cases' / (name + '.json'))
                record = compare.read_json(DIRECTORY / 'observations' / ('smacx-gog-2.0-' + name + '.json'))
                outputs = compare.validate_observations(record, suite)
                self.assertEqual(record['repeat'], 2)
                for case in suite['cases']:
                    points = validate_reference_output(outputs[case['id']], case['input'])
                    self.assertEqual([p['state']['turn'] for p in points], [1, 1, 2])
                    first = points[0]['state']
                    roster = {p['id'] for p in first['players']}
                    self.assertEqual(roster, {'player:' + str(i) for i in range(1, 8)})
                    for point in points:
                        state = point['state']
                        self.assertEqual({p['id'] for p in state['players']}, roster)
                        for domain in ('units', 'bases'):
                            self.assertEqual({e['owner'] for e in state[domain]}, roster)
                            self.assertEqual(len(state[domain]), 7)
                            self.assertEqual({e['id'] for e in state[domain]}, {e['id'] for e in first[domain]})
                        if name.endswith('economy-research'):
                            self.assertEqual(set(state['research']), roster)
                            for research in state['research'].values():
                                self.assertEqual(set(research), {'owned_tech_ids', 'target_id', 'accumulated'})
                                self.assertEqual(research['owned_tech_ids'], sorted(set(research['owned_tech_ids'])))
                                self.assertTrue(all(type(i) is int and 0 <= i < 89 for i in research['owned_tech_ids']))
                                self.assertIs(type(research['target_id']), int)
                                self.assertIs(type(research['accumulated']), int)
                            for base in state['bases']:
                                self.assertIs(type(base['resources']['minerals']), int)
                                self.assertEqual(set(base['jobs']), {'workers', 'doctors'})
                                self.assertEqual(sum(base['jobs'].values()), base['population'])
                                self.assertTrue(base['project'])
                    before = {u['id']: u for u in points[1]['state']['units']}
                    after = {u['id']: u for u in points[2]['state']['units']}
                    for identifier, unit in before.items():
                        moved = (unit['x'], unit['y']) != (after[identifier]['x'], after[identifier]['y'])
                        self.assertEqual(moved, unit['owner'] != 'player:1')


class AiOpeningReferenceTests(unittest.TestCase):
    def test_ai_opening_records_every_player_across_both_opponent_rounds(self):
        suite = compare.read_json(DIRECTORY / 'cases/ai-opening-turns.json')
        record_path = DIRECTORY / 'observations/smacx-gog-2.0-ai-opening-turns.json'
        self.assertEqual(hashlib.sha256(record_path.read_bytes()).hexdigest(),
                         'bd5f3cd24639d50067a612e0c3b2e919e1efcc8030d3dee4c8c23db3832aab4c')
        record = compare.read_json(record_path)
        observations = compare.validate_observations(record, suite)
        self.assertEqual(record['reference']['profile'], 'ai-opening-turns-v1')
        self.assertEqual(record['repeat'], 2)
        self.assertEqual(len(suite['cases']), 1)
        case, = suite['cases']
        points = validate_reference_output(observations[case['id']], case['input'])
        states = [point['state'] for point in points]
        self.assertEqual([state['turn'] for state in states], [1, 1, 2, 2, 3])
        roster = {f'player:{owner}' for owner in range(1, 8)}
        for point in points:
            with self.subTest(checkpoint=point['id']):
                state = point['state']
                self.assertEqual({player['id'] for player in state['players']}, roster)
                self.assertEqual([player['id'] for player in state['players'] if player['is_human']],
                                 ['player:1'])
                self.assertEqual(set(state['research']), roster)
                for domain in ('units', 'bases'):
                    self.assertEqual(len(state[domain]), len(roster))
                    self.assertEqual({entry['owner'] for entry in state[domain]}, roster)
                    self.assertEqual({entry['id'] for entry in state[domain]},
                                     {entry['id'] for entry in states[0][domain]})
                for base in state['bases']:
                    self.assertIs(type(base['project']['id']), int)
                    self.assertTrue(base['project']['name'])
                    self.assertEqual(sum(base['jobs'].values()), base['population'])
                    self.assertEqual(base['worked_tile_mask'] & 1, 1)
                for unit in state['units']:
                    self.assertIs(type(unit['order_code']), int)
                    self.assertIs(type(unit['movement_spent_thirds']), int)
                    self.assertIs(type(unit['damage']), int)

        def positions(state):
            return {unit['owner']: (unit['x'], unit['y']) for unit in state['units']}

        positions_by_checkpoint = list(map(positions, states))
        self.assertEqual(positions_by_checkpoint[0], positions_by_checkpoint[1])
        self.assertEqual(positions_by_checkpoint[2], positions_by_checkpoint[3])
        for before, after in ((1, 2), (3, 4)):
            moved = {owner for owner in roster if positions_by_checkpoint[before][owner]
                     != positions_by_checkpoint[after][owner]}
            self.assertEqual(moved, roster - {'player:1'})
        self.assertEqual([positions_by_checkpoint[i]['player:4'][0] for i in (2, 4)], [39, 0])
        projects = [{base['owner']: base['project'] for base in state['bases']} for state in states]
        self.assertEqual(projects[0], projects[1])
        self.assertEqual(projects[2], projects[3])
        self.assertEqual({owner for owner in roster if projects[3][owner] != projects[4][owner]},
                         {'player:4', 'player:5'})
        self.assertEqual({owner for owner, research in states[-1]['research'].items()
                          if research['target_id'] != -1 and research['accumulated'] > 0},
                         {'player:3', 'player:4', 'player:5', 'player:7'})


    def test_spartan_production_observes_one_birth_after_the_first_round(self):
        suite = compare.read_json(DIRECTORY / 'cases/ai-opening-production.json')
        record_path = DIRECTORY / 'observations/smacx-gog-2.0-ai-opening-production.json'
        self.assertEqual(hashlib.sha256(record_path.read_bytes()).hexdigest(),
                         'fff25cd0b9329ef7ee1c3b7dddd375a47c46fe360949cf32885c95dbd65535c5')
        record = compare.read_json(record_path)
        observations = compare.validate_observations(record, suite)
        self.assertEqual(record['reference']['profile'], 'ai-opening-production-v1')
        self.assertEqual(record['repeat'], 2)
        case, = suite['cases']
        points = validate_reference_output(observations[case['id']], case['input'])
        staged, held, advanced = [point['state'] for point in points]
        self.assertEqual([staged['turn'], held['turn'], advanced['turn']], [1, 1, 2])

        stock = compare.read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-opening-turns.json')
        stock_points = stock['observations'][0]['output']['checkpoints']
        stock = stock_points[0]['state']
        control = case['input']['fixture']['spartan_minerals']
        control_bases = [dict(base, resources={'minerals': control['after']})
                         if base['owner'] == 'player:5' else base for base in stock['bases']]
        self.assertEqual(staged, dict(stock, bases=control_bases))

        def by_id(state, domain):
            return {entry['id']: entry for entry in state[domain]}

        self.assertEqual(by_id(held, 'units').keys(), by_id(staged, 'units').keys())
        self.assertEqual(by_id(advanced, 'bases').keys(), by_id(staged, 'bases').keys())
        self.assertEqual(advanced['players'], staged['players'])
        self.assertEqual(advanced['research'].keys(), staged['research'].keys())
        initial_units = by_id(held, 'units')
        after_units = by_id(advanced, 'units')
        self.assertTrue(initial_units.keys() <= after_units.keys())
        for identifier in initial_units:
            for field in ('owner', 'prototype'):
                self.assertEqual(after_units[identifier][field], initial_units[identifier][field])
        birth, = [after_units[identifier] for identifier in after_units.keys() - initial_units.keys()]
        self.assertEqual((birth['owner'], birth['prototype']), ('player:5', 'scout-patrol'))
        spartan_base, = [base for base in advanced['bases'] if base['owner'] == 'player:5']
        self.assertEqual(birth['home_base'], spartan_base['id'])
        self.assertEqual((birth['x'], birth['y']), (34, 20))
        self.assertEqual((spartan_base['x'], spartan_base['y']), (32, 20))
        self.assertEqual(spartan_base['resources']['minerals'], 15)
        stock_spartan, = [base for base in stock_points[2]['state']['bases'] if base['owner'] == 'player:5']
        self.assertEqual(stock_spartan['resources']['minerals'], 6)
        self.assertEqual(spartan_base['project'], stock_spartan['project'])

    def test_ai_first_round_hardware_events_preserve_order_and_world_state(self):
        suite = compare.read_json(DIRECTORY / 'cases/ai-first-round-order.json')
        record_path = DIRECTORY / 'observations/smacx-gog-2.0-ai-first-round-order.json'
        self.assertEqual(hashlib.sha256(record_path.read_bytes()).hexdigest(),
                         'e2b3be30a73f765af846fe117f6f6ce5725509a3fd688ceb7741626573c2d886')
        record = compare.read_json(record_path)
        observations = compare.validate_observations(record, suite)
        self.assertEqual(record['reference']['profile'], 'ai-first-round-order-v1')
        self.assertEqual(record['repeat'], 2)
        case, = suite['cases']
        points = validate_reference_output(observations[case['id']], case['input'])
        held, advanced = [point['state'] for point in points]
        trace = advanced['turn_trace']

        stock = compare.read_json(DIRECTORY / 'observations/smacx-gog-2.0-ai-opening-turns.json')
        stock_points = stock['observations'][0]['output']['checkpoints']
        self.assertEqual(held, stock_points[1]['state'])
        self.assertEqual({key: state for key, state in advanced.items() if key != 'turn_trace'},
                         stock_points[2]['state'])

        writes = [event for event in trace['events'] if event['kind'] == 'position-write']
        self.assertEqual(len(writes), 16)
        self.assertTrue(all(event['active'] == 5 and event['turn'] == 1 for event in writes))
        placed = [(event['x'], event['y']) for event in writes if min(event['x'], event['y']) >= 0]
        self.assertEqual(placed, [(34, 20), (35, 19)])
        prior, = [unit for unit in held['units'] if unit['id'] == trace['watched_unit']]
        self.assertEqual((prior['owner'], prior['prototype']), ('player:5', 'scout-rover'))
        self.assertEqual((prior['x'], prior['y']), (32, 20))
        final, = [unit for unit in advanced['units'] if unit['id'] == trace['watched_unit']]
        self.assertEqual((final['x'], final['y']), placed[-1])

        # All 16 writes fall immediately after the Spartan turn entry and
        # before the next faction upkeep. Retain every phase call in order.
        events = trace['events']
        indices = [i for i, event in enumerate(events) if event['kind'] == 'position-write']
        self.assertEqual(indices, list(range(8, 24)))
        calls = [(event['kind'], event['turn'], event['active'], event.get('faction'))
                 for event in events if event['kind'] != 'position-write']
        expected = [(kind, 1, slot, slot) for slot in range(2, 8)
                    for kind in ('faction-upkeep', 'enemy-turn')]
        expected.extend([('turn-upkeep', 1, 7, None), ('faction-upkeep', 2, 0, 0),
                         ('enemy-turn', 2, 0, 0), ('faction-upkeep', 2, 1, 1)])
        self.assertEqual(calls, expected)

if __name__ == '__main__':
    unittest.main()
