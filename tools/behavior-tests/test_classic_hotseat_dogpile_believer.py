from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')


class ClassicDogpileBelieverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile-believer.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile-believer.json')
        cls.case, = suite['cases']
        cls.output = validate_observations(cls.record, suite)[cls.case['id']]
        cls.trace = {row['id']: row['locations'] for row in cls.output['trace']}

    def test_verified_original_seeded_prefix_and_call_return(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        self.assertEqual(self.output['prefix'], 'classic-hotseat-dogpile-believers-seed-1')
        self.assertEqual(list(self.trace), ['invitation-default', 'profile-option-selected', 'profile-open',
                                            'profile-closed', 'greeting', 'hostile-reply'])
        original = self.trace['invitation-default']
        self.assertEqual(original, self.trace['profile-closed'])
        self.assertEqual([choice['selected'] for choice in original['choices']], [True, False, False])
        self.assertEqual([choice['selected'] for choice in self.trace['profile-option-selected']['choices']],
                         [False, False, True])
        self.assertTrue(self.output['native_map_and_actors_unchanged'])

    def test_original_profile_captures_policy_diplomatic_status_and_lists(self):
        profile = self.trace['profile-open']
        fields = {row['field']['label']: row['value'] for row in profile['overview']}
        policies = {row['field']['label']: row['value']['label'] for row in profile['policies']}
        self.assertEqual(profile['leader']['label'], 'SISTER MIRIAM OF THE BELIEVERS')
        self.assertEqual(fields['DIPLOMATIC STATUS:']['label'], 'VENDETTA')
        self.assertEqual(fields['MOOD:']['label'], 'AMBIVALENT')
        self.assertEqual(fields['HEADQUARTERS:']['label'], 'NEW JERUSALEM')
        self.assertEqual(fields['PLANETARY COUNCIL VOTES:']['value'], 23)
        self.assertEqual(fields['ENERGY RESERVES:']['value'], 300)
        self.assertEqual(policies, {'POLITICS:': 'FUNDAMENTALIST', 'ECONOMICS:': 'PLANNED',
                                    'VALUES:': 'POWER', 'FUTURE SOCIETY:': 'NONE'})
        self.assertTrue(profile['relationships'][0]['label'].startswith('VENDETTA'))
        self.assertTrue(profile['relationships'][1]['label'].startswith('TRUCE'))
        self.assertEqual(len(profile['technologies']), 9)
        self.assertEqual(len(profile['bases']), 5)
        self.assertEqual([row['selected'] for row in profile['bases']], [True, False, False, False, False])

    def test_actual_ok_changes_greeting_to_hostile_reply_with_measured_locations(self):
        greeting, reply = (self.trace[name] for name in ('greeting', 'hostile-reply'))
        self.assertEqual(greeting['title'], reply['title'])
        self.assertEqual(greeting['title']['label'], 'BELIEVERS - OBSTINATE')
        self.assertEqual(greeting['ok'], reply['ok'])
        self.assertEqual(greeting['opening_phrase'], 'GREETINGS TO YOU')
        self.assertEqual(reply['opening_phrase'], 'NOTHING PERSONAL')
        self.assertNotEqual(greeting['text_bounds'], reply['text_bounds'])
        rows = list(walk_geometry(self.output, ('rectangle', 'point')))
        points = {(checkpoint, space, tuple(value)) for kind, _, _, checkpoint, space, value in rows if kind == 'point'}
        self.assertEqual(points, {('profile-open', MAP_TILE, coordinates)
                                  for coordinates in ((22, 26), (27, 25), (31, 29), (15, 29), (7, 31))})
        for kind, _, _, _, space, bounds in rows:
            if kind == 'rectangle':
                left, top, right, bottom = bounds
                self.assertEqual(space, VIEWPORT_SPACE)
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)


if __name__ == '__main__':
    unittest.main()
