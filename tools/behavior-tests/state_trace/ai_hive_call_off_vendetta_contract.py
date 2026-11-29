"""Validate the original Call Off Vendetta Truce and refusal alternatives."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_joint_attack_contract as joint
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-call-off-vendetta.json'
DOCUMENT = SOURCE.parent / 'ai-hive-call-off-vendetta-contract.md'
TREATY_RECORD = prefix.ACCEPTANCE_RECORD
PROFILE = 'ai-hive-call-off-vendetta-v1'
SIZE = hive.SIZE
VARIANTS = {'plain-vendetta': 0x18, 'extra-word': 0x58}
REQUEST_LABEL = 'CALL OFF YOUR VENDETTA AGAINST MY FRIEND'
FURTHER_WITH_REQUEST = [*gift.FURTHER[:2], ('call-off-vendetta', REQUEST_LABEL), gift.FURTHER[-1]]
BRANCH_REPLIES = {
    'plain-vendetta': [(138, 'PLEDGE TRUCE'), (158, 'PROVOST ZAKHAROV')],
    'extra-word': [(138, 'ACCEPTED PAYMENT'), (158, 'FULFILL MY CONTRACT')],
}
PLEDGE_REPLY_WORDS = [0x04000018, 0x00000018]
POST_PLEDGE_WORDS = [0x0400000A, 0x0000000A]


def declarations(branch):
    return [
        {'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': word}
        for owner, peer, word in ((1, 3, 0x0A), (3, 1, 0x0A), (2, 3, VARIANTS[branch]), (3, 2, 0x18))
    ]


def dialog(choices, selected, topics):
    return {'choices': choices, 'selected': selected, 'topics': topics}


COMMON = {
    'treaty-further-business': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'declared-third-party-readback': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'proposal-selected': dialog(gift.FURTHER, 1, prefix.FURTHER_TOPIC),
    'proposal-menu': dialog(joint.PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'refreshed-further-business': dialog(FURTHER_WITH_REQUEST, 0, prefix.FURTHER_TOPIC),
    'call-off-selected': dialog(FURTHER_WITH_REQUEST, 2, prefix.FURTHER_TOPIC),
    'target-list': dialog(joint.TARGETS, 0, [(138, REQUEST_LABEL)]),
}
INPUTS = {
    'proposal-selected': ('Down',),
    'proposal-menu': ('Return',),
    'refreshed-further-business': ('Return',),
    'call-off-selected': ('Down', 'Down'),
    'target-list': ('Return',),
    'hive-reply': ('Return',),
    'post-reply-further-business': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = ['treaty-further-business', 'declared-third-party-readback', *INPUTS]


def presentation(phase, branch):
    if phase == 'hive-reply':
        return dialog([], None, BRANCH_REPLIES[branch])
    if phase == 'post-reply-further-business':
        choices = gift.FURTHER if branch == 'plain-vendetta' else FURTHER_WITH_REQUEST
        return dialog(choices, 0, prefix.FURTHER_TOPIC)
    return COMMON[phase]


def projection(state):
    excluded = {'diplomacy', 'call_off_presentation', 'call_off_vendetta'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state, branch):
    view, native = state['call_off_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase != 'returned-to-map'
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (native['session'], native['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active or geometry['commlink_widgets']):
        raise ProtocolError('Original Call Off Vendetta portrait or viewport differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Call Off Vendetta map closure geometry differs')
        return

    spec = presentation(phase, branch)
    choices = paint['choices']
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if choices:
        visible.add('dialog-0/choice-list')
    if phase == 'target-list':
        visible.add('dialog-0/cancel')
        if (paint['ok'] != [211, 505, 509, 525] or paint['cancel'] != [513, 505, 811, 525]
                or paint['cancel'] != rows['dialog-0/cancel']['viewport_bounds']
                or (rows['dialog-0/cancel']['registry_index'], rows['dialog-0/ok']['registry_index']) != (0, 1)):
            raise ProtocolError('Original Call Off Vendetta separate target buttons differ')
    if (native['peer_slot'] != 2 or geometry['native_list'] != expected
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != 'HIVE - NONCOMMITTAL' or paint['status']['label'] != 'TREATY'
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Call Off Vendetta measured reply, controls or native selection differ')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Call Off Vendetta portrait and native registration differ')
    for index, row in enumerate(choices):
        if (row['index'] != index or not hive.inside(row['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original Call Off Vendetta registered choices and painted geometry differ')


def normalize(points, fixture):
    branch = fixture['variant']
    if (fixture['profile'] != PROFILE or branch not in VARIANTS or fixture['target'] != 'player:3'
            or fixture['third_party_relations'] != declarations(branch)
            or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Call Off Vendetta changed its declared alternative or checkpoint plan')
    initial = points[0]['state']
    relationships = initial['diplomacy']['relationships']
    if (prefix.bilateral(relationships) != [prefix.TREATY] * 2 or joint.target_relations(relationships) != [0, 0]
            or initial['ecology_ownership'] != {'native_mask': 2}
            or initial['map_knowledge']['visible_tile_count_by_player'] != [21] * 7):
        raise ProtocolError('Original Call Off Vendetta needs the stock Treaty checkpoint and all-player visibility')

    for index, point in enumerate(points):
        phase, state = point['id'], point['state']
        check_presentation(phase, state, branch)
        if (projection(state) != projection(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER):
            raise ProtocolError(f'Original Call Off Vendetta changed unrelated actors, research or tile knowledge at {phase}')
        expected = deepcopy(relationships)
        if index:
            for row in declarations(branch):
                owner, peer = f"player:{row['from']}", row['to']
                if expected[owner]['status'][peer] != row['prior_status']:
                    raise ProtocolError('Original Call Off Vendetta fixture began from an undeclared status')
                expected[owner]['status'][peer] = row['initial_status']
        if index >= PHASES.index('refreshed-further-business'):
            expected['player:2']['patience'][1] = 1
        if phase in ('post-reply-further-business', 'returned-to-map'):
            expected['player:2']['patience'][1] = 2
        if branch == 'plain-vendetta' and phase in ('hive-reply', 'post-reply-further-business', 'returned-to-map'):
            pair_words = PLEDGE_REPLY_WORDS if phase == 'hive-reply' else POST_PLEDGE_WORDS
            expected['player:2']['status'][3], expected['player:3']['status'][2] = pair_words
        if phase == 'returned-to-map':
            for owner, peer in prefix.PAIR:
                expected[owner]['status'][peer] = 0x8900020E
        native = state['diplomacy']
        if native['relationships'] != expected or native['peer_slot'] != 2 or native['commlink'] != 0:
            raise ProtocolError(f'Original Call Off Vendetta relationship chronology differs at {phase}')

    end = points[-1]['state']['diplomacy']['relationships']
    return {'variant': branch, 'outcome': 'truce-pledged-vendetta-cleared' if branch == 'plain-vendetta' else 'refusal',
            'hive_and_university_status_words': joint.target_relations(end),
            'gaia_and_hive_status_words': prefix.bilateral(end)}


def compare_cases(rows):
    left, right = [row['output']['checkpoints'] for row in rows]
    stop = PHASES.index('target-list') + 1
    expected = deepcopy(left[:stop])
    for point in expected[1:]:
        point['state']['diplomacy']['relationships']['player:2']['status'][3] = VARIANTS['extra-word']
    if expected != right[:stop]:
        raise ProtocolError('Original Call Off Vendetta alternatives changed the measured common target route')
