from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name('ui')
BASELINE = UI / 'observations/smac-gog-classic-hotseat-dogpile-world.json'


def faction_units(state, owner):
    return [row for row in state['units'] if row['owner'] == owner]


class ClassicSeededDogpileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / 'cases/classic-hotseat-dogpile-seeded.json')
        cls.record = read_json(UI / 'observations/smac-gog-classic-hotseat-dogpile-seeded.json')
        cls.cases = suite['cases']
        observations = validate_observations(cls.record, suite)
        cls.observed = {case['input']['seed']: observations[case['id']] for case in cls.cases}
        cls.worlds = {seed: output['checkpoints'][0]['state'] for seed, output in cls.observed.items()}
        prior, = read_json(BASELINE)['observations']
        cls.baseline = prior['output']['checkpoints'][-1]['state']

    def test_each_seed_is_read_back_twice_after_the_same_frozen_prefix(self):
        self.assertEqual([case['input']['seed'] for case in self.cases], [1, 2, 3])
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['executable_sha256'], CLASSIC_SHA256)
        for seed, output in self.observed.items():
            with self.subTest(seed=seed):
                self.assertEqual(output['seed_input_readback'], {'crt': seed, 'game': seed})
                self.assertEqual(output['prefix_native_checkpoints'], 2)
                self.assertEqual(len(output['checkpoints']), 1)
                self.assertEqual(output['checkpoints'][0]['id'], 'second-hive-incoming-call')

    def test_original_believer_rosters_diverge_across_the_three_verified_seeds(self):
        prior = Counter(actor['name'] for actor in faction_units(self.baseline, 6))
        expected = {
            1: (19, Counter({'Missile Destroyer': 1}), Counter({'Probe Team': 1, 'AAA Missile Cruiser': 1})),
            2: (20, Counter({'Missile Destroyer': 1}), Counter({'AAA Missile Cruiser': 1})),
            3: (22, Counter({'Missile Destroyer': 1, 'Unity Rover': 2}), Counter({'AAA Missile Cruiser': 1})),
        }
        for seed, world in self.worlds.items():
            with self.subTest(seed=seed):
                units = faction_units(world, 6)
                roster = Counter(actor['name'] for actor in units)
                self.assertEqual((len(units), roster - prior, prior - roster), expected[seed])
        self.assertEqual({(actor['x'], actor['y']) for actor in faction_units(self.worlds[3], 6)
                          if actor['name'] == 'Unity Rover'}, {(30, 30), (31, 29)})

    def test_seven_factions_and_all_native_positions_keep_map_provenance(self):
        def positions(state, owner):
            return sorted((actor['prototype_id'], actor['x'], actor['y']) for actor in faction_units(state, owner))

        for seed, state in self.worlds.items():
            with self.subTest(seed=seed):
                self.assertEqual(state['bases'], self.baseline['bases'])
                self.assertEqual([player['id'] for player in state['players']], list(range(1, 8)))
                for owner in (2, 5):
                    self.assertEqual(positions(state, owner), positions(self.baseline, owner))
                self.assertEqual(len(state['map']['tiles']), 2048)
                for group in ('bases', 'units'):
                    self.assertEqual(state['checks'][group]['actor_tiles_without_flag'], [])
                    self.assertEqual(state['checks'][group]['flagged_tiles_without_actor'], [])


if __name__ == '__main__':
    unittest.main()
