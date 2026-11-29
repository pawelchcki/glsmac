"""Validate the original Hive technology gift, Pact, and map-knowledge sequence."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_energy_gift_contract as gift
from state_trace import ai_hive_pact_counteroffer_contract as prefix
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-gift-pact.json'
DOCUMENT = SOURCE.parent / 'ai-hive-gift-pact-contract.md'
PROFILE = 'ai-hive-gift-pact-v1'
TECH = 6
PACT = 0x100020F
PACT_CLOSED = 0x8900020F
SHARED_MAP = [42, 42, 21, 21, 21, 21, 21]
START_MAP = [21] * 7
SHARED_WORDS = [4, 6, 0, 0, 0, 0, 0]
PACT_CHOICE = ('cancel-pact', 'DECLARE OUR PACT OF BROTHERHOOD NULL AND VOID')
FURTHER_PACT = [*gift.prefix_choices(prefix.FOLLOWING[:2]), PACT_CHOICE, gift.FURTHER[-1]]
COUNTEROFFERS = gift.prefix_choices(prefix.COUNTEROFFERS)
FURTHER_TREATY = gift.prefix_choices(prefix.FOLLOWING)
NOTICE_LINES = [(320, 'OUR NEW PACT WITH THE HIVE'), (340, 'MOVE THROUGH HIVE TERRITORY'),
                (360, 'THROUGH OUR TERRITORY'), (380, 'COMMERCE BETWEEN OUR FACTIONS'), (400, 'DOUBLED')]


def dialogue(choices, selected, topics, disposition='noncommittal', status='TREATY'):
    return {**gift.dialog(choices, selected, topics, title=f'HIVE - {disposition.upper()}'), 'status': status}


def solicitous(choices, selected, topics):
    return dialogue(choices, selected, topics, 'solicitous')


def magnanimous(choices, selected, topics):
    return dialogue(choices, selected, topics, 'magnanimous', 'DIPLOMATIC STATUS: PACT')


PRESENTATION = {
    'treaty-further-business': dialogue(gift.FURTHER, 0, prefix.FURTHER_TOPIC),
    'proposal-selected': dialogue(gift.FURTHER, 1, prefix.FURTHER_TOPIC),
    'proposal-menu': dialogue(gift.PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'gift-selected': dialogue(gift.PROPOSALS, 1, prefix.PROPOSAL_TOPIC),
    'gift-categories': dialogue(gift.OFFERS, 0, []),
    'all-research-selected': dialogue(gift.OFFERS, 2, []),
    'gift-received': solicitous([], None, [(138, 'YOUR DATA HAS BEEN RECEIVED')]),
    'post-gift-further-business': solicitous(FURTHER_TREATY, 0, prefix.FURTHER_TOPIC),
    'new-proposal-selected': solicitous(FURTHER_TREATY, 1, prefix.FURTHER_TOPIC),
    'new-proposal-menu': solicitous(gift.PROPOSALS, 0, prefix.PROPOSAL_TOPIC),
    'pact-selected': solicitous(gift.PROPOSALS, 2, prefix.PROPOSAL_TOPIC),
    'pact-counteroffer': solicitous(COUNTEROFFERS, 0, prefix.COUNTEROFFER_TOPIC),
    'goodwill-selected': solicitous(COUNTEROFFERS, 1, prefix.COUNTEROFFER_TOPIC),
    'pact-accepted': magnanimous([], None, [(138, 'GREET YOU FORMALLY AS PACT'),
                                           (158, 'SISTER'), (178, 'PROPERLY CONTROL OUR FOLLOWERS'),
                                           (198, 'VICTORY')]),
    'map-upload-notice': magnanimous([], None, [(138, 'UPLOADING MY MOST RECENT WORLD MAP'),
                                               (158, 'EXPLORATION DATA TO YOUR CENTRAL COMPUTER')]),
    'pact-summary-notice': magnanimous([], None, NOTICE_LINES),
    'pact-further-business': magnanimous(FURTHER_PACT, 0, prefix.FURTHER_TOPIC),
}
INPUTS = {
    'proposal-selected': ('Down',), 'proposal-menu': ('Return',),
    'gift-selected': ('Down',), 'gift-categories': ('Return',),
    'all-research-selected': ('Down', 'Down'), 'gift-received': ('Return',),
    'post-gift-further-business': ('Return',), 'new-proposal-selected': ('Down',),
    'new-proposal-menu': ('Return',), 'pact-selected': ('Down', 'Down'),
    'pact-counteroffer': ('Return',), 'goodwill-selected': ('Down',),
    'pact-accepted': ('Return',), 'map-upload-notice': ('Return',),
    'pact-summary-notice': ('Return',), 'pact-further-business': ('Return',),
    'returned-to-map': ('Return',),
}
PHASES = ['initial-known-contact', 'treaty-further-business', *INPUTS]


def physical(state):
    excluded = {'diplomacy', 'pact_presentation', 'map_knowledge', 'ecology_ownership', 'gift_pact', 'research'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_presentation(phase, state):
    view, native = state['pact_presentation'], state['diplomacy']
    geometry, paint = view['native_geometry'], view['paint']
    rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
    declared = phase in PRESENTATION
    if ((view['space'], view['size']) != (spatial.VIEWPORT_SPACE, hive.SIZE)
            or (native['session'], native['modal']) != (int(declared), int(declared))
            or rows[hive.ROOT]['viewport_bounds'] != [178, 105, 878, 555]
            or rows[hive.ROOT]['subtree_visible'] is not declared or geometry['commlink_widgets']):
        raise ProtocolError('Original Hive Pact viewport, native popup or session differs')
    if not declared:
        if (set(rows) != {hive.ROOT} or geometry['native_list'] is not None
                or geometry['focused_widget']['id'] != 'commlink'
                or paint != {'session': 'map', 'choices': [], 'commlink_button': geometry['native_commlink_button']}):
            raise ProtocolError('Original Hive Pact map closure geometry differs')
        return

    spec = PRESENTATION[phase]
    choices = paint['choices']
    expected_list = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    is_summary = phase == 'pact-summary-notice'
    visible = {hive.ROOT} if is_summary else {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if spec['choices']:
        visible.add('dialog-0/choice-list')
    if (native['peer_slot'] != 2 or geometry['native_list'] != expected_list
            or geometry['focused_widget']['id'] != ('world-map-control' if is_summary else 'profile')
            or {name for name, row in rows.items() if row['subtree_visible']} != visible
            or [(row['id'], row['label']) for row in choices] != spec['choices']
            or [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']])
            or paint['title']['label'] != spec['title'] or paint['status']['label'] != spec['status']
            or [row['label'] for row in paint['topics']] != [label for _, label in spec['topics']]):
        raise ProtocolError('Original Hive Pact mapped presentation, focus or choice differs')
    if is_summary:
        if (paint['session'] != 'summary-notice' or paint['ok'] != [211, 434, 811, 454]
                or paint['message_frame'] != [205, 319, 819, 428]
                or paint['hud_controls'] != geometry['hud_controls']):
            raise ProtocolError('Original Hive Pact summary notice paint differs')
        return
    if (paint['session'] != 'dialog' or paint['ok'] != rows['dialog-0/ok']['viewport_bounds']
            or paint['hud_controls'] != geometry['hud_controls']
            or any(not hive.inside(rect, rows[hive.ROOT]['viewport_bounds']) for rect in paint['frames'].values())):
        raise ProtocolError('Original Hive Pact portrait and rendered location differ')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original Hive Pact choice geometry differs')


def expand_masks(census):
    masks = [0] * census['tile_count']
    previous = 0
    for row in census['nonzero_tile_masks']:
        mask, indices = row['mask'], row['indices']
        if not previous < mask <= 0xFF or not indices or indices != sorted(set(indices)):
            raise ProtocolError('Original Hive Pact nonzero map masks are not canonical')
        previous = mask
        for index in indices:
            if not 0 <= index < len(masks) or masks[index]:
                raise ProtocolError('Original Hive Pact map masks repeat or exceed the native tile grid')
            masks[index] = mask
    return masks


def check_map(before, after):
    if ((before['half_width'], before['tile_count'], before['tile_stride_bytes']) != (20, 1600, 44)
            or any(before[key] != after[key] for key in ('half_width', 'tile_count', 'tile_stride_bytes',
                                                         'other_tile_fields_sha256'))
            or before['visible_tile_count_by_player'] != START_MAP
            or after['visible_tile_count_by_player'] != SHARED_MAP
            or before['traded_maps_masks_by_player'] != [0] * 7
            or after['traded_maps_masks_by_player'] != SHARED_WORDS):
        raise ProtocolError('Original Hive Pact tile grid, seventh-faction coverage or trade fields differ')
    old_masks, new_masks = expand_masks(before), expand_masks(after)
    for census, masks in ((before, old_masks), (after, new_masks)):
        counts = [sum(bool(mask & (1 << player)) for mask in masks) for player in range(1, 8)]
        if (census['visible_tile_count_by_player'] != counts
                or {row['owner'] for row in census['base_visibility']} != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive Pact tile or base-knowledge census differs')
    deltas = {'gaia': [], 'hive': []}
    for index, (old, new) in enumerate(zip(old_masks, new_masks, strict=True)):
        expected = old | 6 if old & 6 else old
        if new != expected:
            raise ProtocolError('Original Hive Pact changed an unrelated native tile visibility bit')
        if old != new:
            y, col = divmod(index, before['half_width'])
            deltas['gaia' if old & 4 else 'hive'].append([2 * col + y % 2, y])
    if [len(deltas[key]) for key in ('gaia', 'hive')] != [21, 21]:
        raise ProtocolError('Original Hive Pact did not add 21 native tiles to each ally')

    intel = deepcopy(before['base_visibility'])
    for row in intel:
        if row['owner'] in ('player:1', 'player:2'):
            if row['mask'] != (2 if row['owner'] == 'player:1' else 4):
                raise ProtocolError('Original Hive Pact base masks have an unexpected pre-share value')
            row['mask'] = 6
            row['reported_population_bytes'][1:3] = [1, 1]
    if after['base_visibility'] != intel:
        raise ProtocolError('Original Hive Pact base knowledge changed beyond the pair')
    return deltas


def normalize(points, fixture):
    if (fixture['profile'] != PROFILE or fixture['contact_words'] != [8, 8]
            or fixture['offer'] != 'all-research-then-goodwill'
            or [point['id'] for point in points] != PHASES):
        raise ProtocolError('Original Hive Pact fixture or checkpoint sequence differs')
    states = {point['id']: point['state'] for point in points}
    initial, treaty = [states[phase] for phase in PHASES[:2]]
    if (prefix.bilateral(initial['diplomacy']['relationships']) != [8, 8]
            or prefix.bilateral(treaty['diplomacy']['relationships']) != [prefix.TREATY] * 2):
        raise ProtocolError('Original Hive Pact lost the verified Commlink or Treaty prefix')
    base_map, shared_map = treaty['map_knowledge'], states['map-upload-notice']['map_knowledge']
    extra_tiles = check_map(base_map, shared_map)
    gift_start, pact_start, map_start = [PHASES.index(phase) for phase in
                                        ('gift-received', 'pact-accepted', 'map-upload-notice')]
    if (treaty['research']['player:1']['owned_tech_ids'] != [TECH]
            or treaty['research']['player:2']['owned_tech_ids'] != [43]
            or gift.credits(treaty['diplomacy']['relationships']) != [11, 10]
            or treaty['diplomacy']['relationships']['player:2']['friction'][1] != 7):
        raise ProtocolError('Original Hive Pact opening science, treasury or friction differs')

    for index, phase in enumerate(PHASES):
        state = states[phase]
        check_presentation(phase, state)
        if (physical(state) != physical(initial) or state['turn'] != 1
                or {row['id'] for row in state['players']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['units']} != prefix.bloom.ROSTER
                or {row['owner'] for row in state['bases']} != prefix.bloom.ROSTER
                or set(state['diplomacy']['relationships']) != prefix.bloom.ROSTER
                or set(state['research']) != prefix.bloom.ROSTER):
            raise ProtocolError('Original Hive Pact lost the stationary all-player world projection')
        wanted_research = deepcopy(treaty['research'])
        if index >= gift_start:
            wanted_research['player:2']['owned_tech_ids'] = [TECH, 43]
        if state['research'] != wanted_research:
            raise ProtocolError(f'Original Hive technology ownership or research differed at {phase}')
        if index == 0:
            continue
        if (state['map_knowledge'] != (shared_map if index >= map_start else base_map)
                or state['ecology_ownership'] != {'native_mask': 6 if index >= gift_start else 2}):
            raise ProtocolError(f'Original Hive Pact map sharing or native technology mask differed at {phase}')
        expected = deepcopy(treaty['diplomacy']['relationships'])
        if index >= gift_start:
            expected['player:2']['friction'][1] = 2
        if index >= pact_start:
            for owner, peer in prefix.PAIR:
                expected[owner]['status'][peer] = PACT_CLOSED if phase == 'returned-to-map' else PACT
        if phase in ('pact-further-business', 'returned-to-map'):
            expected['player:2']['patience'][1] = 1
        native = state['diplomacy']
        if native['relationships'] != expected or native['peer_slot'] != 2 or native['commlink'] != 0:
            raise ProtocolError(f'Original Hive Pact directed status or relationship differed at {phase}')

    return {'technology': TECH, 'native_technology_owner_masks': [2, 6],
            'hive_friction_toward_gaians': [7, 2], 'closed_pact_words': [PACT_CLOSED] * 2,
            'visible_tiles_before': START_MAP, 'visible_tiles_after': SHARED_MAP, 'shared_tiles': extra_tiles}
