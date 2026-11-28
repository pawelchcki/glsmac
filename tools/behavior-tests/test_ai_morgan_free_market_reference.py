from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_morgan_free_market_contract as contract, ai_turn_order_win as guest
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name('state_trace')
RECORD = DIRECTORY / 'observations/smacx-gog-2.0-ai-morgan-free-market.json'
PRIOR = DIRECTORY / 'observations/smacx-gog-2.0-ai-rival-expansion-stock.json'


class AIMorganFreeMarketReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        case, = suite['cases']
        self.fixture = case['input']['fixture']
        output = validate_observations(self.record, suite)[case['id']]
        self.points = validate_reference_output(output, case['input'])
        self.states = {point['state']['turn']: point['state'] for point in self.points}
        self.trace = self.states[9]['morgan_policy_trace']
        self.events = self.trace['events']

    def test_fresh_stock_repeats_retain_all_players_and_match_the_natural_campaign(self):
        metadata = self.record['reference']
        prior = read_json(PRIOR)
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(metadata['profile'], 'ai-morgan-free-market-v1')
        self.assertEqual(metadata['executable_sha256'], guest.EXECUTABLE_SHA256)
        self.assertEqual(metadata['map_sha256'], prior['reference']['map_sha256'])
        self.assertRegex(metadata['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual(self.fixture['kind'], 'natural-startup')
        self.assertEqual(list(self.states), [1, 7, 8, 9])
        for state in self.states.values():
            self.assertEqual({p['id'] for p in state['players']}, contract.ROSTER)
            self.assertEqual(set(state['social_engineering']), contract.ROSTER)
            self.assertEqual({base['owner'] for base in state['bases']}, contract.ROSTER)
            self.assertEqual({u['owner'] for u in state['units']}, contract.ROSTER)
        earlier = prior['observations'][0]['output']['checkpoints'][0]['state']
        extras = {'morgan_policy_trace', 'morgan_capital_tile', 'social_engineering'}
        self.assertEqual({field: value for field, value in self.states[9].items() if field not in extras}, earlier)

    def test_original_choice_and_payment_leave_free_market_pending(self):
        self.assertEqual(len(self.events), 13)
        self.assertEqual(self.trace['model'], contract.DEFINITION)
        self.assertEqual(self.trace['owner'], 'player:4')
        self.assertEqual(self.trace['capital'], 'base:player:4:37:53:0')
        self.assertEqual(self.states[7]['morgan_capital_tile']['xy'], [37, 53])
        self.assertEqual([row['prerequisite_owned'] for row in self.events[:3]], [False, False, True])
        self.assertEqual([row['kind'] for row in self.events[5:8]], list(contract.EXPENSE))
        self.assertEqual([(row['cost'], row['energy'], row['upheaval_cost_paid']) for row in self.events[5:8]],
                         [(24, 95, 0), (24, 71, 0), (24, 71, 24)])
        selected = self.states[8]['social_engineering']['player:4']
        self.assertEqual((selected['pending_models'], selected['models']), (contract.MARKET, contract.SIMPLE))
        self.assertEqual((selected['pending_ratings'], selected['ratings']), (contract.MARKET_RATINGS, contract.INITIAL_RATINGS))

    def test_next_owner_upkeep_activates_ratings_and_clears_payment_ledger(self):
        entry, returned, choice, choice_return = self.events[9:]
        self.assertEqual([row['kind'] for row in (entry, returned, choice, choice_return)],
                         [*contract.UPKEEP, 'policy-selection-entry', 'policy-selection-return'])
        self.assertEqual([(row['energy'], row['upheaval_cost_paid'], row['models'])
                          for row in (entry, returned, choice_return)], [(71, 24, contract.SIMPLE),
                                                                          (71, 0, contract.MARKET),
                                                                          (74, 0, contract.MARKET)])
        self.assertEqual(returned['ratings'], entry['pending_ratings'])
        self.assertEqual(contract.projection(choice), contract.projection(choice_return))
        self.assertEqual(contract.projection(choice_return), self.states[9]['social_engineering']['player:4'])

    def test_guards_reject_wrong_treasury_write_prerequisite_or_activation(self):
        self.assertEqual(contract.normalize(self.events, self.points, self.trace['model']), self.trace)
        for index, field, value, message in ((1, 'prerequisite_owned', True, 'ownership transition'),
                                            (6, 'energy', 70, 'exactly 24 credits'),
                                            (5, 'cost', 23, 'native quote'),
                                            (10, 'models', contract.SIMPLE, 'activation changed')):
            with self.subTest(field=field):
                altered = deepcopy(self.events)
                altered[index][field] = value
                with self.assertRaisesRegex(ProtocolError, message):
                    contract.normalize(altered, self.points, self.trace['model'])
        with self.assertRaisesRegex(ProtocolError, 'chronology changed'):
            contract.normalize(self.events[:6] + self.events[7:], self.points, self.trace['model'])


if __name__ == '__main__':
    unittest.main()
