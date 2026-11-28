from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_facility_maintenance_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-facility-maintenance.json'
ARID = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-expansion-stock.json'


class AIFacilityMaintenanceReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.cases = suite['cases']
        self.control, self.staged = [validate_reference_output(outputs[case['id']], case['input']) for case in self.cases]
        self.control_trace = self.control[-1]['state']['facility_maintenance_trace']
        self.staged_trace = self.staged[-1]['state']['facility_maintenance_trace']
        self.events = self.staged_trace['events']

    def test_double_recorded_pair_preserves_every_faction_and_only_stages_recreation_commons(self):
        metadata = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-facility-maintenance-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], read_json(ARID)['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        for index, case in enumerate(self.cases):
            self.assertEqual(case['input']['fixture']['hive_facility_input'],
                             {'owner': 2, 'base': [1, 3], 'facility_id': 6, 'installed': bool(index)})
        for points in (self.control, self.staged):
            self.assertEqual([p['state']['turn'] for p in points], [1, 1, 1, 2, 3])
            for point in points:
                state = point['state']
                self.assertEqual({p['id'] for p in state['players']}, contract.ROSTER)
                self.assertEqual(set(state['maintenance_state']['treasuries']), contract.ROSTER)
                self.assertEqual({u['owner'] for u in state['units']}, contract.ROSTER)
                self.assertEqual({b['owner'] for b in state['bases']}, contract.ROSTER)
        rows = [{'output': {'checkpoints': points}} for points in (self.control, self.staged)]
        contract.compare_cases(rows)
        self.assertEqual(len(self.control_trace['events']), 24)
        self.assertEqual(len(self.events), 30)
        self.assertEqual(self.staged[2]['state']['maintenance_state']['installed_facilities'][self.staged_trace['hive_base']], [1, 4, 6])

    def test_recreation_commons_cost_quote_precedes_the_first_actual_debit_and_ledger(self):
        events = [row for row in self.events if row.get('facility') == 6]
        self.assertEqual([row['kind'] for row in events], [*contract.BUDGET, *contract.CHARGE])
        self.assertEqual([(row['turn'], row['credits'], row['ledger'], row.get('cost')) for row in events],
                         [(1, 10, 0, None), (1, 10, 0, 1), (2, 11, 0, None),
                          (2, 11, 0, 1), (2, 10, 0, 1), (2, 10, 1, 1)])
        self.assertTrue(all(r.get('facility') != 6 for r in self.control_trace['events']))
        for points, credits, paid in ((self.control, 11, 0), (self.staged, 10, 1)):
            funds = points[-1]['state']['maintenance_state']['treasuries']
            self.assertEqual(funds['player:2'], {'credits': credits, 'facility_maintenance': paid})

    def test_native_perimeter_and_faction_granted_network_node_charge_zero(self):
        definitions = self.staged_trace['definitions']
        self.assertEqual(definitions['faction_granted_facilities'], {'player:2': [4], 'player:3': [8]})
        self.assertEqual(definitions['facility_definitions']['8'], {'name': 'Network Node', 'nominal_maintenance': 1})
        for owner, facility, funds, tile in ((2, 4, 11, (1, 3)), (3, 8, 12, (12, 8))):
            rows = [r for r in self.events if r['turn'] == 2 and r['owner'] == owner and r.get('facility') == facility]
            self.assertEqual([r['kind'] for r in rows], list(contract.CHARGE))
            self.assertEqual([r.get('cost') for r in rows], [None, 0, 0, 0])
            self.assertEqual([(r['credits'], r['ledger'], r['x'], r['y']) for r in rows], [(funds, 0, *tile)] * 4)

    def test_guard_rejects_forged_quote_debit_owner_and_extra_pair_changes(self):
        definitions = self.staged_trace['definitions']
        self.assertEqual(contract.normalize(self.events, self.staged, definitions, True), self.staged_trace)
        index = next(i for i, row in enumerate(self.events) if (row['kind'], row.get('facility')) == ('facility-debit', 6))
        for offset, key, value, message in ((-1, 'cost', 0, 'treasury debit'),
                                            (0, 'credits', 9, 'treasury debit'),
                                            (0, 'x', 3, 'verified base'),
                                            (0, 'owner', 3, 'chronology changed')):
            with self.subTest(key=key):
                rows = deepcopy(self.events)
                rows[index + offset][key] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(rows, self.staged, definitions, True)
        contaminated = deepcopy(self.staged)
        contaminated[-1]['state']['maintenance_state']['treasuries']['player:4']['credits'] += 1
        rows = [{'output': {'checkpoints': points}} for points in (self.control, contaminated)]
        with self.assertRaisesRegex(ProtocolError, 'another settled all-player field'):
            contract.compare_cases(rows)


if __name__ == '__main__':
    unittest.main()
