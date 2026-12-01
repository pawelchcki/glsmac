"""Asset-free checks for the original Hive frequency sale and refusal evidence."""

from copy import deepcopy
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import first_contact_frequency_contract as contract


REFERENCE = contract.SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-frequency.json'


class OriginalHiveFrequencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(contract.CASES)
        cls.record = read_json(REFERENCE)
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.cases = {row['input']['fixture']['reply']: row for row in cls.suite['cases']}

    def trace(self, reply):
        return deepcopy(self.outputs[self.cases[reply]['id']]['checkpoints'])

    def normalize(self, reply, points):
        fixture = self.cases[reply]['input']['fixture']
        terminal = next(point['state']['frequency_transaction'] for point in points if 'frequency_transaction' in point['state'])
        return contract.normalize(points, fixture, terminal['encounter_events'])

    def test_locked_reference_and_both_transactions(self):
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(self.record['reference']['profile'], contract.PROFILE)
        for reply in self.cases:
            trace = self.trace(reply)
            observed = self.normalize(reply, trace)
            terminal = next(point['state']['frequency_transaction'] for point in trace if 'frequency_transaction' in point['state'])
            self.assertEqual(observed, terminal)
        accepted = self.normalize('accept', self.trace('accept'))
        declined = self.normalize('decline', self.trace('decline'))
        self.assertEqual((accepted['quoted_energy'], accepted['paid_energy'], declined['paid_energy']), (10, 10, 0))
        self.assertEqual((accepted['treasuries_after'], declined['treasuries_after']), ([1, 20], [11, 10]))
        self.assertEqual((accepted['gaian_university_status_after'], declined['gaian_university_status_after']), ([8, 8], [0, 0]))
        self.assertEqual(accepted['commlink_contacts'], ['1. YANG', '2. ZAKHAROV'])
        self.assertEqual(declined['commlink_contacts'], ['1. YANG'])

    def test_replies_share_the_exact_original_offer_and_encounter(self):
        accepted, declined = (self.trace(reply) for reply in ('accept', 'decline'))
        self.assertEqual(accepted[:len(contract.COMMON)], declined[:len(contract.COMMON)])
        offer = accepted[len(contract.COMMON) - 1]['state']['contact_ui']['paint']
        self.assertEqual([row['bounds'] for row in offer['choices']], [[211, 305, 808, 325], [211, 327, 808, 347]])
        self.assertEqual([row['highlighted'] for row in offer['choices']], [True, False])

    def test_moving_focus_cannot_charge_the_price(self):
        points = self.trace('accept')
        state = next(point['state'] for point in points if point['id'] == 'acceptance-highlighted')
        state['diplomacy']['relationships']['player:1']['energy'] = 1
        with self.assertRaisesRegex(ProtocolError, 'before acknowledgment'):
            self.normalize('accept', points)

    def test_purchase_requires_both_directions_and_no_charge_on_refusal(self):
        for reply, faction, field, value in (
            ('accept', 'player:3', 'status', [0, 0, 8, 0, 0, 0, 0, 0]),
            ('decline', 'player:1', 'energy', 1),
            ('accept', 'player:7', 'energy', 11),
        ):
            with self.subTest(reply=reply, faction=faction, field=field):
                points = self.trace(reply)
                state = next(point['state'] for point in points if point['id'] == f'{"accepted" if reply == "accept" else "declined"}-frequency')
                state['diplomacy']['relationships'][faction][field] = value
                with self.assertRaisesRegex(ProtocolError, 'directed contact, treasury'):
                    self.normalize(reply, points)

    def test_after_call_commlink_depends_on_the_purchased_contact(self):
        points = self.trace('accept')
        final = points[-1]['state']
        self.assertEqual(final['contact_locations']['native_encounter_xy'], [-1, -1])
        self.assertEqual(final['contact_ui']['paint']['contacts'][1],
                         {'label': '2. ZAKHAROV', 'bounds': [897, 387, 950, 394]})
        final['contact_ui']['paint']['contacts'].pop()
        with self.assertRaisesRegex(ProtocolError, 'painted contact rows'):
            self.normalize('accept', points)

    def test_rejects_missing_painted_highlight_or_changed_terrain(self):
        points = self.trace('accept')
        offer = next(point['state'] for point in points if point['id'] == 'ai-frequency-offer')
        offer['contact_ui']['paint']['choices'][1]['highlighted'] = True
        with self.assertRaisesRegex(ProtocolError, 'painted highlight'):
            self.normalize('accept', points)
        points = self.trace('decline')
        offer = next(point['state'] for point in points if point['id'] == 'declined-frequency')
        offer['map_census']['tile_visibility_sha256'] = '0' * 64
        with self.assertRaisesRegex(ProtocolError, 'changed unrelated world'):
            self.normalize('decline', points)


if __name__ == '__main__':
    unittest.main()
