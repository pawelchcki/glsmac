"""Check recorded original Hive geometry, lifecycle and all-player provenance."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical
from ui import hive_diplomacy_locations_contract as contract


DIRECTORY = Path(__file__).resolve().parent
UI = DIRECTORY / 'ui'
STATE = DIRECTORY / 'state_trace'


class HiveDiplomacyLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/hive-diplomacy-locations.json')
        cls.path = UI / 'observations/smacx-gog-2.0-hive-diplomacy-locations.json'
        cls.record = read_json(cls.path)
        cls.output, = validate_observations(cls.record, suite).values()
        cls.points = {point['id']: point for point in cls.output['trace']}

    def test_record_guard_matches_independent_all_player_relationship_states(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), 'eec16b4fe157437512ab1eeda25cf11b9967964785f545f49ccabe3c8e175edc')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        contract.validate_output(self.output)
        suite = read_json(STATE / 'cases/hive-commlink-negotiation.json')
        reference = STATE / 'observations/smacx-gog-2.0-hive-commlink-negotiation.json'
        self.assertEqual(hashlib.sha256(reference.read_bytes()).hexdigest(), self.record['reference']['state_baseline_sha256'])
        old, = validate_observations(read_json(reference), suite).values()
        for point in old['checkpoints']:
            self.assertEqual(hashlib.sha256(canonical(point['state']).encode()).hexdigest(),
                             self.points[point['id']]['state_sha256'])
        self.assertEqual(self.points['returned-to-map']['pair_status'], [0x8801000C, 0x8801000C])

    def test_native_list_selection_and_highlight_move_without_changing_global_focus(self):
        offering = self.points['treaty-offer']
        refusal = self.points['treaty-refusal-highlight']
        self.assertEqual(offering['focused_widget'], refusal['focused_widget'])
        self.assertEqual(refusal['focused_widget'], {'id': 'profile', 'parent': 'lower-hud',
                                                       'viewport_bounds': [514, 718, 756, 738]})
        self.assertEqual([p['native_list'] for p in (offering, refusal)],
                         [{'count': 2, 'selected': 0}, {'count': 2, 'selected': 1}])
        self.assertEqual(offering['popup_widgets'], refusal['popup_widgets'])
        self.assertEqual(offering['paint']['frames']['portrait-frame'], [206, 137, 337, 294])
        self.assertEqual(offering['paint']['ok'], [211, 505, 811, 525])
        accept, reject = refusal['paint']['choices']
        self.assertEqual((accept['id'], accept['bounds'], accept['highlighted']),
                         ('accept-treaty', [211, 305, 808, 325], False))
        self.assertEqual((reject['id'], reject['bounds'], reject['highlighted']),
                         ('refuse-treaty', [211, 327, 808, 347], True))
        self.assertEqual(self.points['truce-further-business']['paint']['status'],
                         {'text': 'TRUCE', 'bounds': [347, 623, 388, 632]})

    def test_retained_children_and_commlink_viewport_geometry(self):
        self.assertEqual([len(point['popup_widgets']) for point in self.output['trace']], [1, 1, 3, 4, 4, 7, 7, 7, 1])
        widgets = {row['id']: row for row in self.points['treaty-offer']['popup_widgets']}
        self.assertFalse(widgets['dialog-1']['local_visible'])
        self.assertTrue(widgets['dialog-1/choice-list']['local_visible'])
        self.assertFalse(widgets['dialog-1/choice-list']['subtree_visible'])
        self.assertEqual(widgets['dialog-0/choice-list']['viewport_bounds'], [211, 304, 811, 489])
        contact = self.points['commlink-open']
        panel, council = contact['commlink_widgets']
        self.assertEqual(panel['viewport_bounds'], [886, 357, 1024, 513])
        self.assertEqual(council['local_bounds'], [10, 117, 131, 135])
        self.assertEqual(council['viewport_bounds'], [896, 474, 1017, 492])
        self.assertEqual(contact['paint']['council'], council['viewport_bounds'])
        self.assertEqual(contact['paint']['contact_glyphs'], [897, 369, 932, 378])
        self.assertEqual(self.points['returned-to-map']['commlink_widgets'], [])

    def test_rejects_wrong_ancestry_choice_selection_and_painted_choice_bounds(self):
        output = deepcopy(self.output)
        output['trace'][5]['popup_widgets'][-1]['subtree_visible'] = True
        with self.assertRaisesRegex(ProtocolError, 'visibility disagrees'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][6]['native_list']['selected'] = 0
        with self.assertRaisesRegex(ProtocolError, 'list selections differ'):
            contract.validate_output(output)
        output = deepcopy(self.output)
        output['trace'][5]['paint']['choices'][0]['bounds'][2] = 900
        with self.assertRaisesRegex(ProtocolError, 'choice position'):
            contract.validate_output(output)


if __name__ == '__main__':
    unittest.main()
