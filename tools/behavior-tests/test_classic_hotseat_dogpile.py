from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_rectangles
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicHotseatDogpileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.points = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_original_repeats_and_stock_file_binding(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.record['reference']['contract'], self.case['algorithm'])
        self.assertEqual(self.output['scenario_sha256'], self.case['input']['asset_sha256'])
        self.assertEqual(self.output['prefix_checkpoints'], 4)
        self.assertEqual(len(self.points), 21)
        for _, _, _, space, (left, top, right, bottom) in walk_rectangles(self.output):
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_stock_file_and_restricted_factions(self):
        selector = self.points['dogpile-selected']
        self.assertEqual([row['label'] for row in selector['rows'] if row['selected']], ['DOGPILE.SC'])
        field = selector['filename_field']
        self.assertEqual(field['label'], 'DOGPILE.SC')
        self.assertEqual(field['selection'], [375, 488, 434, 503])
        self.assertEqual(len(self.points['stock-scenario-folders']['filename_field']['paint_phases']), 2)
        roster = self.points['scenario-factions']
        self.assertEqual([row['label'] for row in roster['rows']],
                         ['HUMAN HIVE', 'SPARTAN FEDERATION', "THE LORD'S BELIEVERS"])
        self.assertEqual([row['label'] for row in roster['rows'] if row['selected']], ['SPARTAN FEDERATION'])
        self.assertEqual(roster, self.points['custom-canceled'])

    def test_customization_and_original_participant_order(self):
        initial = self.points['customize-defaults']
        draft = self.points['custom-name-draft']
        restored = self.points['custom-restored']
        self.assertEqual([field['label'] for field in initial['fields']],
                         ['NAME', 'FORMAL', 'NOUN', 'ADJECTIVE', 'TITLE', 'DESCRIPTION', 'GENDER'])
        self.assertEqual(draft['fields'][0]['value'], {'label': 'TRACE', 'bounds': [432, 554, 479, 566]})
        self.assertEqual([phase['visible'] for phase in draft['caret_phases']], [False, True])
        self.assertNotIn('bounds', draft['caret_phases'][0])
        self.assertEqual(draft['caret_phases'][1]['bounds'], [481, 552, 482, 570])
        self.assertEqual(draft['fields'][1:], initial['fields'][1:])
        self.assertEqual(restored['fields'], initial['fields'])
        self.assertIsNotNone(initial['profile'])
        self.assertIsNone(restored['profile'])
        self.assertEqual(self.points['santiago-name']['name']['label'], 'SANTIAGO')
        self.assertEqual(self.points['yang-name']['name']['label'], 'YANG')
        self.assertEqual([item['label'] for item in self.points['one-human']['leaders']],
                         ['COLONEL SANTIAGO OF THE SPARTANS'])
        self.assertEqual([item['label'] for item in self.points['two-humans']['leaders']],
                         ['CHAIRMAN YANG OF THE HIVE', 'COLONEL SANTIAGO OF THE SPARTANS'])

    def test_covered_year_and_visible_original_hive_map(self):
        handoff = self.points['covered-hive-handoff']
        self.assertEqual(handoff['leader']['label'], 'CHAIRMAN YANG OF THE HIVE')
        self.assertEqual(handoff['year']['label'], 'MISSION YEAR 0')
        self.assertTrue(handoff['campaign_values_hidden'])
        overlays = self.points['first-hive-turn']
        self.assertEqual(overlays['vendetta']['year']['label'], 'MISSION YEAR 2251')
        self.assertEqual(overlays['welcome']['connector_bounds'], [249, 310, 529, 550])
        self.assertEqual(self.points['tour-guide-alone'],
                         {'space': VIEWPORT_SPACE, 'size': [1024, 768], **overlays['welcome']})
        ready = self.points['hive-map-ready']
        self.assertEqual(ready['campaign']['year']['label'], 'MISSION YEAR 2251')
        self.assertEqual(ready['campaign']['energy']['label'], 'ENERGY: 449')
        self.assertEqual(ready['unit_name']['label'], 'PROBE TEAM')
        self.assertEqual(ready['unit_home']['label'], 'DISCIPLINE TUBES')
        self.assertEqual(ready['tile']['label'], '(20,42)')
        self.assertEqual(len(ready['visible_base_labels']), 9)
