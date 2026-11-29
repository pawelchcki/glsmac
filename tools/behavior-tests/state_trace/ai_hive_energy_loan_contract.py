"""Validate the original post-Treaty Hive energy loan trace."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-energy-loan.json'
DOCUMENT = SOURCE.parent / 'ai-hive-energy-loan-contract.md'
ACCEPTANCE_RECORD = prefix.ACCEPTANCE_RECORD
PROFILE = 'ai-hive-energy-loan-v1'
SIZE = hive.SIZE
GRANT = {'owner': 'player:2', 'before': 10, 'after': 250}
TERMS = {'principal': 83, 'annual_payment': 2, 'years': 100}
COUNTEROFFERS = [(identity, prefix.CHOICE_WORDS[identity]) if identity != 'loan-payments'
                 else (identity, 'GENEROUS SCHEDULE OF LOAN PAYMENTS')
                 for identity in ('cancel', 'loan-payments', 'offer-goodwill', 'name-price', 'threaten', 'offer-research')]
DECISIONS = [('refuse-loan', 'REFUSE LOAN'), ('accept-loan', 'ACCEPT LOAN OF 83 ENERGY CREDITS')]
LOAN_TOPIC = [(138, 'YOUR CREDIT IS GOOD'), (158, '2 CREDITS PER YEAR'), (178, 'FOR 100 YEARS')]
PRESENTATION = {
    'treaty-further-business': gift.dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'loan-funds-readback': gift.dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'proposal-selected': gift.dialog(gift.FURTHER, 1, prefix.FURTHER_TOPIC),
    'proposal-menu': gift.dialog(gift.PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'urgent-energy-selected': gift.dialog(gift.PROPOSALS, 5, prefix.PROPOSAL_TOPIC),
    'counteroffer-open': gift.dialog(COUNTEROFFERS, 0, prefix.COUNTEROFFER_TOPIC),
    'loan-terms-selected': gift.dialog(COUNTEROFFERS, 1, prefix.COUNTEROFFER_TOPIC),
    'loan-offered': gift.dialog(DECISIONS, 0, LOAN_TOPIC),
    'accept-selected': gift.dialog(DECISIONS, 1, LOAN_TOPIC),
    'loan-accepted': gift.dialog(gift.prefix_choices(prefix.FOLLOWING), 0, prefix.FURTHER_TOPIC),
}
INPUTS = {
    'proposal-selected': ('Down',),
    'proposal-menu': ('Return',),
    'urgent-energy-selected': ('Down',) * 5,
    'counteroffer-open': ('Return',),
    'loan-terms-selected': ('Down',),
    'loan-offered': ('Return',),
    'accept-selected': ('Down',),
    'loan-accepted': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = ['initial-known-contact', 'treaty-further-business', 'loan-funds-readback', *INPUTS]


def physical(state):
    excluded = {'diplomacy', 'loan_presentation', 'energy_loan'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state):
    view, diplomacy = state['loan_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (diplomacy['session'], diplomacy['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original Hive loan portrait root, native session or viewport differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None or geometry['commlink_widgets']
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive loan did not return to its measured Commlink map control')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    expected_list = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if spec['choices']:
        visible.add('dialog-0/choice-list')
    if (diplomacy['peer_slot'] != 2 or geometry['native_list'] != expected_list or geometry['commlink_widgets']
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != spec['title'] or paint['status']['label'] != 'TREATY'
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Hive loan choice stack, measured highlight or reply differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive loan painted modal and registered controls disagree')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive loan choice bounds do not match their native list')


def check_relationships(states):
    initial = states['initial-known-contact']['diplomacy']['relationships']
    baseline = states['treaty-further-business']['diplomacy']['relationships']
    if (prefix.bilateral(initial) != [8, 8] or prefix.bilateral(baseline) != [prefix.TREATY] * 2
            or gift.credits(baseline) != [11, GRANT['before']]
            or baseline['player:2']['patience'][1] != 0):
        raise ProtocolError('Original Hive loan requires the proven Commlink, Treaty and stock treasuries')
    for phase in PHASES[2:]:
        expected = deepcopy(baseline)
        expected['player:2']['energy'] = GRANT['after']
        if phase in ('loan-accepted', 'returned-to-map'):
            expected['player:1']['energy'] += TERMS['principal']
            expected['player:2']['energy'] -= TERMS['principal']
            expected['player:2']['patience'][1] = 1
        if phase == 'returned-to-map':
            for owner, peer in prefix.PAIR:
                expected[owner]['status'][peer] = 0x8900020E
        native = states[phase]['diplomacy']
        if native['relationships'] != expected or native['peer_slot'] != 2 or native['commlink'] != 0:
            raise ProtocolError(f'Original Hive loan treasury, relationship or live peer differs at {phase}')


def normalize(points, fixture):
    if (fixture['profile'] != PROFILE or fixture['contact_words'] != [8, 8]
            or fixture['hive_treasury_fixture'] != GRANT or fixture['requested_outcome'] != 'accept-loan'
            or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Hive loan fixture or checkpoint sequence differs')
    states = {point['id']: point['state'] for point in points}
    initial = states['initial-known-contact']
    for phase, state in states.items():
        if (physical(state) != physical(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or set(state['diplomacy']['relationships']) != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive loan lost the stationary all-player world')
        check_presentation(phase, state)
    check_relationships(states)
    before = states['accept-selected']['diplomacy']['relationships']
    accepted = states['loan-accepted']['diplomacy']['relationships']
    returned = states['returned-to-map']['diplomacy']['relationships']
    return {'offered_terms': TERMS, 'treasuries_before': gift.credits(before),
            'treasuries_accepted': gift.credits(accepted),
            'hive_patience_toward_gaians': [before['player:2']['patience'][1], accepted['player:2']['patience'][1]],
            'treaty_status_words': prefix.bilateral(returned)}
