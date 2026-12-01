"""Asset-free checks for the observed original Hunter-Seeker Probe boundary."""

from copy import deepcopy
import hashlib
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_probe_hunter_seeker_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-probe-hunter-seeker.json'


class OriginalHunterSeekerProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        cls.fixture = case['input']['fixture']
        cls.record = read_json(REFERENCE)
        cls.trace = validate_observations(cls.record, suite)[case['id']]['checkpoints']
        cls.states = {p['id']: p['state'] for p in cls.trace}
        cls.result = cls.states['settled']['hunter_seeker_boundary']
        cls.events = cls.result['events']
        frozen = read_json(contract.GUARDED_RECORD)
        pair, = validate_observations(frozen, read_json(contract.guard.CASES)).values()
        cls.pair = pair['checkpoints']

    def test_repeated_protected_boundary_and_exact_comparison(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(hashlib.sha256(contract.GUARDED_RECORD.read_bytes()).hexdigest(), contract.GUARDED_SHA256)
        self.assertEqual(self.record['reference']['guarded_record_sha256'], contract.GUARDED_SHA256)
        self.assertEqual(contract.normalize(self.trace, self.fixture, self.events, self.pair), self.result)

    def test_actual_project_picker_and_installed_owner(self):
        picker = self.states['hunter-seeker-focused']['presentation']
        locations = self.states['gaia-focused']['presentation']
        self.assertEqual(picker['rows'][11]['bounds'], [201, 479, 801, 495])
        self.assertEqual(locations['rows'][2]['bounds'], [136, 336, 886, 352])
        self.assertEqual(self.states['gaia-focused']['projects']['installed'], [])
        self.assertEqual(self.states['project-installed']['projects']['installed'], [contract.COMPLETED])
        self.assertFalse(self.states['protected-held']['editor']['active'])
        self.assertEqual(self.states['settled']['projects']['installed'], [contract.COMPLETED])

    def test_incoming_channel_return_and_kept_technology(self):
        opened = self.states['incoming-call']['presentation']
        selected = self.states['close-channel-focused']['presentation']
        self.assertEqual((opened['channel'], opened['selected'], selected['selected']), (10, 0, 1))
        close = next(row for row in selected['elements'] if row['id'] == 'row-1')
        self.assertEqual(close['bounds'], [183, 436, 838, 456])
        self.assertEqual(self.result['destinations'], [[18, 68], [17, 67]])
        self.assertEqual(self.states['settled']['research']['player:2']['owned_tech_ids'], [43])
        self.assertEqual(self.pair[-1]['state']['research']['player:2']['owned_tech_ids'], [6, 43])

    def test_early_assignment_and_wrong_owner_are_rejected(self):
        for phase, owner in (('gaia-focused', 'player:1'), ('project-installed', 'player:2')):
            with self.subTest(phase=phase):
                trace = deepcopy(self.trace)
                state = next(p['state'] for p in trace if p['id'] == phase)
                state['projects']['installed'] = [dict(contract.COMPLETED, owner=owner)]
                with self.assertRaisesRegex(ProtocolError, 'independently assigned'):
                    contract.normalize(trace, self.fixture, self.events, self.pair)

    def test_rejects_hidden_probe_entry_or_grant(self):
        for event in ('probe-entry', 'centauri-ecology-ownership-write', 'vehicle-removal-entry'):
            with self.subTest(event=event):
                events = deepcopy(self.events)
                events[1]['kind'] = event
                with self.assertRaisesRegex(ProtocolError, 'entered Probe, ownership or removal'):
                    contract.normalize(self.trace, self.fixture, events, self.pair)

    def test_focusing_close_cannot_change_project_or_actor(self):
        trace = deepcopy(self.trace)
        focused = next(p['state'] for p in trace if p['id'] == 'close-channel-focused')
        focused['units'][2]['x'] = 17
        with self.assertRaisesRegex(ProtocolError, 'focusing|closing focus'):
            contract.normalize(trace, self.fixture, self.events, self.pair)


if __name__ == '__main__':
    unittest.main()
