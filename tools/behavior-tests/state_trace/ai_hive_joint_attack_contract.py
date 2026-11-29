"""Validate the original Hive's third-party Vendetta for technology."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-joint-attack.json'
DOCUMENT = SOURCE.parent / 'ai-hive-joint-attack-contract.md'
TREATY_RECORD = prefix.ACCEPTANCE_RECORD
PROFILE = 'ai-hive-joint-attack-v1'
SIZE = hive.SIZE
RELATIONS = [
    {'from': 1, 'to': 3, 'prior_status': 0, 'initial_status': 24},
    {'from': 3, 'to': 1, 'prior_status': 0, 'initial_status': 24},
    {'from': 2, 'to': 3, 'prior_status': 0, 'initial_status': 8},
    {'from': 3, 'to': 2, 'prior_status': 0, 'initial_status': 8},
]
HIVE_WAR = [0x80000158, 0x80000118]
PROPOSALS = [*gift.PROPOSALS, ('joint-attack', 'JOINT ATTACK ON MY ENEMY')]
TARGETS = [('university', 'PROVOST ZAKHAROV OF THE UNIVERSITY')]
RESEARCH_PRICE = [('decline-price', 'CLASSIFIED'), ('transmit-research', 'BEGIN TRANSMISSION')]
PRICE_TOPICS = [(138, 'THE UNIVERSITY'), (158, 'MIGHT DO THIS THING'), (178, 'CENTAURI ECOLOGY')]
AFTER = [*gift.prefix_choices(prefix.FOLLOWING[:2]), ('battle-plans', 'COORDINATE OUR BATTLE PLANS'),
         gift.FURTHER[-1]]
COUNTEROFFERS = gift.prefix_choices(prefix.COUNTEROFFERS)


def dialog(choices, selected, topics):
    return {**gift.dialog(choices, selected, topics), 'peer_slot': 2}


PRESENTATION = {
    'treaty-further-business': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'third-party-readback': dialog(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'proposal-selected': dialog(gift.FURTHER, 1, prefix.FURTHER_TOPIC),
    'proposal-menu': dialog(PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'joint-selected': dialog(PROPOSALS, 6, prefix.PROPOSAL_TOPIC),
    'target-list': dialog(TARGETS, 0, [(138, 'PRONOUNCE VENDETTA')]),
    'counteroffer-open': dialog(COUNTEROFFERS, 0, prefix.COUNTEROFFER_TOPIC),
    'price-selected': dialog(COUNTEROFFERS, 2, prefix.COUNTEROFFER_TOPIC),
    'research-price': dialog(RESEARCH_PRICE, 0, PRICE_TOPICS),
    'transmit-selected': dialog(RESEARCH_PRICE, 1, PRICE_TOPICS),
    'hive-accepts-request': dialog([], None, [(138, 'PROVOST ZAKHAROV'), (158, 'FACTION')]),
    'joint-further-business': dialog(AFTER, 0, prefix.FURTHER_TOPIC),
}
INPUTS = {
    'proposal-selected': ('Down',),
    'proposal-menu': ('Return',),
    'joint-selected': ('Down',) * 6,
    'target-list': ('Return',),
    'counteroffer-open': ('Return',),
    'price-selected': ('Down', 'Down'),
    'research-price': ('Return',),
    'transmit-selected': ('Down',),
    'hive-accepts-request': ('Return',),
    'joint-further-business': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = ['treaty-further-business', 'third-party-readback', *INPUTS]


def projection(state):
    excluded = {'diplomacy', 'research', 'ecology_ownership', 'attack_presentation', 'hive_joint_attack'}
    return {key: value for key, value in state.items() if key not in excluded}


def target_relations(relationships):
    return [relationships['player:2']['status'][3], relationships['player:3']['status'][2]]


def check_presentation(phase, state):
    view, diplomacy = state['attack_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or (diplomacy['session'], diplomacy['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active or geometry['commlink_widgets']):
        raise ProtocolError('Original Hive attack request portrait root, native session or viewport differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive attack request map closure geometry differs')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if spec['choices']:
        visible.add('dialog-0/choice-list')
    if phase == 'target-list':
        visible.add('dialog-0/cancel')
        if (rows['dialog-0/cancel']['registry_index'], rows['dialog-0/ok']['registry_index']) != (0, 1):
            raise ProtocolError('Original Hive target controls changed native registry order')
        if (paint['cancel'] != rows['dialog-0/cancel']['viewport_bounds']
                or paint['cancel'] != [513, 505, 811, 525] or paint['ok'] != [211, 505, 509, 525]):
            raise ProtocolError('Original Hive target list separate OK and Cancel positions differ')
    if (diplomacy['peer_slot'] != spec['peer_slot'] or geometry['native_list'] != expected
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != spec['title'] or paint['status']['label'] != 'TREATY'
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Hive attack request painted roles or native choice differs')
    if (paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive attack request portrait and registered geometry differ')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive attack request choice geometry differs')


def normalize(points, fixture):
    if (fixture['profile'] != PROFILE or fixture['third_party_relations'] != RELATIONS
            or fixture['target'] != 'player:3' or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Hive attack request fixture or checkpoint sequence differs')
    initial = points[0]['state']
    relations = initial['diplomacy']['relationships']
    if (prefix.bilateral(relations) != [prefix.TREATY] * 2 or target_relations(relations) != [0, 0]
            or [relations[f'player:{slot}']['energy'] for slot in (1, 2, 3)] != [11, 10, 10]
            or initial['research']['player:1']['owned_tech_ids'] != [6]
            or initial['research']['player:2']['owned_tech_ids'] != [43]
            or initial['map_knowledge']['visible_tile_count_by_player'] != [21] * 7):
        raise ProtocolError('Original Hive attack request needs the verified stock Treaty and research state')
    at_acceptance = PHASES.index('hive-accepts-request')
    for index, point in enumerate(points):
        phase, state = point['id'], point['state']
        check_presentation(phase, state)
        native = state['diplomacy']
        if (projection(state) != projection(initial) or state['turn'] != 1 or native['peer_slot'] != 2 or native['commlink'] != 0
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER
                or set(native['relationships']) != prefix.bloom.ROSTER or set(state['research']) != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive attack request lost stationary all-player world or map knowledge')
        expected = deepcopy(relations)
        wanted_research = deepcopy(initial['research'])
        if index:
            for entry in RELATIONS:
                owner, peer = f"player:{entry['from']}", entry['to']
                if expected[owner]['status'][peer] != entry['prior_status']:
                    raise ProtocolError('Original Hive attack request third-party fixture began from undesignated words')
                expected[owner]['status'][peer] = entry['initial_status']
        if index >= at_acceptance:
            expected['player:2']['status'][1] = 0x0100028E
            expected['player:2']['status'][3], expected['player:3']['status'][2] = HIVE_WAR
            expected['player:2']['native_counter'][3] = 50
            wanted_research['player:2']['owned_tech_ids'] = [6, 43]
        if phase in ('joint-further-business', 'returned-to-map'):
            expected['player:2']['patience'][1] = 1
        if phase == 'returned-to-map':
            expected['player:1']['status'][2] = 0x8900020E
            expected['player:2']['status'][1] = 0x8900028E
        if native['relationships'] != expected:
            raise ProtocolError(f'Original Hive attack request relationship fields differed at {phase}')
        if (state['research'] != wanted_research
                or state['ecology_ownership'] != {'native_mask': 6 if index >= at_acceptance else 2}):
            raise ProtocolError(f'Original Hive attack request technology payment changed at {phase}')

    end = points[-1]['state']['diplomacy']['relationships']
    return {'target': fixture['target'], 'tendered_technology': 6, 'owner_mask_transition': [2, 6],
            'hive_and_target_status_words': target_relations(end), 'gaia_and_hive_status_words': prefix.bilateral(end),
            'hive_to_target_native_counter': end['player:2']['native_counter'][3]}
