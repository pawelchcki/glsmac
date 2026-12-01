"""Asset-free checks for the original matched Scout-held Probe route."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_probe_guard_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-probe-guard.json'


class OriginalHiveProbeGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guarded_suite = read_json(contract.CASES)
        case, = guarded_suite['cases']
        cls.fixture = case['input']['fixture']
        cls.record = read_json(REFERENCE)
        cls.points = validate_observations(cls.record, guarded_suite)[case['id']]['checkpoints']
        cls.result = cls.points[-1]['state']['guarded_probe_comparison']
        cls.events = cls.result['events']
        unguarded_suite = read_json(contract.prior.CASES)
        frozen = read_json(contract.UNGUARDED_RECORD)
        unguarded, = validate_observations(frozen, unguarded_suite).values()
        cls.reference = unguarded['checkpoints']

    def test_repeat_and_frozen_comparison_provenance(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(self.record['reference']['unguarded_record_sha256'], contract.UNGUARDED_SHA256)
        self.assertEqual(hashlib.sha256(contract.UNGUARDED_RECORD.read_bytes()).hexdigest(), contract.UNGUARDED_SHA256)
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events, self.reference), self.result)

    def test_scout_stays_put_and_original_notice_and_tech_still_match(self):
        for guarded, unguarded in zip(self.points, self.reference, strict=True):
            a, b = guarded['state'], unguarded['state']
            scout = next(row for row in a['units'] if row['native_slot'] == 0)
            self.assertEqual((scout['x'], scout['y'], scout['order_code']), (19, 67, 2))
            self.assertEqual(a['presentation'], b['presentation'])
            self.assertEqual((a['research'], a['diplomacy'], a['bases']), (b['research'], b['diplomacy'], b['bases']))
        shown, final = (self.points[index]['state'] for index in (2, 3))
        self.assertEqual(shown['probe_native']['centauri_ecology_owner_mask'], 2)
        self.assertEqual(final['probe_native']['centauri_ecology_owner_mask'], 6)
        self.assertEqual(final['research']['player:2']['owned_tech_ids'], [6, 43])
        self.assertEqual(self.result['probe_final_tile'], [1, 3])

    def test_only_unguarded_has_the_separate_scout_target_entry(self):
        prior = self.reference[-1]['state']['ai_probe_theft']['events']
        self.assertEqual(len(self.events), 14)
        self.assertEqual(self.events, prior[1:])
        self.assertEqual(self.result['absent_unguarded_scout_targeted_entry']['target_vehicle_slot'], 0)
        base_call = self.events[self.result['capital_call_index']]
        self.assertEqual((base_call['kind'], base_call['target_vehicle_slot'], base_call['base_slot']),
                         ('probe-entry', -1, 0))
        self.assertEqual(self.events[self.result['ownership_write_index']]['centauri_ecology_owner_mask'], 6)
        with self.assertRaisesRegex(ProtocolError, 'absent initial Scout-target entry'):
            contract.normalize(self.points, self.fixture, prior, self.reference)

    def test_scene_and_unrelated_actor_differences_are_guarded(self):
        for mutation in ('ui', 'actor'):
            with self.subTest(mutation=mutation):
                points = deepcopy(self.points)
                state = points[2]['state']
                if mutation == 'ui':
                    state['presentation']['ok']['bounds'][0] += 1
                else:
                    state['units'][1]['order_code'] = 24
                with self.assertRaisesRegex(ProtocolError, 'non-matching actor, UI, research or diplomacy'):
                    contract.normalize(points, self.fixture, self.events, self.reference)

    def test_scout_step_explains_one_extra_seen_tile(self):
        for point in self.points:
            state = point['state']
            sight = state['scout_visibility_comparison']
            self.assertEqual(sight['guarded_extra_sight_cell'][1:3], [23, 67])
            self.assertEqual((sight['guarded_extra_sight_cell'][6], sight['moved_extra_sight_mask']), (0, 2))
            self.assertTrue(sight['normalized_grid_matches_moved_reference'])
        points = deepcopy(self.points)
        points[0]['state']['sight']['anchors']['gaia'][9] &= ~2
        with self.assertRaisesRegex(ProtocolError, 'unspecified terrain or visibility'):
            contract.normalize(points, self.fixture, self.events, self.reference)


if __name__ == '__main__':
    unittest.main()
