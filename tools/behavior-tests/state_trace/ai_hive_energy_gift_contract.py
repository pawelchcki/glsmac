"""Validate the original post-Treaty Hive energy gift trace."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-energy-gift.json'
DOCUMENT = SOURCE.parent / 'ai-hive-energy-gift-contract.md'
ACCEPTANCE_RECORD = prefix.ACCEPTANCE_RECORD
PROFILE = 'ai-hive-energy-gift-v1'
SIZE = hive.SIZE
GRANT = {'owner': 'player:1', 'before': 11, 'after': 100}
AMOUNT = 25


def dialog(choices, selected, topics, title='HIVE - NONCOMMITTAL'):
    return {'choices': choices, 'selected': selected, 'topics': topics, 'title': title}


def prefix_choices(ids):
    return [(identity, prefix.CHOICE_WORDS[identity]) for identity in ids]


FURTHER = prefix_choices(prefix.FURTHER)
PROPOSALS = prefix_choices(prefix.PROPOSALS)
OFFERS = [
    ('cancel', 'NEVER MIND'),
    ('some-research', 'SOME OF MY VALUABLE RESEARCH DATA'),
    ('all-research', 'ALL OF MY RESEARCH DATA'),
    ('energy-credits', 'MODEST SUM OF ENERGY CREDITS'),
]
AMOUNTS = [(f'amount-{value}', str(value)) for value in (100, 50, 25, 0)]
AMOUNT_QUESTION = [(138, 'WHAT MANNER OF SUM ARE WE TALKING ABOUT')]
PRESENTATION = {
    'treaty-further-business': dialog(FURTHER, 0, prefix.FURTHER_TOPIC),
    'gift-funds-readback': dialog(FURTHER, 0, prefix.FURTHER_TOPIC),
    'proposal-selected': dialog(FURTHER, 1, prefix.FURTHER_TOPIC),
    'proposal-menu': dialog(PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'gift-selected': dialog(PROPOSALS, 1, prefix.PROPOSAL_TOPIC),
    'gift-open': dialog(OFFERS, 0, []),
    'credits-selected': dialog(OFFERS, 3, []),
    'credit-amounts': dialog(AMOUNTS, 0, AMOUNT_QUESTION),
    'amount-selected': dialog(AMOUNTS, 2, AMOUNT_QUESTION),
    'gift-accepted': dialog(prefix_choices(prefix.FOLLOWING), 0, prefix.FURTHER_TOPIC),
}
INPUTS = {
    'proposal-selected': ('Down',),
    'proposal-menu': ('Return',),
    'gift-selected': ('Down',),
    'gift-open': ('Return',),
    'credits-selected': ('Down', 'Down', 'Down'),
    'credit-amounts': ('Return',),
    'amount-selected': ('Down', 'Down'),
    'gift-accepted': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = ['initial-known-contact', 'treaty-further-business', 'gift-funds-readback', *INPUTS]


def physical(state):
    excluded = {'diplomacy', 'gift_presentation', 'energy_gift'}
    return {key: value for key, value in state.items() if key not in excluded}


def credits(relationships):
    return [relationships[owner]['energy'] for owner, _ in prefix.PAIR]


def check_presentation(phase, state):
    view, diplomacy = state['gift_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (diplomacy['session'], diplomacy['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original Hive gift portrait root, native session or viewport differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None or geometry['commlink_widgets']
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive gift did not return to its measured Commlink map control')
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
        raise ProtocolError('Original Hive gift choice stack, measured highlight or reply differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive gift painted modal and registered controls disagree')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive gift choice bounds do not match their native list')


def check_relationships(states):
    initial = states['initial-known-contact']['diplomacy']['relationships']
    baseline = states['treaty-further-business']['diplomacy']['relationships']
    if (prefix.bilateral(initial) != [8, 8] or prefix.bilateral(baseline) != [prefix.TREATY] * 2
            or credits(baseline) != [GRANT['before'], 10]
            or baseline['player:2']['friction'][1] != 7):
        raise ProtocolError('Original Hive gift requires the proven Commlink, Treaty and stock treasuries')
    for phase in PHASES[2:]:
        expected = deepcopy(baseline)
        expected['player:1']['energy'] = GRANT['after']
        if phase in ('gift-accepted', 'returned-to-map'):
            expected['player:1']['energy'] -= AMOUNT
            expected['player:2']['energy'] += AMOUNT
            expected['player:2']['friction'][1] = 6
        if phase == 'returned-to-map':
            for owner, peer in prefix.PAIR:
                expected[owner]['status'][peer] = 0x8900020E
        native = states[phase]['diplomacy']
        if native['relationships'] != expected or native['peer_slot'] != 2 or native['commlink'] != 0:
            raise ProtocolError(f'Original Hive gift treasury, relationship or live peer differs at {phase}')


def normalize(points, fixture):
    if (fixture['profile'] != PROFILE or fixture['contact_words'] != [8, 8]
            or fixture['gaian_treasury_fixture'] != GRANT or fixture['gift_amount'] != AMOUNT
            or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Hive gift fixture or checkpoint sequence differs')
    states = {point['id']: point['state'] for point in points}
    initial = states['initial-known-contact']
    for phase, state in states.items():
        if (physical(state) != physical(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or set(state['diplomacy']['relationships']) != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive gift lost the stationary all-player world')
        check_presentation(phase, state)
    check_relationships(states)
    before = states['amount-selected']['diplomacy']['relationships']
    accepted = states['gift-accepted']['diplomacy']['relationships']
    returned = states['returned-to-map']['diplomacy']['relationships']
    return {'amount': AMOUNT, 'treasuries_before': credits(before), 'treasuries_accepted': credits(accepted),
            'hive_friction_toward_gaians': [before['player:2']['friction'][1], accepted['player:2']['friction'][1]],
            'treaty_status_words': prefix.bilateral(returned)}
