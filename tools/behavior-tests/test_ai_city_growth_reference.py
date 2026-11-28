from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_city_growth_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-city-growth.json'
PRIOR = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-pods.json'
UNIVERSITY = 'player:3'
ROSTER = {f'player:{slot}' for slot in range(1, 8)}


class AICityGrowthReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        output = validate_observations(self.record, suite)[case['id']]
        points = validate_reference_output(output, case['input'])
        self.history = {point['id']: point['state'] for point in points}
        self.before, self.after = [self.history[name] for name in ('year-2108', 'year-2109')]
        self.trace = self.after['university_growth_trace']
        self.events = self.trace['events']

    def test_two_runs_use_the_established_map_and_match_independent_all_player_states(self):
        earlier = read_json(PRIOR)
        self.assertEqual(self.record['repeat'], 2)
        metadata = self.record['reference']
        self.assertEqual(metadata['profile'], 'ai-city-growth-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], earlier['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual([state['turn'] for state in self.history.values()], list(range(1, 10)))
        for state in self.history.values():
            self.assertEqual({player['id'] for player in state['players']}, ROSTER)
            self.assertEqual(set(state['research']), ROSTER)
            self.assertEqual({base['owner'] for base in state['bases']}, ROSTER)
            self.assertEqual({unit['owner'] for unit in state['units']}, ROSTER)
        extra = {'university_city_work', 'university_growth_trace'}
        for point in earlier['observations'][0]['output']['checkpoints'][:3]:
            actual = self.history[point['id']]
            self.assertEqual({key: value for key, value in actual.items() if key not in extra}, point['state'])

    def test_growth_increments_population_before_the_worked_mask_store(self):
        self.assertEqual(len(self.events), 26)
        self.assertEqual((self.trace['owner'], self.trace['base']), (UNIVERSITY, 'base:player:3:12:8:0'))
        self.assertEqual({event['turn'] for event in self.events}, {8})
        entry, wrote_population, recalculated = self.events[8:11]
        self.assertEqual([event['kind'] for event in (entry, wrote_population, recalculated)],
                         ['growth-entry', 'population-write', 'yield-entry'])
        self.assertEqual([(e['city']['population'], e['city']['mask']) for e in (entry, wrote_population, recalculated)],
                         [(1, 3), (2, 3), (2, 3)])
        mask, yielded, returned = self.events[15:18]
        self.assertEqual([event['kind'] for event in (mask, yielded, returned)], ['mask-commit', 'yield-return', 'growth-return'])
        self.assertEqual([(e['city']['population'], e['city']['mask']) for e in (mask, yielded, returned)], [(2, 7)] * 3)
        self.assertEqual({event['city']['specialists'] for event in self.events}, {0})
        for state, workers in ((self.before, 1), (self.after, 2)):
            base, = [base for base in state['bases'] if base['id'] == self.trace['base']]
            self.assertEqual(base['jobs'], {'workers': workers, 'specialist_codes': []})

    def test_new_worker_tile_explains_the_exact_original_intake_delta(self):
        prior, settled = [state['university_city_work'] for state in (self.before, self.after)]
        self.assertEqual([(t['bit'], t['x'], t['y']) for t in prior['worked_tiles']], [(0, 12, 8), (1, 13, 7)])
        self.assertEqual(prior['worked_tiles'], settled['worked_tiles'][:2])
        added = settled['worked_tiles'][2]
        self.assertEqual((added['bit'], added['x'], added['y']), (2, 14, 8))
        self.assertEqual(added['items'] & 0x20008000, 0x20008000)
        self.assertEqual(self.trace['new_worker_contribution'], {'tile': added, 'nutrient': 3, 'mineral': 0, 'energy': 0})
        returns = [event for event in self.events if event['kind'] == 'tile-yield']
        self.assertEqual([(e['resource'], e['tile'], e['amount']) for e in returns],
                         [('nutrient', [14, 8], 3), ('mineral', [14, 8], 0), ('energy', [14, 8], 0)])
        fields = ['nutrient_intake', 'nutrient_consumption', 'nutrient_surplus', 'nutrients_stored']
        self.assertEqual([[city['base'][field] for field in fields] for city in (prior, settled)], [[5, 2, 3, 21], [8, 4, 4, 4]])

    def raw(self):
        rows = []
        for event in self.events:
            row = dict(kind=event['kind'], turn=event['turn'], base=dict(x=12, y=8, owner=3, **event['city']))
            if 'source' in event:
                row['source'] = event['source']
            if 'resource' in event:
                row.update(resource=contract.RESOURCES.index(event['resource']), tile_x=event['tile'][0],
                           tile_y=event['tile'][1], amount=event['amount'])
            rows.append(row)
        return rows

    def test_guard_rejects_wrong_growth_order_tile_amount_or_city_owner(self):
        rows = self.raw()
        self.assertEqual(contract.normalize_events(rows, self.before, self.after), self.trace)
        with self.assertRaisesRegex(ProtocolError, 'chronology changed'):
            contract.normalize_events(rows[:9] + rows[10:], self.before, self.after)
        wrong_yield = deepcopy(rows)
        wrong_yield[12]['amount'] = 2
        with self.assertRaisesRegex(ProtocolError, 'native intake change'):
            contract.normalize_events(wrong_yield, self.before, self.after)
        wrong_faction = deepcopy(rows)
        wrong_faction[9]['base']['owner'] = 7
        with self.assertRaisesRegex(ProtocolError, 'verified city or native fields'):
            contract.normalize_events(wrong_faction, self.before, self.after)


if __name__ == '__main__':
    unittest.main()
