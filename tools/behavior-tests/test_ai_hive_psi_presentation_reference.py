from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_hive_psi_presentation_contract as contract
from state_trace import ai_hive_psi_attack_contract as psi, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


RECORD = Path(__file__).with_name('state_trace') / 'observations/smacx-gog-2.0-ai-hive-psi-presentation.json'


class AIHivePsiPresentationReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        case, = suite['cases']
        self.record = read_json(RECORD)
        self.original = read_json(contract.PREVIOUS)
        outputs = validate_observations(self.record, suite)
        output = outputs[case['id']]
        validate_reference_output(output, case['input'])
        self.points = output['checkpoints']
        self.states = {point['id']: point['state'] for point in self.points}

    def test_twin_capture_matches_independent_combat_events_and_settled_world(self):
        self.assertEqual(self.record['repeat'], 2)
        reference = self.record['reference']
        self.assertEqual(reference['profile'], 'ai-hive-psi-presentation-v1')
        self.assertEqual(reference['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        for key in ('map_sha256', 'hive_source_sha256', 'assets_sha256'):
            self.assertEqual(reference[key], self.original['reference'][key])
        self.assertEqual(list(self.states), contract.LABELS)
        self.assertEqual([len(state['units']) for state in self.states.values()], [8, 8, 8, 8, 7, 7])
        for state in self.states.values():
            self.assertEqual({player['id'] for player in state['players']}, psi.PLAYERS)
            self.assertEqual(len(state['encounter']['relations']), 56)
        contract.validate(self.points, self.original)

    def test_camera_centers_battle_on_removal_and_hud_mode_outlives_the_scout(self):
        native = [s['presentation']['native'] for s in self.states.values()]
        modes = [s['hud_mode'] for s in native]
        self.assertEqual(modes, [0, 0, 0, 10, 10, 0])
        self.assertEqual([s['camera'][1:3] for s in native], [[19, 67]] * 3 + [[2, 6]] * 3)
        self.assertEqual([s['presentation'].get('event_index') for s in self.states.values()],
                         [None, None, 6, 11, 12, None])
        removing = psi.actor(self.states['remove-entry'], psi.DEFENDER)
        self.assertEqual((psi.xy(removing), removing['damage']), ([2, 6], 13))
        self.assertNotIn(psi.DEFENDER, {unit['id'] for unit in self.states['next-rival-entry']['units']})

    def test_native_bounds_and_painted_unit_panels_portraits_and_casualty(self):
        presentation = self.states['remove-entry']['presentation']
        native = presentation['native']['battle_rectangles']
        elements = presentation['painted']['elements']
        self.assertEqual(native['attacker-panel'], [266, 70, 511, 230])
        self.assertEqual(native['defender-panel'], [514, 70, 759, 230])
        self.assertEqual(elements['attacker-panel']['bounds'], [266, 581, 511, 741])
        self.assertEqual(elements['defender-panel']['bounds'], [514, 581, 759, 741])
        self.assertEqual(elements['hive-portrait']['bounds'], [17, 580, 113, 695])
        self.assertEqual(elements['gaian-portrait']['bounds'], [135, 580, 231, 695])
        self.assertEqual(elements['defender-destroyed'], {'bounds': [528, 603, 619, 612],
                                                        'label': '— DESTROYED —', 'measurement': 'glyph-pixels'})
        self.assertEqual(elements['map-attacker-illustration']['bounds'], [500, 140, 542, 184])
        self.assertEqual([elements[key]['label'] for key in ('attacker-psi', 'attacker-power', 'defender-psi', 'defender-power')],
                         ['PSI: 3', 'POWER: 7', 'PSI: 2', 'POWER: 0'])
        following = self.states['next-rival-entry']['presentation']['painted']['elements']
        self.assertEqual({key: value for key, value in elements.items() if key != 'map-attacker-illustration'}, following)
        settled = self.states['resolved']['presentation']['painted']['elements']
        self.assertEqual(settled['mission-year']['label'], 'MISSION YEAR 2102')
        self.assertEqual((settled['unexplored-label']['label'], settled['tile-coordinates']['label']), ('UNEXPLORED', '(2,6)'))
        self.assertNotIn('defender-destroyed', settled)

    def test_reference_guard_rejects_wrong_combat_anchor_and_panel_or_roster(self):
        for key, mutate, error in (
            ('event', lambda state: state['presentation'].update(event_index=10), 'event binding changed'),
            ('panel', lambda state: state['presentation']['native']['battle_rectangles']['attacker-panel'].__setitem__(0, 265),
             'paint disagrees'),
            ('owner', lambda state: state['players'].pop(), 'full all-player world'),
        ):
            with self.subTest(key=key):
                points = deepcopy(self.points)
                mutate(points[3]['state'])
                with self.assertRaisesRegex(ProtocolError, error):
                    contract.validate(points, self.original)
        points = deepcopy(self.points)
        points[-1]['state']['research']['player:7']['target_id'] += 1
        with self.assertRaisesRegex(ProtocolError, 'independently recorded combat world'):
            contract.validate(points, self.original)


if __name__ == '__main__':
    unittest.main()
