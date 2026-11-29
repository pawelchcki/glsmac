"""Validate the original paired outcomes of the Hive Pact dissolution confirmation."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_gift_pact_contract as pact
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-cancel-pact.json'
DOCUMENT = SOURCE.parent / 'ai-hive-cancel-pact-contract.md'
PACT_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-gift-pact.json'
PROFILE = 'ai-hive-cancel-pact-v1'
PACT_STATUS = 'DIPLOMATIC STATUS: PACT'
PACT_STATUS_BOX = (340, 605, 510, 620)
TREATY_STATUS_BOX = (340, 620, 424, 636)
CONFIRM = [('retain-pact', 'FULL OF DROIDS'), ('dissolve-pact', 'HAD MY FILL')]
QUESTION = [(138, 'NULL AND VOID'), (158, 'YEARS OF FRIENDSHIP')]


def dialogue(choices, selected, topics, disposition='magnanimous', status=PACT_STATUS):
    return {'choices': choices, 'selected': selected, 'topics': topics, 'title': f'HIVE - {disposition.upper()}',
            'status': status, 'status_box': PACT_STATUS_BOX if status == PACT_STATUS else TREATY_STATUS_BOX}


PRESENTATION = {
    'cancel-pact-selected': dialogue(pact.FURTHER_PACT, 2, prefix.FURTHER_TOPIC),
    'cancellation-confirmation': dialogue(CONFIRM, 0, QUESTION),
    'dissolve-selected': dialogue(CONFIRM, 1, QUESTION),
    'retained-reply': dialogue([], None, [(138, 'DROIDS'), (158, 'SOCIAL TRENDS'), (178, 'CAREFUL EYE')]),
    'retained-further-business': dialogue(pact.FURTHER_PACT, 0, prefix.FURTHER_TOPIC),
    'dissolved-reply': dialogue([], None, [(138, 'FALSE PACT SISTER'), (158, 'NEXT WE MEET')],
                               disposition='solicitous', status='TREATY'),
    'operations-notice': {**dialogue([], None, [(138, 'HIVE UNITS HAVE BEEN REMOVED'), (158, 'FROM OUR TERRITORY')],
                                     status='TREATY'), 'title': 'OPERATIONS DIRECTOR'},
    'dissolved-further-business': dialogue(pact.FURTHER_TREATY, 0, prefix.FURTHER_TOPIC,
                                          disposition='solicitous', status='TREATY'),
}
INPUTS = {
    'cancel-pact-selected': ('Down', 'Down'),
    'cancellation-confirmation': ('Return',),
    'retained-reply': ('Return',),
    'retained-further-business': ('Return',),
    'dissolve-selected': ('Down',),
    'dissolved-reply': ('Return',),
    'operations-notice': ('Return',),
    'dissolved-further-business': ('Return',),
    'returned-to-map': ('Return',),
}
BRANCHES = {
    'retain': ['retained-reply', 'retained-further-business', 'returned-to-map'],
    'dissolve': ['dissolve-selected', 'dissolved-reply', 'operations-notice', 'dissolved-further-business', 'returned-to-map'],
}
DISSOLVED = 0x0000020E
DISSOLVED_CLOSED = 0x8800020E
COMMON = ['pact-further-business', 'cancel-pact-selected', 'cancellation-confirmation']


def projection(state):
    excluded = {'diplomacy', 'pact_presentation', 'map_knowledge', 'cancel_pact'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state):
    if phase == 'pact-further-business':
        pact.check_presentation(phase, state)
        return
    view, native = state['pact_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, hive.SIZE)
            or (native['session'], native['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active or geometry['commlink_widgets']):
        raise ProtocolError('Original Hive cancellation viewport, native popup or session differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive cancellation map closure geometry differs')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    expected_list = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if spec['choices']:
        visible.add('dialog-0/choice-list')
    if (native['peer_slot'] != 2 or geometry['native_list'] != expected_list
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != spec['title'] or paint['status']['label'] != spec['status']
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Hive cancellation measured presentation or native choice differs')
    frames = {'top-frame-stroke', 'header-frame', 'message-frame'}
    if phase != 'operations-notice':
        frames.add('portrait-frame')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or set(paint['frames']) != frames
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive cancellation portrait and rendered location differ')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive cancellation choice geometry differs')

def normalize(points, fixture):
    branch = fixture['answer']
    if (fixture['profile'] != PROFILE or fixture['contact_words'] != [8, 8] or branch not in BRANCHES
            or [point['id'] for point in points] != COMMON + BRANCHES[branch]):
        raise ProtocolError('Original Hive Pact cancellation fixture or checkpoint sequence differs')
    initial = points[0]['state']
    relations = initial['diplomacy']['relationships']
    census = initial['map_knowledge']
    if (prefix.bilateral(relations) != [pact.PACT] * 2 or gift.credits(relations) != [11, 10]
            or census['visible_tile_count_by_player'] != pact.SHARED_MAP
            or census['traded_maps_masks_by_player'] != pact.SHARED_WORDS
            or initial['ecology_ownership'] != {'native_mask': 6}
            or (relations['player:2']['friction'][1], relations['player:2']['patience'][1]) != (2, 1)):
        raise ProtocolError('Original Hive Pact cancellation requires the verified Pact and map sharing')
    for point in points:
        phase, state = point['id'], point['state']
        check_presentation(phase, state)
        native = state['diplomacy']
        if (projection(state) != projection(initial) or state['map_knowledge'] != census
                or state['turn'] != 1 or native['peer_slot'] != 2 or native['commlink'] != 0
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER
                or set(native['relationships']) != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive Pact cancellation altered the all-player world or map knowledge')
        word = pact.PACT
        expected = deepcopy(relations)
        if branch == 'dissolve' and phase in BRANCHES['dissolve'][1:]:
            word = DISSOLVED_CLOSED if phase == 'returned-to-map' else DISSOLVED
            if phase in ('dissolved-further-business', 'returned-to-map'):
                expected['player:2']['patience'][1] = 2
        elif phase == 'returned-to-map':
            word = pact.PACT_CLOSED
        for owner, peer in prefix.PAIR:
            expected[owner]['status'][peer] = word
        if native['relationships'] != expected:
            raise ProtocolError(f'Original Hive Pact cancellation relationship fields changed at {phase}')

    end = points[-1]['state']['diplomacy']['relationships']
    return {'answer': branch, 'closed_status_words': prefix.bilateral(end),
            'visible_tiles_by_player': census['visible_tile_count_by_player'],
            'hive_patience_toward_gaians': [1, end['player:2']['patience'][1]]}


def compare_cases(rows):
    retain, dissolve = [row['output']['checkpoints'] for row in rows]
    if retain[:len(COMMON)] != dissolve[:len(COMMON)]:
        raise ProtocolError('Original Hive Pact cancellation alternatives changed the common confirmation')
