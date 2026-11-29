"""Guard the observed replies to Yang's original incoming technology-for-truce demand."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/first-contact-tech-for-truce.json'
DOCUMENT = SOURCE.parent / 'first-contact-tech-for-truce.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-first-contact-active-channel.json'
PREFIX_CASE = 'gaian-first-hive-call-accepts-technology-exchange'
PREFIX_LENGTH = 3
PROFILE = 'first-contact-tech-for-truce-v1'
SIZE = hive.SIZE
TECH = 6
DIRECTED_WORDS = [{'from': a, 'to': b, 'prior_status': 0, 'initial_status': 0x10}
                  for a, b in ((1, 2), (2, 1))]
COMMLINK_CLICK = [957, 540]
COMMLINK_STATUS = {'pledge': 'TRUCE', 'reject': 'TRUCE'}
BARTER = [('decline-barter', 'OUT OF THE QUESTION'), ('accept-barter', 'THAT IS SATISFACTORY'),
          ('datalinks', 'CONSULT THE DATALINKS')]
DEMAND = [('reject-demand', 'DO YOUR WORST'), ('transmit-ecology', 'TRANSMIT DATA ON CENTAURI ECOLOGY'),
          ('datalinks', 'CONSULT DATALINKS')]
PLEDGE = [('pledge-truce', 'SO PLEDGED'), ('reject-pledge', 'SEE THIS THROUGH TO THE BITTER END')]
APOLOGY = [('accept-apology', 'SEE THAT IT DOES NOT HAPPEN AGAIN'), ('refuse-apology', 'SHALL DESTROY YOU')]
TREATY = [('accept-treaty', 'VALUABLE FRIEND'), ('decline-treaty', 'SOCIAL EXPERIMENTS')]
FURTHER = [('finish', 'FINISHED HERE'), ('make-proposal', 'PROPOSAL TO MAKE'), ('leave-territory', 'LEAVE AT ONCE')]
NOTICE = [(138, 'PLEDGE MYSELF'), (138, 'BLOOD TRUCE WITH THE GAIANS')]
TREATY_TOPICS = [(138, 'YOUR IDEALS ARE ADMIRABLE'), (158, 'SHALL WE SIGN A TREATY'), (178, 'OF FRIENDSHIP')]
DEMAND_TOPICS = [(158, 'FOR AN END TO THIS'), (178, 'VENDETTA'), (178, 'RISK TOTAL DESTRUCTION')]


def dialog(choices, selected, topics, title='HIVE - OBSTINATE', status="V'DTTA"):
    return {'choices': choices, 'selected': selected, 'topics': topics, 'title': title, 'status': status}


PRESENTATION = {
    'opened-hostile-channel': dialog([], None, [(138, 'LADY DEIRDRE'), (158, 'OFFER GREETINGS')]),
    'initial-barter': dialog(BARTER, 0, [(198, 'DOCTRINE: LOYALTY'), (218, 'CENTAURI ECOLOGY')]),
    'ai-tech-demand': dialog(DEMAND, 0, DEMAND_TOPICS),
    'transmit-highlighted': dialog(DEMAND, 1, DEMAND_TOPICS),
    'blood-truce-offer': dialog(PLEDGE, 0, [(138, 'WILLING TO PLEDGE BLOOD TRUCE')]),
    'free-truce-offer': dialog(APOLOGY, 0, [(158, 'PLEDGE BLOOD TRUCE AND MAKE AMENDS')]),
    'accepted-blood-truce': dialog([], None, NOTICE, title='HIVE - NONCOMMITTAL', status='TRUCE'),
    'subsequent-treaty-offer': dialog(TREATY, 0, TREATY_TOPICS, title='HIVE - NONCOMMITTAL', status='TRUCE'),
    'decline-subsequent-treaty': dialog(TREATY, 1, TREATY_TOPICS, title='HIVE - NONCOMMITTAL', status='TRUCE'),
    'further-business': dialog(FURTHER, 0, [(138, 'ANY FURTHER BUSINESS')], title='HIVE - NONCOMMITTAL',
                               status='TRUCE'),
}
INPUTS = {
    'opened-hostile-channel': ('Return',),
    'initial-barter': ('Escape',),
    'ai-tech-demand': ('Return',),
    'transmit-highlighted': ('Down',),
    'blood-truce-offer': ('Return',),
    'free-truce-offer': ('Return',),
    'accepted-blood-truce': ('Return',),
    'subsequent-treaty-offer': ('Escape',),
    'decline-subsequent-treaty': ('Down',),
    'further-business': ('Return',),
    'returned-to-map': ('Return',),
}
COMMON = ['declared-vendetta', 'opened-hostile-channel', 'initial-barter', 'ai-tech-demand']


def physical(state):
    return {key: state[key] for key in ('turn', 'map', 'players', 'units', 'bases')}


def check_presentation(phase, state, branch):
    view, native = state['tech_truce_presentation'], state['diplomacy']
    geo, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geo['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (native['session'], native['modal']) != (int(active), int(active))
            or native['peer_slot'] != 2 or native['commlink'] != 0
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original technology-for-truce portrait or native session differs')
    if not active:
        expected = 'map' if phase == 'returned-to-map' else 'commlink'
        if (set(rows) != {hive.ROOT} or geo['native_list'] is not None or paint['view'] != expected
                or paint['commlink_button'] != geo['native_commlink_button']):
            raise ProtocolError('Original technology-for-truce map or Commlink control differs')
        if expected == 'map':
            if geo['commlink_widgets'] or geo['focused_widget']['id'] != 'commlink':
                raise ProtocolError('Original technology-for-truce map closure left a visible popup')
            return
        cm = hive.registry(geo['commlink_widgets'], 'commlink-list')
        if (geo['focused_widget']['id'] != 'world-map'
                or cm['commlink-list']['viewport_bounds'] != [886, 357, 1024, 513]
                or cm['council']['viewport_bounds'] != paint['council']
                or not hive.inside(paint['relationship']['bounds'], cm['commlink-list']['viewport_bounds'])
                or paint['relationship']['label'] != COMMLINK_STATUS[branch] or paint['peer'] != '1. YANG'):
            raise ProtocolError('Original technology-for-truce Commlink row or native bounds differ')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if choices:
        visible.add('dialog-0/choice-list')
    if (paint['title']['label'] != spec['title'] or paint['status']['label'] != spec['status']
            or geo['native_list'] != wanted or geo['focused_widget']['id'] != 'profile' or geo['commlink_widgets']
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([spec['selected']] if choices else [])
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original technology-for-truce text, native focus or painted choice differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geo['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original technology-for-truce portrait and registered controls differ')
    for index, row in enumerate(choices):
        if (row['index'] != index or not hive.inside(row['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original technology-for-truce painted choice bounds differ')


def pair_for(branch, phase):
    return STATUS[branch].get(phase, 0x10)


def accepted_incoming(prior, state):
    declared = deepcopy(prior)
    for direction in DIRECTED_WORDS:
        source = f"player:{direction['from']}"
        target = direction['to']
        row = declared['diplomacy']['relationships'][source]['status']
        if row[target] != direction['prior_status']:
            raise ProtocolError('Original incoming technology-for-truce prior word differs')
        row[target] = direction['initial_status']
    projection = {key: state[key] for key in declared}
    if projection != declared or state['contact_ui']['channel'] != 10:
        raise ProtocolError('Original incoming technology-for-truce changed the verified Channel 10 contact')


def normalize(points, fixture, prior):
    branch = fixture['reply']
    if (fixture['profile'] != PROFILE or fixture['reference_case'] != PREFIX_CASE or branch not in PHASES
            or fixture['directed_words'] != DIRECTED_WORDS or [point['id'] for point in points] != PHASES[branch]):
        raise ProtocolError('Original technology-for-truce alternative or checkpoint sequence differs')
    initial = points[0]['state']
    accepted_incoming(prior, initial)
    before = initial['diplomacy']['relationships']
    if (initial['turn'] != 1 or {row['id'] for row in initial['players']} != prefix.bloom.ROSTER
            or {row['owner'] for row in initial['units']} != prefix.bloom.ROSTER
            or {row['owner'] for row in initial['bases']} != prefix.bloom.ROSTER
            or initial['map_knowledge']['visible_tile_count_by_player'] != [22, 22, 21, 21, 21, 21, 21]
            or [initial['research'][name]['owned_tech_ids'] for name in ('player:1', 'player:2')] != [[6], [43]]
            or [before[name]['energy'] for name in ('player:1', 'player:2')] != [11, 10]):
        raise ProtocolError('Original technology-for-truce experiment changed its seeded world')
    for point in points:
        phase, state = point['id'], point['state']
        if phase != 'declared-vendetta':
            check_presentation(phase, state, branch)
        contact = deepcopy(initial['contact_locations'])
        if phase in ('returned-to-map', 'commlink-open'):
            contact['native_encounter_xy'] = [-1, -1]
            contact['commlink_window']['visible'] = phase == 'commlink-open'
        if (physical(state) != physical(initial) or state['contact_locations'] != contact
                or state['map_knowledge'] != initial['map_knowledge']):
            raise ProtocolError(f'Original technology-for-truce changed an actor, tile or location at {phase}')
        expected_research = deepcopy(initial['research'])
        paid = branch == 'pledge' and PHASES[branch].index(phase) >= PHASES[branch].index('blood-truce-offer')
        if paid:
            expected_research['player:2']['owned_tech_ids'] = [6, 43]
        ownership = state['technology_for_truce']
        if (state['research'] != expected_research or ownership['technology_id'] != TECH
                or ownership['ownership_mask'] != (6 if paid else 2)):
            raise ProtocolError(f'Original technology-for-truce ownership chronology differs at {phase}')
        expected_relations = deepcopy(before)
        word = pair_for(branch, phase)
        for owner, peer in prefix.PAIR:
            expected_relations[owner]['status'][peer] = word
        if state['diplomacy']['relationships'] != expected_relations:
            raise ProtocolError(f'Original technology-for-truce diplomatic chronology differs at {phase}')

    events = points[-1]['state']['technology_for_truce']['events']
    verify_events(events, branch)
    return {'reply': branch, 'technology_id': TECH, 'transferred': branch == 'pledge',
            'closed_relationship': COMMLINK_STATUS[branch], 'closed_pair_status_words': [STATUS[branch]['commlink-open']] * 2,
            'watched_events': len(events)}


def compare_cases(rows):
    paid, free = [row['output']['checkpoints'] for row in rows]
    if (paid[:len(COMMON)] != free[:len(COMMON)]
            or paid[-1]['state']['technology_for_truce']['events'][:6]
            != free[-1]['state']['technology_for_truce']['events'][:6]):
        raise ProtocolError('Original technology-for-truce replies changed their common incoming demand')


ENDING = ['accepted-blood-truce', 'subsequent-treaty-offer', 'decline-subsequent-treaty', 'further-business',
          'returned-to-map', 'commlink-open']
PHASES = {
    'pledge': COMMON + ['transmit-highlighted', 'blood-truce-offer'] + ENDING,
    'reject': COMMON + ['free-truce-offer'] + ENDING,
}
STATUS = {
    'pledge': {'blood-truce-offer': 0x05000010, 'accepted-blood-truce': 0x05000204,
               'subsequent-treaty-offer': 0x05010204, 'decline-subsequent-treaty': 0x05010204,
               'further-business': 0x05010204, 'returned-to-map': 0xCD01020C, 'commlink-open': 0xCD01020C},
    'reject': {'accepted-blood-truce': 0x0204, 'subsequent-treaty-offer': 0x010204,
               'decline-subsequent-treaty': 0x010204, 'further-business': 0x010204,
               'returned-to-map': 0xC801020C, 'commlink-open': 0xC801020C},
}
SYNC_WORDS = {
    'pledge': [0, 0x05000010, 0x05000000, 0x05000204, 0x05010204, 0x8D01020C, 0xCD01020C],
    'reject': [0, 0x10, 0, 0x0204, 0x010204, 0x8801020C, 0xC801020C],
}


def verify_events(events, branch):
    if (len(events) != 27 or
            [event['kind'] for event in events] != ['encounter', 'communicate'] + ['contact-status-write'] * 25
            or any((event['turn'], event['active']) != (1, 1) for event in events)
            or [events[0][field] for field in ('observer', 'peer', 'x', 'y')] != [1, 2, 19, 69]
            or [events[1][field] for field in ('speaker', 'peer', 'option')] != [1, 2, 0]):
        raise ProtocolError('Original technology-for-truce encounter and hardware watch differ')
    same_words = []
    for event in events:
        a, b = event['pair_status']
        if a == b and (not same_words or same_words[-1] != a):
            same_words.append(a)
    if same_words != SYNC_WORDS[branch] or events[-1]['pair_status'] != [SYNC_WORDS[branch][-1]] * 2:
        raise ProtocolError('Original technology-for-truce directed writes changed order')
