"""Guard both original Treaty replies from the verified incoming Hive call."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/first-contact-treaty-reply.json'
DOCUMENT = SOURCE.parent / 'first-contact-treaty-reply.md'
MAP_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-map-exchange.json'
MAP_ACCEPTANCE = 'gaian-hive-first-contact-accept-map-exchange'
PROFILE = 'first-contact-treaty-reply-v1'
SIZE = hive.SIZE
COMMLINK_CLICK = [957, 540]
COMMLINK_STATUS = {'accept': 'TREATY', 'refuse': 'TRUCE'}
OFFER_WORD = 0x01010004
LIVE_ACCEPTANCE_WORD = 0x01000206
CLOSED_WORDS = {'accept': 0xC900020E, 'refuse': 0xC901000C}
OFFER_CHOICES = [('accept-treaty', 'VALUABLE FRIEND'), ('refuse-treaty', 'SOCIAL EXPERIMENTS')]
OFFER_TOPICS = [(138, 'YOUR IDEALS ARE ADMIRABLE'), (158, 'SHALL WE SIGN A TREATY'), (178, 'OF FRIENDSHIP')]
ACK_TOPICS = [(138, 'THIS TREATY DEMONSTRATES'), (158, 'ENVIRONMENTAL INITIATIVES'),
              (178, 'TRADE AND COMMERCE'), (198, 'BETWEEN THE GAIANS AND'), (218, 'THE HIVE LAST FOREVER')]


def dialog(choices, selected, topics, title='HIVE - MAGNANIMOUS', status='NONE'):
    return {'choices': choices, 'selected': selected, 'topics': topics, 'title': title, 'status': status}


PRESENTATION = {
    'ai-treaty-offer': dialog(OFFER_CHOICES, 0, OFFER_TOPICS),
    'refuse-highlighted': dialog(OFFER_CHOICES, 1, OFFER_TOPICS),
    'accepted-treaty-notice': dialog([], None, ACK_TOPICS, title='SOCIAL EXPERIMENTS', status='TREATY'),
    'commerce-notice': dialog([], None, [], title='SOCIAL EXPERIMENTS', status='TREATY'),
    'accepted-further-business': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC, status='TREATY'),
    'refused-further-business': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC, status='TRUCE'),
}
INPUTS = {
    'refuse-highlighted': ('Down',),
    'accepted-treaty-notice': ('Return',),
    'commerce-notice': ('Return',),
    'accepted-further-business': ('Return',),
    'refused-further-business': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = {
    'accept': ['ai-treaty-offer', 'accepted-treaty-notice', 'commerce-notice', 'accepted-further-business',
               'returned-to-map', 'commlink-open'],
    'refuse': ['ai-treaty-offer', 'refuse-highlighted', 'refused-further-business', 'returned-to-map', 'commlink-open'],
}


def physical(state):
    excluded = {'diplomacy', 'contact_locations', 'incoming_treaty_presentation', 'incoming_treaty_reply',
                'contact_ui', 'map_exchange'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state, branch):
    view, native = state['incoming_treaty_presentation'], state['diplomacy']
    geo, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geo['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (native['session'], native['modal']) != (int(active), int(active))
            or native['peer_slot'] != 2 or native['commlink'] != 0
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original incoming Treaty viewport or native session differs')
    if not active:
        expected = 'map' if phase == 'returned-to-map' else 'commlink'
        if (set(rows) != {hive.ROOT} or geo['native_list'] is not None or paint['view'] != expected
                or paint['commlink_button'] != geo['native_commlink_button']):
            raise ProtocolError('Original incoming Treaty map closure or Commlink control differs')
        if expected == 'map':
            if geo['commlink_widgets'] or geo['focused_widget']['id'] != 'commlink':
                raise ProtocolError('Original incoming Treaty map closure left a visible popup')
            return
        cm = hive.registry(geo['commlink_widgets'], 'commlink-list')
        if (geo['focused_widget']['id'] != 'world-map'
                or cm['commlink-list']['viewport_bounds'] != [886, 357, 1024, 513]
                or cm['council']['viewport_bounds'] != paint['council']
                or not hive.inside(paint['relationship']['bounds'], cm['commlink-list']['viewport_bounds'])
                or paint['relationship']['label'] != COMMLINK_STATUS[branch] or paint['peer'] != '1. YANG'):
            raise ProtocolError('Original incoming Treaty Commlink measured relationship or native bounds differ')
        return

    spec = PRESENTATION[phase]
    if (paint['title']['label'] != spec['title'] or paint['status']['label'] != spec['status']
            or geo['commlink_widgets']):
        raise ProtocolError('Original incoming Treaty portrait title, status or Commlink visibility differs')
    if phase == 'commerce-notice':
        if (set(rows) != {hive.ROOT} or geo['native_list'] is not None
                or geo['focused_widget']['id'] != 'world-map-control' or paint['view'] != 'commerce-notice'
                or [row['label'] for row in paint['topics']] != ['TREATY WITH THE HIVE', 'COMMERCE']
                or paint['message_frame'] != [205, 299, 819, 448] or paint['ok'] != [211, 454, 811, 474]):
            raise ProtocolError('Original incoming Treaty painted Commerce notice differs')
        return

    choices = paint['choices']
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if choices:
        visible.add('dialog-0/choice-list')
    if (geo['native_list'] != wanted or geo['focused_widget']['id'] != 'profile' or paint['view'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original incoming Treaty reply, native state or painted choice differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geo['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original incoming Treaty portrait and registered controls differ')
    for index, row in enumerate(choices):
        if (row['index'] != index or not hive.inside(row['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original incoming Treaty painted choice bounds differ')


def normalize(points, fixture, prior):
    branch = fixture['reply']
    if (fixture['profile'] != PROFILE or fixture['reference_case'] != MAP_ACCEPTANCE or branch not in PHASES
            or [point['id'] for point in points] != PHASES[branch]):
        raise ProtocolError('Original incoming Treaty alternative or checkpoint sequence differs')
    initial = points[0]['state']
    before = initial['diplomacy']['relationships']
    if (physical(initial) != physical(prior) or initial['diplomacy'] != prior['diplomacy']
            or initial['contact_locations'] != prior['contact_locations']
            or prefix.bilateral(before) != [OFFER_WORD] * 2
            or initial['map_knowledge']['visible_tile_count_by_player'] != [43, 43, 21, 21, 21, 21, 21]):
        raise ProtocolError('Original incoming Treaty changed the accepted first-call offer prefix')

    for point in points:
        phase, state = point['id'], point['state']
        check_presentation(phase, state, branch)
        if (physical(state) != physical(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER):
            raise ProtocolError(f'Original incoming Treaty changed an actor, research or shared map at {phase}')
        expected = deepcopy(before)
        contact = deepcopy(initial['contact_locations'])
        word = OFFER_WORD
        if phase not in ('ai-treaty-offer', 'refuse-highlighted') and branch == 'accept':
            word = LIVE_ACCEPTANCE_WORD
        if phase in ('returned-to-map', 'commlink-open'):
            word = CLOSED_WORDS[branch]
            contact['native_encounter_xy'] = [-1, -1]
            contact['commlink_window']['visible'] = phase == 'commlink-open'
        for owner, peer in prefix.PAIR:
            expected[owner]['status'][peer] = word
        if state['diplomacy']['relationships'] != expected or state['contact_locations'] != contact:
            raise ProtocolError(f'Original incoming Treaty relationship or encounter chronology differs at {phase}')

    return {'reply': branch, 'closed_relationship': COMMLINK_STATUS[branch],
            'closed_pair_status_words': [CLOSED_WORDS[branch]] * 2,
            'visible_tiles_by_player': initial['map_knowledge']['visible_tile_count_by_player'],
            'retained_map_hardware_events': len(prior['map_exchange']['events'])}


def compare_cases(rows):
    accepted, refused = [row['output']['checkpoints'] for row in rows]
    if accepted[0] != refused[0]:
        raise ProtocolError('Original incoming Treaty replies changed the common incoming offer')
