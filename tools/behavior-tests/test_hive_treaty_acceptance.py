"""Check original Hive treaty negotiation, acceptance, and closure without assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import hive_treaty_acceptance_contract as contract


DIRECTORY = Path(__file__).resolve().parent
UI = DIRECTORY / 'ui'
STATE = DIRECTORY / 'state_trace'


def reference(name, prefix):
    suite = read_json(prefix / 'cases' / f'{name}.json')
    path = prefix / 'observations' / f'smacx-gog-2.0-{name}.json'
    recorded = read_json(path)
    output, = validate_observations(recorded, suite).values()
    return path, recorded, output


class HiveTreatyAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.record, cls.output = reference('hive-treaty-acceptance', UI)
        cls.refusal_state_path, _, states = reference('hive-commlink-negotiation', STATE)
        cls.refusal_geometry_path, _, geometry = reference('hive-diplomacy-locations', UI)
        cls.refusal_state = {point['id']: point['state'] for point in states['checkpoints']}
        cls.refusal_geometry = {point['id']: point for point in geometry['trace']}

    def test_repeat_uses_independently_matching_world_and_geometry_prefix(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'fb8c625f26a150f8f7d284457f72db48825c44f870253cff2b23f7795bddd038')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        self.assertEqual(hashlib.sha256(self.refusal_state_path.read_bytes()).hexdigest(),
                         self.record['reference']['refusal_state_sha256'])
        self.assertEqual(hashlib.sha256(self.refusal_geometry_path.read_bytes()).hexdigest(),
                         self.record['reference']['refusal_geometry_sha256'])
        contract.validate_output(self.output, self.refusal_state, self.refusal_geometry)
        self.assertEqual([point['id'] for point in self.output['shared_prefix']], list(contract.PREFIX))
        offer = self.output['offer']
        self.assertEqual(offer['native_list'], {'count': 2, 'selected': 0})
        selected, _ = offer['paint']['choices']
        self.assertEqual((selected['id'], selected['bounds'], selected['highlighted']),
                         ('accept-treaty', [211, 305, 808, 325], True))

    def test_acknowledgments_and_further_business_geometry(self):
        acknowledged, accepted_overlay, business, closed = self.output['trace']
        self.assertEqual(acknowledged['paint']['frames']['portrait-frame'], [206, 137, 337, 294])
        self.assertEqual(acknowledged['paint']['ok'], [211, 505, 811, 525])
        self.assertEqual(acknowledged['state']['diplomacy_ui']['heading'], 'SOCIAL EXPERIMENTS')
        self.assertEqual(accepted_overlay['paint']['message_frame'], [205, 299, 819, 448])
        self.assertEqual(accepted_overlay['paint']['ok'], [211, 454, 811, 474])
        for point in (acknowledged, accepted_overlay):
            self.assertIsNone(point['native_geometry']['native_list'])
            self.assertEqual(point['paint']['choices'], [])
        self.assertEqual(accepted_overlay['native_geometry']['focused_widget']['id'], 'world-map-control')
        self.assertEqual(business['native_geometry']['native_list'], {'count': 3, 'selected': 0})
        self.assertEqual([choice['id'] for choice in business['paint']['choices']],
                         ['end-call', 'make-proposal', 'protest-territory'])
        self.assertEqual([choice['bounds'] for choice in business['paint']['choices']],
                         [[211, 305, 808, 325], [211, 327, 808, 347], [211, 349, 808, 369]])
        self.assertEqual(business['paint']['status'], {'text': 'TREATY', 'bounds': [347, 623, 391, 632]})
        self.assertEqual(closed['paint'], {'commlink_button': [908, 533, 1014, 547]})

    def test_both_directions_retain_treaty_when_the_original_returns_to_map(self):
        actual = [point['state']['diplomacy']['relationships'] for point in self.output['trace']]
        offer = self.refusal_state['treaty-offer']['diplomacy']['relationships']
        self.assertEqual([row['player:1']['status'][2] for row in actual], [row['player:2']['status'][1] for row in actual])
        self.assertEqual([row['player:1']['last_spoke'][2] for row in actual], [1] * len(actual))
        self.assertEqual(offer['player:1']['last_spoke'][2], -1)
        self.assertTrue(all(row['player:1']['status'][2] & 2 for row in actual))
        denied = self.refusal_state['returned-to-map']['diplomacy']['relationships']
        self.assertFalse(denied['player:1']['status'][2] & 2)
        self.assertFalse(denied['player:2']['status'][1] & 2)

    def test_rejects_fake_prefix_wrong_choice_and_unrelated_relationship_change(self):
        output = deepcopy(self.output)
        output['shared_prefix'][0]['geometry_sha256'] = '0' * 64
        with self.assertRaisesRegex(ProtocolError, 'shared prefix differs'):
            contract.validate_output(output, self.refusal_state, self.refusal_geometry)
        output = deepcopy(self.output)
        output['trace'][2]['native_geometry']['native_list']['selected'] = 1
        with self.assertRaisesRegex(ProtocolError, 'native choice selection differs'):
            contract.validate_output(output, self.refusal_state, self.refusal_geometry)
        output = deepcopy(self.output)
        output['trace'][-1]['state']['diplomacy']['relationships']['player:3']['status'][4] ^= 2
        with self.assertRaisesRegex(ProtocolError, 'unexpected directed relationship field'):
            contract.validate_output(output, self.refusal_state, self.refusal_geometry)


if __name__ == '__main__':
    unittest.main()
