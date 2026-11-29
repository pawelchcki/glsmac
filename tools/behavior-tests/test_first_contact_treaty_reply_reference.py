from copy import deepcopy
from hashlib import sha256
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from state_trace import ai_turn_order_win as executable
from state_trace import first_contact_treaty_reply_contract as contract
from state_trace.schema import validate_reference_output


RECORD = contract.SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-treaty-reply.json'


class IncomingHiveTreatyReplyReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(contract.CASES)
        self.record = read_json(RECORD)
        outputs = validate_observations(self.record, suite)
        self.points, self.states, self.fixtures, self.rows = {}, {}, {}, []
        for case in suite['cases']:
            branch = case['input']['fixture']['reply']
            output = outputs[case['id']]
            validate_reference_output(output, case['input'])
            self.rows.append({'output': output})
            self.points[branch] = output['checkpoints']
            self.states[branch] = {point['id']: point['state'] for point in self.points[branch]}
            self.fixtures[branch] = case['input']['fixture']
        selected = next(row for row in read_json(contract.MAP_RECORD)['observations'] if row['id'] == contract.MAP_ACCEPTANCE)
        self.prior = selected['output']['checkpoints'][-1]['state']

    def test_two_exact_repeats_per_branch_share_the_incoming_offer(self):
        reference = self.record['reference']
        self.assertEqual(self.record['repeat'], 2)
        self.assertEqual(reference['profile'], contract.PROFILE)
        self.assertEqual(reference['executable_sha256'], executable.EXECUTABLE_SHA256)
        self.assertEqual(reference['accepted_map_record_sha256'], sha256(contract.MAP_RECORD.read_bytes()).hexdigest())
        self.assertRegex(reference['adapter_sha256'], r'^[a-f0-9]{64}$')
        self.assertEqual([len(self.points[key]) for key in ('accept', 'refuse')], [6, 5])
        contract.compare_cases(self.rows)
        self.assertEqual(dict(self.fixtures['accept'], reply='refuse'), self.fixtures['refuse'])
        for branch in ('accept', 'refuse'):
            initial = self.states[branch]['ai-treaty-offer']
            self.assertEqual(initial['diplomacy'], self.prior['diplomacy'])
            self.assertEqual(contract.physical(initial), contract.physical(self.prior))
            self.assertEqual(contract.normalize(self.points[branch], self.fixtures[branch], self.prior),
                             self.states[branch]['commlink-open']['incoming_treaty_reply'])

    def test_native_treaty_precedes_commlink_and_the_refusal_preserves_truce(self):
        accept, refuse = [self.states[key] for key in ('accept', 'refuse')]
        for states, phase, word in (
            (accept, 'ai-treaty-offer', 0x01010004),
            (accept, 'accepted-treaty-notice', 0x01000206),
            (accept, 'commerce-notice', 0x01000206),
            (accept, 'accepted-further-business', 0x01000206),
            (refuse, 'refuse-highlighted', 0x01010004),
            (refuse, 'refused-further-business', 0x01010004),
            (accept, 'returned-to-map', 0xC900020E),
            (refuse, 'returned-to-map', 0xC901000C),
        ):
            with self.subTest(phase=phase, word=word):
                native = states[phase]['diplomacy']
                self.assertEqual(contract.prefix.bilateral(native['relationships']), [word] * 2)
                closed = phase == 'returned-to-map'
                self.assertEqual(bool(word & 8), closed)
                self.assertEqual(states[phase]['contact_locations']['native_encounter_xy'], [-1, -1] if closed else [19, 69])

    def test_painted_offer_highlights_and_separate_commerce_acknowledgment(self):
        accept, refuse = [self.states[key] for key in ('accept', 'refuse')]
        for points, phase, index in ((accept, 'ai-treaty-offer', 0), (refuse, 'refuse-highlighted', 1)):
            view = points[phase]['incoming_treaty_presentation']
            self.assertEqual(view['native_geometry']['native_list'], {'count': 2, 'selected': index})
            paint = view['paint']
            self.assertEqual(paint['status'], {'label': 'NONE', 'bounds': [348, 623, 381, 632]})
            self.assertEqual([row['bounds'] for row in paint['choices']], [[211, 305, 808, 325], [211, 327, 808, 347]])
            self.assertEqual([row['index'] for row in paint['choices'] if row['highlighted']], [index])
        notice = accept['commerce-notice']['incoming_treaty_presentation']
        self.assertEqual(notice['paint']['ok'], [211, 454, 811, 474])
        self.assertEqual(notice['paint']['message_frame'], [205, 299, 819, 448])
        self.assertEqual(notice['native_geometry']['focused_widget']['id'], 'world-map-control')
        self.assertEqual([row['id'] for row in notice['native_geometry']['popup_widgets']], ['diplomacy-popup'])
        self.assertNotIn('commerce-notice', refuse)

    def test_original_commlink_visually_distinguishes_treaty_from_truce(self):
        for branch, label, bounds in (
            ('accept', 'TREATY', [974, 369, 1015, 376]), ('refuse', 'TRUCE', [980, 369, 1015, 376]),
        ):
            with self.subTest(branch=branch):
                final = self.states[branch]['commlink-open']
                contact = final['contact_locations']['commlink_window']
                self.assertEqual(contact, {'visible': True, 'bounds': [886, 357, 1024, 513]})
                view = final['incoming_treaty_presentation']
                self.assertEqual(view['paint']['relationship'], {'label': label, 'bounds': bounds})
                self.assertEqual(view['paint']['peer'], '1. YANG')
                self.assertEqual(view['paint']['commlink_button'], [908, 533, 1014, 547])
                self.assertEqual(view['native_geometry']['commlink_widgets'][0]['viewport_bounds'], contact['bounds'])
                self.assertEqual(view['native_geometry']['focused_widget']['id'], 'world-map')

    def test_original_world_and_prior_map_watchpoints_remain_fixed(self):
        for states in self.states.values():
            initial = states['ai-treaty-offer']
            for state in states.values():
                self.assertEqual(contract.physical(state), contract.physical(initial))
                self.assertEqual(len(state['players']), 7)
                self.assertEqual(len(state['units']), 7)
                self.assertEqual(len(state['bases']), 7)
                self.assertEqual(state['map_knowledge']['visible_tile_count_by_player'], [43, 43, 21, 21, 21, 21, 21])
                self.assertEqual(state['map_knowledge']['traded_maps_masks_by_player'], [6, 2, 0, 0, 0, 0, 0])
            ending = states['commlink-open']['incoming_treaty_reply']
            self.assertEqual(ending['retained_map_hardware_events'], len(self.prior['map_exchange']['events']))
            self.assertEqual(ending['retained_map_hardware_events'], 6)

    def test_guards_reject_early_contact_unrelated_state_and_wrong_label(self):
        branch = 'accept'

        def altered(phase, update):
            points = deepcopy(self.points[branch])
            state = next(point['state'] for point in points if point['id'] == phase)
            update(state)
            return contract.normalize(points, self.fixtures[branch], self.prior)

        def invent_early_commlink(state):
            state['diplomacy']['relationships']['player:1']['status'][2] |= 0x8

        def alter_unrelated_world(state):
            state['units'][-1]['x'] += 2

        def change_label(state):
            state['incoming_treaty_presentation']['paint']['relationship']['label'] = 'TRUCE'

        with self.assertRaisesRegex(ProtocolError, 'relationship or encounter chronology'):
            altered('accepted-treaty-notice', invent_early_commlink)
        with self.assertRaisesRegex(ProtocolError, 'changed an actor'):
            altered('returned-to-map', alter_unrelated_world)
        with self.assertRaisesRegex(ProtocolError, 'measured relationship'):
            altered('commlink-open', change_label)
