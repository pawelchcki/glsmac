"""Asset-free checks for the original Hive Probe theft evidence."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_probe_theft_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-probe-theft.json'


class OriginalHiveProbeTheftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        cls.fixture = case['input']['fixture']
        cls.record = read_json(REFERENCE)
        cls.trace = validate_observations(cls.record, suite)[case['id']]['checkpoints']
        cls.events = cls.trace[-1]['state']['ai_probe_theft']['events']

    def test_repeated_original_notice_and_confirmed_transfer(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        self.assertEqual(contract.normalize(self.trace, self.fixture, self.events),
                         self.trace[-1]['state']['ai_probe_theft'])
        shown = self.trace[2]['state']
        settled = self.trace[3]['state']
        self.assertEqual(shown['presentation']['ok']['bounds'], [182, 422, 840, 442])
        self.assertEqual([row['bounds'] for row in shown['presentation']['text']],
                         [[428, 266, 592, 276], [388, 293, 794, 308], [389, 313, 448, 328]])
        self.assertEqual([state['probe_native']['team']['morale'] for state in (shown, settled)], [1, 2])
        self.assertEqual(shown['research']['player:2']['owned_tech_ids'], [43])
        self.assertEqual(settled['research']['player:2']['owned_tech_ids'], [6, 43])
        self.assertEqual(settled['research']['player:1']['owned_tech_ids'], [6])
        self.assertEqual(settled['presentation']['elements']['mission-year']['label'], 'MISSION YEAR 2102')

    def test_preparation_guard_rejects_another_treasury_or_tile_change(self):
        for field in ('cash', 'tiles'):
            with self.subTest(field=field):
                points = deepcopy(self.trace)
                prepared = points[1]['state']
                if field == 'cash':
                    prepared['diplomacy']['relationships']['player:4']['energy'] += 1
                else:
                    prepared['sight']['outside_anchors_sha256'] = '0' * 64
                with self.assertRaisesRegex(ProtocolError, 'unrelated relationship|outside its declared'):
                    contract.normalize(points, self.fixture, self.events)

    def test_rejects_visible_notice_with_premature_native_grant(self):
        points = deepcopy(self.trace)
        notice = points[2]['state']
        notice['probe_native']['centauri_ecology_owner_mask'] = 6
        notice['research']['player:2']['owned_tech_ids'] = [6, 43]
        with self.assertRaisesRegex(ProtocolError, 'observed technology transition'):
            contract.normalize(points, self.fixture, self.events)

    def test_rejects_duplicate_or_misordered_original_technology_write(self):
        for mutation in ('duplicate', 'before-base-call'):
            with self.subTest(mutation=mutation):
                events = deepcopy(self.events)
                evidence = self.trace[-1]['state']['ai_probe_theft']
                grant = events[evidence['ownership_write_index']]
                if mutation == 'duplicate':
                    events.append(grant)
                else:
                    del events[evidence['ownership_write_index']]
                    events.insert(evidence['probe_entry_indexes'][-1], grant)
                with self.assertRaisesRegex(ProtocolError, 'ownership write'):
                    contract.normalize(self.trace, self.fixture, events)

    def test_rejects_changed_target_or_team_return_position(self):
        events = deepcopy(self.events)
        index = self.trace[-1]['state']['ai_probe_theft']['probe_entry_indexes'][-1]
        events[index]['base_slot'] = 1
        with self.assertRaisesRegex(ProtocolError, 'exact actor and targets'):
            contract.normalize(self.trace, self.fixture, events)
        points = deepcopy(self.trace)
        contract.team(points[-1]['state'])['x'] = 19
        with self.assertRaisesRegex(ProtocolError, 'actor identity'):
            contract.normalize(points, self.fixture, self.events)

    def test_acquisition_precedes_the_surviving_team_return(self):
        result = self.trace[-1]['state']['ai_probe_theft']
        entries = result['probe_entry_indexes']
        grant = result['ownership_write_index']
        self.assertEqual(entries, [0, 9])
        self.assertEqual(grant, 10)
        self.assertEqual((self.events[grant]['turn'], self.events[grant]['active']), (1, 2))
        self.assertEqual(self.events[entries[-1]]['centauri_ecology_owner_mask'], 2)
        self.assertEqual(self.events[grant]['centauri_ecology_owner_mask'], 6)
        self.assertEqual(self.events[-1]['kind'], 'tracked-slot-coordinate-write')
        self.assertEqual((self.events[-1]['actor']['x'], self.events[-1]['actor']['y']), (1, 3))
        self.assertEqual(self.events[-1]['actor']['slot'], 2)

    def test_rejects_a_moved_acknowledgment_control(self):
        points = deepcopy(self.trace)
        points[2]['state']['presentation']['ok']['bounds'][0] += 1
        with self.assertRaisesRegex(ProtocolError, 'acknowledgment bounds'):
            contract.normalize(points, self.fixture, self.events)


if __name__ == '__main__':
    unittest.main()
