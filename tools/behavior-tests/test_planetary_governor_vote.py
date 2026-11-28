"""Verify the recorded original Governor election without Wine or game assets."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import planetary_governor_vote_contract as contract


DIRECTORY = Path(__file__).resolve().parent / 'ui'


def recorded(name):
    suite = read_json(DIRECTORY / 'cases' / f'{name}.json')
    path = DIRECTORY / 'observations' / f'smacx-gog-2.0-{name}.json'
    record = read_json(path)
    return path, record, validate_observations(record, suite)


class PlanetaryGovernorVoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.record, results = recorded('planetary-governor-vote')
        cls.output, = results.values()
        cls.reference_path, _, previous = recorded('planetary-council-locations')
        cls.reference = previous['original-council-all-gaian-contacts-agenda']

    def test_repeat_replays_the_independent_council_prefix(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '504069f258ab20a33071eb44fab7b7e51def2722ca0eae8ccbb21eb7005df266')
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['contract'], contract.ALGORITHM)
        self.assertEqual(hashlib.sha256(self.reference_path.read_bytes()).hexdigest(),
                         self.record['reference']['council_reference_sha256'])
        contract.validate_output(self.output, self.reference)
        self.assertEqual([point['id'] for point in self.output['shared_prefix']],
                         ['initial', 'open-commlink', 'open-council', 'open-ballot'])
        self.assertEqual(self.output['ballot']['main_paint']['vote'], [269, 656, 756, 676])

    def test_down_moves_the_candidate_highlight_before_the_native_vote_changes(self):
        opened, selected, cast, _ = self.output['trace']
        self.assertEqual(opened['paint']['caption'], 'ELIGIBLE CANDIDATES')
        self.assertEqual([row['id'] for row in opened['paint']['choices']], list(contract.CANDIDATES))
        self.assertEqual([row['id'] for row in opened['paint']['choices'] if row['highlighted']], ['abstain'])
        self.assertEqual([row['id'] for row in selected['paint']['choices'] if row['highlighted']], ['deirdre'])
        self.assertEqual(opened['paint']['choices'][0]['bounds'], [183, 355, 838, 375])
        self.assertEqual(selected['paint']['choices'][1]['bounds'], [183, 377, 838, 397])
        self.assertEqual(selected['paint']['buttons'], {'ok': [184, 545, 508, 565], 'cancel': [514, 545, 838, 565]})
        self.assertEqual(opened['election'], selected['election'])
        self.assertEqual(selected['election']['faction_votes'][0], 0)
        self.assertEqual(cast['election']['faction_votes'][0], 1)

    def test_tally_result_and_return_keep_the_observed_all_player_world(self):
        election, closed = self.output['trace'][2:]
        self.assertEqual(election['paint']['outcome'], {'text': 'LAL ELECTED', 'glyph_bounds': [454, 519, 573, 534],
                                                      'frame': [367, 515, 660, 538]})
        self.assertEqual(election['paint']['seats'][3], {'id': 'lal', 'bounds': [452, 189, 572, 511]})
        self.assertEqual(election['result_button']['viewport_bounds'], election['paint']['ok'])
        tally = election['election']
        self.assertEqual(tally['faction_votes'], list(range(1, 8)))
        self.assertEqual(tally['vote_weights'], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual(tally['governor'], 7)
        self.assertEqual(tally['outcome_code'], 1)
        self.assertEqual(closed['election'], tally)
        restored = closed['returned_commlink']
        self.assertEqual([row['id'] for row in restored['commlink_paint']['contacts']],
                         list(contract.council.CONTACTS))
        self.assertEqual(restored['commlink_paint']['council'], [896, 474, 1017, 492])
        self.assertEqual(restored['focused_widget']['id'], 'detail-map-control')
        self.assertFalse(closed['council_window']['subtree_visible'])
        self.assertEqual(closed['council_window']['viewport_bounds'], [122, 160, 934, 555])
        world = self.reference['ballot_state']
        self.assertEqual(self.output['returned_state'], dict(world, diplomacy=dict(world['diplomacy'], modal=0)))

    def test_rejects_wrong_highlight_wrong_tally_and_a_late_relationship_change(self):
        bad = deepcopy(self.output)
        bad['trace'][1]['paint']['choices'][1]['highlighted'] = False
        with self.assertRaisesRegex(ProtocolError, 'choice position or selection differs'):
            contract.validate_output(bad, self.reference)
        bad = deepcopy(self.output)
        bad['trace'][2]['election']['vote_weights'][-1] = 1
        with self.assertRaisesRegex(ProtocolError, 'changes the tally'):
            contract.validate_output(bad, self.reference)
        bad = deepcopy(self.output)
        bad['returned_state']['diplomacy']['relationships']['player:3']['friction'][4] += 1
        with self.assertRaisesRegex(ProtocolError, 'did not close to the observed map state'):
            contract.validate_output(bad, self.reference)


if __name__ == '__main__':
    unittest.main()
