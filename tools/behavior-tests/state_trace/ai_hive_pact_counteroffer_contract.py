"""Validate the original Hive Pact counteroffer and alternative reply outcomes."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-pact-counteroffer.json'
DOCUMENT = SOURCE.parent / 'ai-hive-pact-counteroffer-contract.md'
ACCEPTANCE_RECORD = SOURCE.parents[1] / 'ui/observations/smacx-gog-2.0-hive-treaty-acceptance.json'
PROFILE = 'ai-hive-pact-counteroffer-v1'
SIZE = hive.SIZE
FURTHER = ['end-call', 'make-proposal', 'protest-territory']
PROPOSALS = ['cancel', 'offer-gift', 'request-pact', 'request-research', 'request-frequencies', 'request-credits']
COUNTEROFFERS = ['cancel', 'offer-goodwill', 'name-price', 'threaten', 'offer-research', 'offer-credits']
CHOICE_WORDS = {
    'end-call': 'FINISHED HERE',
    'make-proposal': 'PROPOSAL TO MAKE',
    'protest-territory': 'VIOLATED MY TERRITORY',
    'cancel': 'NEVER MIND',
    'offer-gift': 'SMALL TOKEN',
    'request-pact': 'PACT OF BROTHERHOOD',
    'request-research': 'ACCESS TO YOUR RESEARCH DATA',
    'request-frequencies': 'COMMLINK FREQUENCIES',
    'request-credits': 'URGENT NEED OF ENERGY CREDITS',
    'offer-goodwill': 'MY GOODWILL AND FRIENDSHIP',
    'name-price': 'NAME YOUR PRICE',
    'threaten': 'REFRAIN FROM CRUSHING YOU LIKE A BUG',
    'offer-research': 'MY VALUABLE RESEARCH DATA',
    'offer-credits': 'MODEST SUM OF ENERGY CREDITS',
}
COMMON = ['initial-known-contact', 'treaty-further-business', 'proposal-selected', 'proposal-menu', 'pact-selected',
          'counteroffer-open']
PAIR = (('player:1', 2), ('player:2', 1))
TREATY = 0x100020E


def dialog(choices, selected, topics, status='TREATY', title='HIVE - NONCOMMITTAL'):
    return dict(choices=choices, selected=selected, topics=topics, status=status, title=title)


FURTHER_TOPIC = [(138, 'HAVE YOU ANY FURTHER BUSINESS')]
PROPOSAL_TOPIC = [(138, 'WHAT DO YOU DESIRE FROM ME')]
COUNTEROFFER_TOPIC = [(138, 'WHAT DO YOU OFFER IN RETURN')]
PRESENTATION = {
    'treaty-further-business': dialog(FURTHER, 0, FURTHER_TOPIC),
    'proposal-selected': dialog(FURTHER, 1, FURTHER_TOPIC),
    'proposal-menu': dialog(PROPOSALS, 0, PROPOSAL_TOPIC),
    'pact-selected': dialog(PROPOSALS, 2, PROPOSAL_TOPIC),
    'counteroffer-open': dialog(COUNTEROFFERS, 0, COUNTEROFFER_TOPIC),
    'goodwill-selected': dialog(COUNTEROFFERS, 1, COUNTEROFFER_TOPIC),
    'threat-selected': dialog(COUNTEROFFERS, 3, COUNTEROFFER_TOPIC),
}


FOLLOWING = ['end-call', 'another-proposal', 'protest-territory']
CHOICE_WORDS['another-proposal'] = 'ANOTHER PROPOSAL'
PRESENTATION.update({
    'goodwill-response': dialog([], None, [(138, 'NOT INTERESTED UNDER THOSE TERMS')]),
    'goodwill-further-business': dialog(FOLLOWING, 0, FURTHER_TOPIC),
    'threat-response': dialog([], None, [(138, 'IS THAT A THREAT'), (158, 'VENDETTA AND HAVE DONE WITH IT')],
                              title='HIVE - AMBIVALENT'),
    'threat-farewell': dialog([], None, [(138, 'YANG OUT')], title='HIVE - AMBIVALENT'),
})
BRANCHES = {
    'goodwill': ['goodwill-selected', 'goodwill-response', 'goodwill-further-business', 'returned-to-map'],
    'threat': ['threat-selected', 'threat-response', 'threat-farewell', 'returned-to-map'],
}


def physical(state):
    excluded = {'diplomacy', 'pact_presentation', 'pact_counteroffer'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state):
    view, diplomacy = state['pact_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (diplomacy['session'], diplomacy['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active):
        raise ProtocolError('Original Hive Pact portrait root, native session or viewport differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None or geometry['commlink_widgets']
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive Pact did not return to its measured Commlink map control')
        return
    spec = PRESENTATION[phase]
    choices = paint['choices']
    expected_list = {'count': len(choices), 'selected': spec['selected']} if choices else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if choices:
        visible.add('dialog-0/choice-list')
    if (diplomacy['peer_slot'] != 2 or geometry['native_list'] != expected_list or geometry['commlink_widgets']
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [row['id'] for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != spec['title'] or paint['status']['label'] != spec['status']
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Hive Pact choice stack, measured highlight or reply differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive Pact painted modal and registered controls disagree')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or choice['label'] != CHOICE_WORDS[choice['id']]
                or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive Pact choice bounds do not match their native list')


def bilateral(relationships):
    return [relationships[owner]['status'][peer] for owner, peer in PAIR]


def check_relationships(states, branch):
    initial = states['initial-known-contact']['diplomacy']['relationships']
    baseline = states['treaty-further-business']['diplomacy']['relationships']
    if bilateral(initial) != [8, 8] or bilateral(baseline) != [TREATY, TREATY]:
        raise ProtocolError('Original Pact fixture lost its common bilateral Commlink and Treaty flags')
    if (baseline['player:2']['friction'][1], baseline['player:2']['patience'][1]) != (7, 0):
        raise ProtocolError('Original Pact fixture lost its baseline Hive relationship counters')
    want = {}
    for phase in COMMON[1:] + BRANCHES[branch][:1]:
        want[phase] = baseline
    for index, phase in enumerate(BRANCHES[branch][1:]):
        relationships = deepcopy(baseline)
        hive_row = relationships['player:2']
        if branch == 'threat':
            hive_row['friction'][1] = 9
            hive_row['patience'][1] = 3 if index == 0 else 4
        elif index:
            hive_row['patience'][1] = 1
        if phase == 'returned-to-map':
            for owner, peer in PAIR:
                relationships[owner]['status'][peer] = 0x8900020E
        want[phase] = relationships
    for phase, expected in want.items():
        if states[phase]['diplomacy']['relationships'] != expected:
            raise ProtocolError(f'Original Hive Pact relationship counters or status differed at {phase}')


def normalize(points, fixture):
    branch = fixture['offer']
    if (fixture['profile'] != PROFILE or branch not in BRANCHES or fixture['contact_words'] != [8, 8]
            or [point['id'] for point in points] != COMMON + BRANCHES[branch]):
        raise ProtocolError('Original Hive Pact lost its declared common route or controlled offer')
    states = {row['id']: row['state'] for row in points}
    initial = states['initial-known-contact']
    for phase, state in states.items():
        if (physical(state) != physical(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != bloom.ROSTER
                or set(state['diplomacy']['relationships']) != bloom.ROSTER
                or {row['owner'] for row in state['units']} != bloom.ROSTER
                or {row['owner'] for row in state['bases']} != bloom.ROSTER):
            raise ProtocolError('Original Hive Pact lost the stationary all-player world')
        check_presentation(phase, state)
    check_relationships(states, branch)
    end = states['returned-to-map']['diplomacy']['relationships']
    return {'offer': branch, 'treaty_status_words': bilateral(end),
            'hive_friction_toward_gaians': end['player:2']['friction'][1],
            'hive_patience_toward_gaians': end['player:2']['patience'][1]}


def compare_cases(rows):
    left, right = [row['output']['checkpoints'] for row in rows]
    if left[:len(COMMON)] != right[:len(COMMON)]:
        raise ProtocolError('Original Hive Pact alternatives changed their identical counteroffer prefix')
