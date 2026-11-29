"""Guard original Battle Plans map exchange, refusal and ordinary MY2102 settlement."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_gift_pact_contract as pact
from state_trace import ai_hive_joint_attack_contract as joint
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-battle-plans.json'
DOCUMENT = SOURCE.parent / 'ai-hive-battle-plans-contract.md'
AGREEMENT_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-joint-attack.json'
PROFILE = 'ai-hive-battle-plans-v1'
SIZE = hive.SIZE
TURN_CLICK = [890, 584]
MAPS = {'map-my2101': 2101, 'map-my2102': 2102}
WARNINGS = ('turn-warning', 'turn-affirmative-selected')
EXCHANGE = [('decline-map-exchange', 'NO NEVER MIND'), ('accept-map-exchange', 'YES')]
OFFER = [(138, 'TO COORDINATE OUR BATTLE PLANS'), (158, 'WORLD MAP INFORMATION')]
DEFERRED = [(138, 'NOT PREPARED TO COORDINATE'), (158, 'PERHAPS')]
PRESENTATION = {
    'joint-further-business': {'choices': joint.AFTER, 'selected': 0, 'topics': joint.prefix.FURTHER_TOPIC, 'peer': 2},
    'battle-plans-selected': {'choices': joint.AFTER, 'selected': 2, 'topics': joint.prefix.FURTHER_TOPIC, 'peer': 2},
    'map-exchange-offer': {'choices': EXCHANGE, 'selected': 0, 'topics': OFFER, 'peer': 1},
    'map-exchange-selected': {'choices': EXCHANGE, 'selected': 1, 'topics': OFFER, 'peer': 1},
    'maps-shared-plans-deferred': {'choices': [], 'selected': None, 'topics': DEFERRED, 'peer': 1},
    'return-further-business': {'choices': joint.AFTER, 'selected': 0, 'topics': joint.prefix.FURTHER_TOPIC, 'peer': 2},
}
INPUTS = {
    'battle-plans-selected': ('Down', 'Down'),
    'map-exchange-offer': ('Return',),
    'map-exchange-selected': ('Down',),
    'maps-shared-plans-deferred': ('Return',),
    'return-further-business': ('Return',),
    'map-my2101': ('Return',),
    'turn-affirmative-selected': ('Down',),
    'map-my2102': ('Return',),
}
PHASES = [*PRESENTATION, 'map-my2101', *WARNINGS, 'map-my2102']
ROUND_SCOUTS = {
    'player:1': (19, 67, 0, 0),
    'player:2': (1, 3, 2, 3),
    'player:3': (12, 8, 2, 3),
    'player:4': (39, 53, 0, 3),
    'player:5': (35, 19, 0, 6),
    'player:6': (11, 13, 0, 3),
    'player:7': (16, 60, 0, 3),
}


def world(state):
    return {key: state[key] for key in ('turn', 'map', 'players', 'units', 'bases', 'research')}


def check_presentation(phase, state):
    view, native = state['plans_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    if (view['space'], view['size']) != (spatial.VIEWPORT_SPACE, SIZE):
        raise ProtocolError('Original Battle Plans changed its measured viewport')
    if phase in WARNINGS:
        active = 'yes' if phase == 'turn-affirmative-selected' else 'cancel'
        if (geometry is not None or (native['session'], native['modal']) != (0, 1)
                or paint['view'] != 'turn-warning' or paint['title']['label'] != 'OPERATIONS DIRECTOR'
                or {identity for identity, row in paint['choices'].items() if row['selected']} != {active}
                or set(paint['choices']) != {'cancel', 'yes'} or paint['ok']['label']['label'] != 'OK'):
            raise ProtocolError('Original Battle Plans unspent-moves confirmation differs')
        return
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    active = phase in PRESENTATION
    if ((native['session'], native['modal']) != (int(active), int(active))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not active or geometry['commlink_widgets']):
        raise ProtocolError('Original Battle Plans native portrait session differs')
    if not active:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None or geometry['focused_widget']['id'] != 'commlink'
                or paint['session'] != 'map' or paint['choices'] or paint['commlink_button'] != geometry['native_commlink_button']
                or paint['calendar']['label'] != f'MISSION YEAR {MAPS[phase]}'
                or paint['turn_complete']['bounds'] != [783, 572, 1016, 595]):
            raise ProtocolError('Original Battle Plans measured map controls or calendar differ')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if spec['choices']:
        visible.add('dialog-0/choice-list')
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if (native['peer_slot'] != spec['peer'] or geometry['native_list'] != wanted
            or geometry['focused_widget']['id'] != 'profile' or paint['session'] != 'dialog'
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]
            or paint['title']['label'] != 'HIVE - NONCOMMITTAL' or paint['status']['label'] != 'TREATY'):
        raise ProtocolError('Original Battle Plans painted choices, reply or native selection differs')
    if paint['ok'] != rows['dialog-0/ok']['viewport_bounds'] or paint['hud_controls'] != geometry['hud_controls']:
        raise ProtocolError('Original Battle Plans painted controls and native registry differ')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Battle Plans choice bounds differ')


def after_round(before, after):
    expected = deepcopy(world(before))
    expected['turn'] = 2
    for row in expected['units']:
        row['x'], row['y'], row['order_code'], row['movement_spent_thirds'] = ROUND_SCOUTS[row['owner']]
    for row in expected['bases']:
        row['resources']['minerals'] += 1
        if row['owner'] not in ('player:1', 'player:2'):
            row['project'] = {'id': 0, 'name': 'colony-pod'}
    expected['research']['player:3']['owned_tech_ids'] = [0, 2]
    if world(after) != expected:
        raise ProtocolError('Original Battle Plans first opposing round world differs')

    relationships = deepcopy(before['diplomacy']['relationships'])
    for slot in (1, 3, 4, 5, 6, 7):
        relationships[f'player:{slot}']['energy'] += 1
    for owner, peer, word in (
        (1, 2, 0x8900000E), (2, 1, 0x8900008E), (2, 3, 0x80000058), (3, 2, 0x80000018),
        (2, 5, 0x80000000), (5, 2, 0x80000000), (3, 4, 0x80000000), (4, 3, 0x80000000),
    ):
        relationships[f'player:{owner}']['status'][peer] = word
    hive_row = relationships['player:2']
    hive_row['friction'][1], hive_row['patience'][1], hive_row['native_counter'][3] = 6, 1, 49
    if after['diplomacy']['relationships'] != relationships or after['diplomacy']['peer_slot'] != 7:
        raise ProtocolError('Original Battle Plans first opposing round relationship fields differ')
    old, new = before['map_knowledge'], after['map_knowledge']
    before_masks, after_masks = pact.expand_masks(old), pact.expand_masks(new)
    counts = [sum(bool(mask & (1 << owner)) for mask in after_masks) for owner in range(1, 8)]
    if (counts != [42, 42, 21, 22, 25, 22, 22] or new['visible_tile_count_by_player'] != counts
            or new['base_visibility'] != old['base_visibility']
            or new['traded_maps_masks_by_player'] != old['traded_maps_masks_by_player']
            or any(was & 6 != now & 6 for was, now in zip(before_masks, after_masks, strict=True))):
        raise ProtocolError('Original Battle Plans first opposing round changed shared map knowledge')


def normalize(points, fixture, prior):
    if (fixture['profile'] != PROFILE or fixture['third_party_relations'] != joint.RELATIONS
            or fixture['target'] != 'player:3' or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Battle Plans fixture or checkpoint sequence differs')
    states = {point['id']: point['state'] for point in points}
    initial = states['joint-further-business']
    prefix = dict(initial)
    prefix['attack_presentation'] = prefix.pop('plans_presentation')
    if prefix != prior or len(initial['players']) != 7:
        raise ProtocolError('Original Battle Plans lost its verified agreement checkpoint')
    original_map = initial['map_knowledge']
    shared_map = states['maps-shared-plans-deferred']['map_knowledge']
    added = pact.check_map(original_map, shared_map)
    cutoff = PHASES.index('maps-shared-plans-deferred')
    for index, (phase, state) in enumerate(states.items()):
        check_presentation(phase, state)
        if state['ecology_ownership'] != {'native_mask': 6} or state['diplomacy']['commlink'] != 0:
            raise ProtocolError('Original Battle Plans lost ecology ownership or settled Commlink state')
        if phase == 'map-my2102':
            after_round(states['map-my2101'], state)
            continue
        expected = deepcopy(initial['diplomacy']['relationships'])
        if phase in ('return-further-business', 'map-my2101', *WARNINGS):
            expected['player:2']['patience'][1] = 2
        if phase in ('map-my2101', *WARNINGS):
            expected['player:1']['status'][2] = 0x8900020E
            expected['player:2']['status'][1] = 0x8900028E
        if (world(state) != world(initial) or state['diplomacy']['relationships'] != expected
                or state['map_knowledge'] != (shared_map if index >= cutoff else original_map)):
            raise ProtocolError(f'Original Battle Plans altered unrelated before-round state at {phase}')
    return {'maps_shared': added, 'followup': 'deferred-without-target', 'visible_tiles_at_exchange': pact.SHARED_MAP,
            'hive_university_counter': [50, 49], 'year': 2102,
            'hive_scout_position': [1, 3], 'university_scout_position': [12, 8]}
