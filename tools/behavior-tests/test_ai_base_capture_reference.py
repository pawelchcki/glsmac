from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_base_capture_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-base-capture.json'
ARID = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-attack.json'


class AIBaseCaptureReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        output = outputs[case['id']]
        validate_reference_output(output, case['input'])
        self.fixture = case['input']['fixture']
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}
        self.trace = self.points[-1]['state']['capture_trace']
        self.events = self.trace['capture_events']

    def test_original_runs_twice_with_unchanged_roster_and_declared_layout_only(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['profile'], 'ai-base-capture-v1')
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(reference['map_sha256'], read_json(ARID)['reference']['map_sha256'])
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(list(self.states), contract.LABELS)
        self.assertEqual([state['turn'] for state in self.states.values()], [1, 1, 1, 1, 1, 2, 3])
        for state in self.states.values():
            self.assertEqual({p['id'] for p in state['players'] if p['alive']}, contract.ROSTER)
            self.assertEqual(set(state['research']), contract.ROSTER)
            self.assertEqual(len(state['capture_context']['relations']), 56)
            self.assertEqual(state['capture_context']['rules_bits'] & 1, 0)
        self.assertEqual(contract.normalize(self.points, self.fixture, self.events), self.trace)

    def test_native_capture_bracket_preserves_city_slot_and_changes_live_city_economy(self):
        self.assertEqual(len(self.events), 16)
        entered, returned = self.events[1:3]
        self.assertEqual([row['kind'] for row in (entered, returned)], ['capture-entry', 'capture-return'])
        self.assertEqual([(row['slot'], row['owner'], row['option'], row['active']) for row in (entered, returned)],
                         [(2, 2, 0, 2)] * 2)
        for row in (entered, returned):
            self.assertEqual((row['city']['x'], row['city']['y']), (12, 8))
            self.assertEqual((row['actor']['x'], row['actor']['y'], row['actor']['owner']), (12, 8, 2))
        before, after = entered['city'], returned['city']
        self.assertEqual((before['owner'], before['population'], before['facility_ids'], before['minerals']), (3, 2, [1, 8], 5))
        self.assertEqual((after['owner'], after['population'], after['facility_ids'], after['minerals']), (2, 1, [8], 0))
        self.assertEqual((after['former_owner'], after['assimilation_turns']), (3, 50))
        self.assertEqual(entered['treasury'], [11, 9, 10, 110, 10, 10, 10])
        self.assertEqual(returned['treasury'], [11, 29, 10, 110, 10, 10, 10])
        self.assertEqual((entered['relations'][1][3], entered['relations'][2][2]), (2147516696, 2147516696))
        self.assertEqual((returned['relations'][1][3], returned['relations'][2][2]), (16, 8240))
        for name in ('year-2102', 'year-2103'):
            state = self.states[name]
            self.assertEqual(contract.city_at_target(state)['name'], 'University Base')
            self.assertEqual(contract.city_at_target(state)['owner'], contract.HIVE)
        later = self.states['year-2103']
        self.assertEqual(later['capture_context']['city_fields']['2'], {'former_owner': 3, 'assimilation_turns': 49})
        self.assertEqual(contract.city_at_target(later)['project']['id'], 0)

    def test_original_restart_notice_captures_visible_positions_and_replacement_forces(self):
        notice = self.states['university-restart']
        elements = notice['restart_dialog']['elements']
        self.assertEqual(elements['caption']['bounds'], [454, 266, 569, 276])
        self.assertEqual(elements['illustration']['bounds'], [177, 287, 377, 407])
        self.assertEqual(elements['report-line-2']['label'], 'STAFF HAVE ESCAPED IN A COLONY POD.')
        self.assertEqual(elements['ok'], {'bounds': [182, 422, 840, 442], 'label': 'OK', 'measurement': 'painted-control'})
        replacement = [unit for unit in notice['units'] if unit['owner'] == contract.UNIVERSITY]
        self.assertCountEqual([unit['prototype_id'] for unit in replacement], [0, 1, 0, 2])
        self.assertEqual({(unit['x'], unit['y']) for unit in replacement}, {(32, 62)})
        site = next(tile for tile in notice['capture_context']['tiles'] if (tile['x'], tile['y']) == (32, 62))
        self.assertEqual((site['occupant'], site['items'] & 2), (3, 2))
        latest = self.states['year-2103']
        self.assertNotIn(contract.UNIVERSITY, {city['owner'] for city in latest['bases']})
        self.assertEqual({(unit['x'], unit['y']) for unit in latest['units'] if unit['owner'] == contract.UNIVERSITY},
                         {(32, 58), (32, 60), (28, 62), (35, 61)})

    def test_guard_rejects_spurious_staging_divergent_treasury_and_moved_notice(self):
        staged = deepcopy(self.points)
        staged[1]['state']['research']['player:4']['accumulated'] += 1
        with self.assertRaisesRegex(ProtocolError, 'changed outside the declared'):
            contract.normalize(staged, self.fixture, self.events)
        events = deepcopy(self.events)
        events[2]['treasury'][1] += 3
        with self.assertRaisesRegex(ProtocolError, 'independently sampled'):
            contract.normalize(self.points, self.fixture, events)
        notice = deepcopy(self.points)
        notice[3]['state']['restart_dialog']['elements']['ok']['bounds'] = [50, 600, 200, 650]
        with self.assertRaisesRegex(ProtocolError, 'missed the measured OK control'):
            contract.normalize(notice, self.fixture, self.events)
        off_order = deepcopy(self.events)
        off_order[3], off_order[4] = off_order[4], off_order[3]
        with self.assertRaisesRegex(ProtocolError, 'sequence changed'):
            contract.normalize(self.points, self.fixture, off_order)


if __name__ == '__main__':
    unittest.main()
