"""Guard the observed outcomes of the incoming original Hive technology expense request."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import first_contact_tech_for_truce_contract as base
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/first-contact-tech-expenses.json'
DOCUMENT = SOURCE.parent / 'first-contact-tech-expenses.md'
PROFILE = 'first-contact-tech-expenses-v1'
SIZE = base.SIZE
TECH = base.TECH
COMMLINK_CLICK = base.COMMLINK_CLICK
COST = 25
REQUEST = [('reject-data-request', 'INVOKE SANCTIONS'), ('transmit-without-expenses', 'SHALL TRANSMIT'),
           ('request-expenses', '25 CREDITS TO COVER MY EXPENSES'), ('counterbarter', 'RECIPROCATE'),
           ('datalinks', 'CONSULT DATALINKS')]
REQUEST_TOPICS = [(138, 'WITHHOLDING'), (158, 'VIOLATION OF THE UN CHARTER')]
CANNOT_AFFORD = [('refuse-unpaid-transfer', 'NO CHECK, NO TECH'), ('allow-unpaid-transfer', 'HAVE IT YOUR WAY')]
COUNTER_REFUSED = [('insist-on-counterbarter', 'STOP WASTING MY TIME'), ('transmit-anyway', 'NEVER MIND')]

TREATY = [(138, 'YOUR IDEALS ARE ADMIRABLE'), (158, 'SHALL WE SIGN A TREATY'), (178, 'OF FRIENDSHIP')]


def dialog(choices, selected, topics, title='HIVE - NONCOMMITTAL', status='NONE'):
    return base.dialog(choices, selected, topics, title=title, status=status)


PRESENTATION = {
    'initial-barter': dialog(base.BARTER, 0, [(198, 'DOCTRINE: LOYALTY'), (218, 'CENTAURI ECOLOGY')]),
    'charter-request': dialog(REQUEST, 0, REQUEST_TOPICS),
    'expenses-highlighted': dialog(REQUEST, 2, REQUEST_TOPICS),
    'counterbarter-highlighted': dialog(REQUEST, 3, REQUEST_TOPICS),
    'cannot-afford': dialog(CANNOT_AFFORD, 0, [(138, 'CANNOT AFFORD YOUR PRICE')]),
    'free-transfer-highlighted': dialog(CANNOT_AFFORD, 1, [(138, 'CANNOT AFFORD YOUR PRICE')]),
    'counterbarter-refused': dialog(COUNTER_REFUSED, 0, [(138, 'CANNOT TRUST YOU WITH THAT INFORMATION')]),
    'treaty-offer': dialog(base.TREATY, 0, TREATY),
    'decline-treaty-highlighted': dialog(base.TREATY, 1, TREATY),
    'further-business': dialog(base.FURTHER, 0, [(138, 'ANY FURTHER BUSINESS')], status='TRUCE'),
}
INPUTS = {
    'charter-request': ('Return',),
    'expenses-highlighted': ('Down', 'Down'),
    'counterbarter-highlighted': ('Down', 'Down', 'Down'),
    'cannot-afford': ('Return',),
    'free-transfer-highlighted': ('Down',),
    'counterbarter-refused': ('Return',),
    'treaty-offer': ('Return',),
    'decline-treaty-highlighted': ('Down',),
    'further-business': ('Return',),
    'returned-to-map': ('Return',),
}
COMMON = ['initial-barter', 'charter-request']
ENDING = ['treaty-offer', 'decline-treaty-highlighted', 'further-business', 'returned-to-map', 'commlink-open']
PHASES = {
    'expenses-then-gift': COMMON + ['expenses-highlighted', 'cannot-afford', 'free-transfer-highlighted'] + ENDING,
    'counterbarter': COMMON + ['counterbarter-highlighted', 'counterbarter-refused'] + ENDING,
}
LIVE_WORDS = {'expenses-then-gift': 0x05010004, 'counterbarter': 0x010004}
CLOSED_WORDS = {'expenses-then-gift': 0xCD01000C, 'counterbarter': 0xC801000C}
SYNC_WORDS = {
    'expenses-then-gift': [0, 0x05000000, 0x05010004, 0x8D01000C, 0xCD01000C],
    'counterbarter': [0, 0x010004, 0x8801000C, 0xC801000C],
}


def check_presentation(phase, state):
    view, native = state['expenses_presentation'], state['diplomacy']
    geo, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geo['popup_widgets'], hive.ROOT)
    active = phase not in ('returned-to-map', 'commlink-open')
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (native['session'], native['modal']) != (int(active), int(active))
            or native['peer_slot'] != 2 or native['commlink'] != 0
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original expenses viewport or native window differs')
    if not active:
        expected = 'map' if phase == 'returned-to-map' else 'commlink'
        if (set(rows) != {hive.ROOT} or geo['native_list'] is not None or paint['view'] != expected
                or paint['commlink_button'] != geo['native_commlink_button']):
            raise ProtocolError('Original expenses map or Commlink control differs')
        if expected == 'map':
            if geo['commlink_widgets'] or geo['focused_widget']['id'] != 'commlink':
                raise ProtocolError('Original expenses map closure left its dialogue open')
            return
        cm = hive.registry(geo['commlink_widgets'], 'commlink-list')
        if (geo['focused_widget']['id'] != 'world-map'
                or cm['commlink-list']['viewport_bounds'] != [886, 357, 1024, 513]
                or cm['council']['viewport_bounds'] != paint['council']
                or not hive.inside(paint['relationship']['bounds'], cm['commlink-list']['viewport_bounds'])
                or paint['relationship']['label'] != 'TRUCE' or paint['peer'] != '1. YANG'):
            raise ProtocolError('Original expenses measured Commlink row differs')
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
        raise ProtocolError('Original expenses measured choice or native focus differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geo['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original expenses portrait and native registration differ')
    for index, row in enumerate(choices):
        if (row['index'] != index or not hive.inside(row['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original expenses painted choice bounds differ')


def normalize(points, fixture, prior):
    branch = fixture['branch']
    if (fixture['profile'] != PROFILE or fixture['reference_case'] != base.PREFIX_CASE
            or fixture['expenses'] != COST or branch not in PHASES
            or [point['id'] for point in points] != PHASES[branch]):
        raise ProtocolError('Original expenses alternative or checkpoint plan differs')
    initial = points[0]['state']
    if {key: initial[key] for key in prior if key != 'contact_ui'} != {
        key: value for key, value in prior.items() if key != 'contact_ui'
    }:
        raise ProtocolError('Original expenses changed the verified incoming barter state')
    relationships = initial['diplomacy']['relationships']
    energy = {player: row['energy'] for player, row in relationships.items()}
    if (initial['turn'] != 1 or {row['id'] for row in initial['players']} != base.prefix.bloom.ROSTER
            or {row['owner'] for row in initial['units']} != base.prefix.bloom.ROSTER
            or {row['owner'] for row in initial['bases']} != base.prefix.bloom.ROSTER
            or initial['map_knowledge']['visible_tile_count_by_player'] != [22, 22, 21, 21, 21, 21, 21]
            or [energy[player] for player in ('player:1', 'player:2')] != [11, 10]
            or [initial['research'][player]['owned_tech_ids'] for player in ('player:1', 'player:2')]
            != [[6], [43]]):
        raise ProtocolError('Original expenses changed its unchanged first-contact fixture')

    for point in points:
        phase, state = point['id'], point['state']
        check_presentation(phase, state)
        expected_contact = deepcopy(initial['contact_locations'])
        closed = phase in ('returned-to-map', 'commlink-open')
        if closed:
            expected_contact['native_encounter_xy'] = [-1, -1]
            expected_contact['commlink_window']['visible'] = phase == 'commlink-open'
        if (base.physical(state) != base.physical(initial) or state['contact_locations'] != expected_contact
                or state['map_knowledge'] != initial['map_knowledge']):
            raise ProtocolError(f'Original expenses changed an actor, tile or retained map at {phase}')
        expected_research = deepcopy(initial['research'])
        donated = branch == 'expenses-then-gift' and phase in ENDING
        if donated:
            expected_research['player:2']['owned_tech_ids'] = [6, 43]
        ownership = state['tech_expenses']
        if (state['research'] != expected_research or ownership['technology_id'] != TECH
                or ownership['ownership_mask'] != (6 if donated else 2)):
            raise ProtocolError(f'Original expenses ownership chronology differs at {phase}')
        expected_relations = deepcopy(relationships)
        word = CLOSED_WORDS[branch] if closed else LIVE_WORDS[branch] if phase in ENDING else 0
        for owner, peer in base.prefix.PAIR:
            expected_relations[owner]['status'][peer] = word
        if state['diplomacy']['relationships'] != expected_relations:
            raise ProtocolError(f'Original expenses treasury or diplomacy differs at {phase}')

    events = points[-1]['state']['tech_expenses']['events']
    verify_events(events, branch)
    return {'response': branch, 'requested_expenses': COST if branch == 'expenses-then-gift' else None,
            'credits_transferred': 0, 'technology_id': TECH,
            'technology_transferred': branch == 'expenses-then-gift', 'closed_relationship': 'TRUCE',
            'closed_pair_status_words': [CLOSED_WORDS[branch]] * 2, 'watched_events': len(events)}


def verify_events(events, branch):
    if (len(events) != 21
            or [event['kind'] for event in events] != ['encounter', 'communicate'] + ['contact-status-write'] * 19
            or any((event['turn'], event['active']) != (1, 1) for event in events)
            or [events[0][field] for field in ('observer', 'peer', 'x', 'y')] != [1, 2, 19, 69]
            or [events[1][field] for field in ('speaker', 'peer', 'option')] != [1, 2, 0]):
        raise ProtocolError('Original expenses encounter or hardware watch differs')
    same_words = []
    for event in events:
        a, b = event['pair_status']
        if a == b and (not same_words or same_words[-1] != a):
            same_words.append(a)
    if same_words != SYNC_WORDS[branch] or events[-1]['pair_status'] != [SYNC_WORDS[branch][-1]] * 2:
        raise ProtocolError('Original expenses directed writes changed order')


def compare_cases(rows):
    expenses, counter = [row['output']['checkpoints'] for row in rows]
    if (expenses[:len(COMMON)] != counter[:len(COMMON)]
            or expenses[-1]['state']['tech_expenses']['events'][:6]
            != counter[-1]['state']['tech_expenses']['events'][:6]):
        raise ProtocolError('Original expenses replies changed their common incoming demand')
