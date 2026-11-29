from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable, cargo_sea_fall_contract as contract
from state_trace.schema import validate_reference_output
from ui.workshop_transport_cargo_contract import elements_by_id


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-cargo-sea-fall.json'
CARGO_RECORD = contract.SOURCE.parents[1] / 'ui/observations/smacx-gog-2.0-design-workshop-transport-cargo.json'


class CargoSeaFallReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.rows, self.points, self.states, self.fixtures, self.traces = [], [], [], [], []
        for case in suite['cases']:
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            points = output['checkpoints']
            states = {point['id']: point['state'] for point in points}
            self.rows.append({'output': output})
            self.points.append(points)
            self.states.append(states)
            self.fixtures.append(case['input']['fixture'])
            self.traces.append(states['picked-shore']['cargo_sea_fall_trace'])

    def test_two_repeats_share_the_prior_original_cargo_hud_and_guarded_shelf(self):
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], contract.PROFILE)
        self.assertEqual(metadata['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(dict(self.fixtures[0], initial_progress=19), self.fixtures[1])
        self.assertEqual(list(map(len, self.points)), [5, 6])
        prior = read_json(CARGO_RECORD)['observations'][0]['output']['trace'][5]
        self.assertEqual(prior['action'], 'launch-loaded')
        prior_hud = elements_by_id(prior)
        for points, states, fixture, trace in zip(self.points, self.states, self.fixtures, self.traces, strict=True):
            self.assertEqual(contract.normalize(points, fixture, trace['events']), trace)
            paint = states['launch-loaded']['sea_level_presentation']['elements']
            self.assertEqual(paint, {name: {key: prior_hud[name][key] for key in ('label', 'bounds', 'measurement')}
                                     for name in paint})
            self.assertEqual(paint['cargo']['bounds'], [15, 712, 70, 723])
            pre = states['hold-loaded']
            prepared = states['prepared']
            self.assertEqual(pre['terrain']['changes_from_entry'], [])
            change, = prepared['terrain']['changes_from_entry']
            shore = change['before']
            self.assertEqual(shore[1:5], [21, 67, 72, 50])
            self.assertEqual(change['after'], [*shore[:4], 59, *shore[5:]])
            self.assertEqual(prepared['cargo_native'], pre['cargo_native'])
        contract.compare_cases(self.rows)

    def test_original_removes_only_the_hull_before_land_and_retains_raw_scout_word(self):
        control, due = [trace['events'] for trace in self.traces]
        self.assertEqual([event['kind'] for event in control], ['schedule-check', 'progress-write'])
        self.assertEqual([event['kind'] for event in due],
                         ['schedule-check', 'progress-write', 'climate-entry', 'vehicle-remove-entry',
                          'vehicle-remove-return', 'climate-return', 'sea-fall-notice'])
        self.assertEqual(due[3]['slot'], 7)
        self.assertEqual(due[3]['gaian'], [contract.SCOUT, contract.SHIP])
        self.assertEqual(due[4]['gaian'], [contract.RELEASED])
        self.assertEqual([event['tiles'][1] for event in due], [[72, 59]] * 5 + [[96, 59]] * 2)
        self.assertEqual([event['units'] for event in due], [8] * 4 + [7] * 3)
        self.assertEqual([event['gaian'][0]['transport_link'] for event in due], [7] * 7)
        self.assertEqual([trace['transport_survives'] for trace in self.traces], [True, False])
        left, right = [states['settled-map'] for states in self.states]
        self.assertEqual(contract.rising.differences(left, right), {(19, 67), (21, 67)})
        self.assertEqual(right['terrain']['water_to_land'], [[21, 67]])
        self.assertEqual([unit['native_slot'] for unit in right['units']], list(range(7)))

    def test_actual_warning_and_inspected_hud_paint_differ_from_native_focus(self):
        control, lowered = self.states
        notice = lowered['sea-fall-warning']['sea_level_presentation']['elements']
        self.assertEqual(notice['message']['bounds'], [389, 293, 673, 308])
        self.assertEqual(notice['ok']['bounds'], [182, 422, 840, 442])
        left, right = [states['picked-shore'] for states in self.states]
        self.assertEqual(left['cargo_native']['selection'], [0, -1])
        self.assertEqual(right['cargo_native']['selection'], [1, 0])
        self.assertEqual(left['cargo_native']['camera'], right['cargo_native']['camera'])
        sea, land = [row['sea_level_presentation']['elements'] for row in (left, right)]
        self.assertEqual(sea['unit-name'], land['unit-name'])
        self.assertEqual(sea['coordinates']['bounds'], [189, 681, 232, 692])
        self.assertEqual(sea['scout-order'], {'label': 'SENTRY/BOARD', 'bounds': [15, 712, 83, 723],
                                            'measurement': 'glyph-pixels'})
        self.assertEqual(land['scout-order'], {'label': 'NO ORDERS', 'bounds': [15, 712, 70, 721],
                                             'measurement': 'glyph-pixels'})
        self.assertEqual(sea['depth']['bounds'], [147, 639, 209, 650])
        self.assertEqual(land['elevation']['bounds'], [147, 625, 199, 634])

    def test_guard_rejects_reordered_edges_link_clearing_and_unrelated_world_mutation(self):
        points, fixture, trace = self.points[1], self.fixtures[1], self.traces[1]
        events = deepcopy(trace['events'])
        events[3], events[4] = events[4], events[3]
        with self.assertRaisesRegex(ProtocolError, 'native schedule, removal or notice chronology'):
            contract.normalize(points, fixture, events)
        wrong = deepcopy(points)
        wrong[-1]['state']['cargo_native']['actors'][0]['transport_link'] = -1
        with self.assertRaisesRegex(ProtocolError, 'Scout order, link or map location'):
            contract.normalize(wrong, fixture, trace['events'])
        world = deepcopy(self.rows)
        settled = next(row['state'] for row in world[1]['output']['checkpoints'] if row['id'] == 'settled-map')
        settled['units'][2]['x'] += 2
        with self.assertRaisesRegex(ProtocolError, 'outside the observed loaded ship or tile differences'):
            contract.compare_cases(world)
