"""Validate the original Hive capital guard response to bilateral Vendetta."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-capital-guard.json'
DOCUMENT = SOURCE.parent / 'ai-hive-capital-guard-contract.md'
PROFILE = 'ai-hive-capital-guard-v1'
GAIA, CAPITAL, ROUTE = [19, 67], [1, 3], [3, 3]
HIVE = 'player:2'
FLAGS = (8, 24)
DIRECTED = {'1:2', '2:1'}


def player_actor(state, owner):
    row, = [entry for entry in state['units'] if entry['owner'] == owner]
    return row


def hive_city(state):
    row, = [entry for entry in state['bases'] if entry['owner'] == HIVE]
    return row


def physical(state):
    excluded = {'capital_guard_native', 'capital_guard_presentation', 'capital_guard_trace', 'terrain'}
    return {key: value for key, value in state.items() if key not in excluded}


def check_world(points, flags):
    if [row['id'] for row in points] != ['held', 'prepared', 'settled']:
        raise ProtocolError('Original Hive capital guard lost its declared turn route')
    states = [row['state'] for row in points]
    held, prepared, settled = states
    vendetta = flags == 24
    expected_tiles = [CAPITAL, CAPITAL, CAPITAL if vendetta else ROUTE]
    for index, (state, target) in enumerate(zip(states, expected_tiles, strict=True)):
        if ({row['id'] for row in state['players']} != bloom.ROSTER or set(state['research']) != bloom.ROSTER
                or {row['owner'] for row in state['bases']} != bloom.ROSTER
                or {row['owner'] for row in state['units']} != bloom.ROSTER
                or set(state['ecology']['treasuries']) != bloom.ROSTER or len(state['bases']) != 7
                or len(state['units']) != 7 or state['terrain']['tile_count'] != 1600):
            raise ProtocolError('Original Hive capital guard lost an all-player projection')
        hive = player_actor(state, HIVE)
        gaia = player_actor(state, 'player:1')
        expected_order = 2 if index == 2 and vendetta else 0
        if ((state['turn'], [hive['x'], hive['y']], hive['native_slot'], hive['prototype_id'], hive['order_code'],
                hive['movement_spent_thirds'], hive['damage']) != (
                    2 if index == 2 else 1, target, 1, 2, expected_order, 3 if index == 2 else 0, 0)
                or ([gaia['x'], gaia['y']], gaia['native_slot'], gaia['order_code'], gaia['damage']) != (GAIA, 0, 2, 0)):
            raise ProtocolError('Original Hive capital guard changed the verified Scout position or orders')
        city = hive_city(state)
        if (([city['x'], city['y']], city['native_slot'], city['project']['id'], city['resources']['minerals'])
                != (CAPITAL, 1, 0 if index == 2 and not vendetta else 2, 6 if index == 2 else 5)):
            raise ProtocolError('Original Hive capital guard changed the verified capital queue or mineral stock')
        native = state['capital_guard_native']
        tiles = native['tiles']
        if (native['camera'] != {'zoom_factor': 0, 'target_tile': GAIA}
                or set(native['unit_visibility']) != bloom.ROSTER or native['unit_visibility'][HIVE] & 2
                or tiles['hive_capital'][1:3] != CAPITAL or tiles['hive_scout'][1:3] != target
                or not (tiles['hive_scout'][9] & 2) or tiles['gaia'][1:3] != GAIA or not (tiles['gaia'][9] & 2)
                or len(native['relations']) != 56):
            raise ProtocolError('Original Hive guard lost its offscreen native tile and visibility anchors')
    original = held['capital_guard_native']
    added = dict(original, relations={key: flags if key in DIRECTED else value for key, value in original['relations'].items()})
    if (any(original['relations'][key] for key in DIRECTED) or prepared['capital_guard_native'] != added
            or physical(prepared) != physical(held) or prepared['terrain'] != held['terrain']):
        raise ProtocolError('Original Hive guard staging changed more than the declared bilateral words')
    return states


def check_paint(held, settled):
    for year, state in ((2101, held), (2102, settled)):
        paint = state['capital_guard_presentation']
        if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
                or {key: row['label'] for key, row in paint['elements'].items()} != {
                    'mission-year': f'MISSION YEAR {year}', 'turn-complete': 'TURN COMPLETE', 'gaia-city': "GAIA'S LANDING",
                }):
            raise ProtocolError('Original Hive guard lost its measured local map and turn UI')


def check_events(events, vendetta):
    names = ['production-entry', 'production-return']
    if not vendetta:
        names += ['selection-entry', 'selection-return', 'commit-entry', 'commit-return']
    names += ['scout-action-entry', 'scout-action-return']
    if [row['kind'] for row in events] != names or any((row['turn'], row['owner']) != (1, 2) for row in events):
        raise ProtocolError('Original Hive guard lost its scoped production or Scout action chronology')
    projects = [2, 2] if vendetta else [2, 2, 2, 2, 2, 0]
    if ([(row['x'], row['y'], row['project_id'], row['minerals']) for row in events[:-2]]
            != [(*CAPITAL, project, 5 if index == 0 else 6) for index, project in enumerate(projects)]
            or [row['selected'] for row in events if row['kind'] in ('selection-return', 'commit-entry')]
            != ([] if vendetta else [0, 0]) or events[1]['result'] != 0):
        raise ProtocolError('Original Hive guard lost its verified queue arguments or production return')
    for index, row in enumerate(events[-2:]):
        expected = (CAPITAL, 0, 0) if index == 0 else (CAPITAL if vendetta else ROUTE, 2 if vendetta else 0, 3)
        if ((row['slot'], row['prototype_id'], row['damage']) != (1, 2, 0)
                or (row['tile'], row['order'], row['spent']) != expected):
            raise ProtocolError('Original Hive action boundaries do not show the verified Scout result')


def normalize(points, fixture, events):
    flags = fixture['bilateral_flags']
    if (flags not in FLAGS or fixture['profile'] != PROFILE or fixture['gaian_tile'] != GAIA
            or fixture['hive_capital'] != CAPITAL):
        raise ProtocolError('Original Hive capital guard changed its declared fixture')
    held, _, settled = check_world(points, flags)
    check_paint(held, settled)
    vendetta = flags == 24
    check_events(events, vendetta)
    return {'bilateral_flags': flags, 'hive_scout_tile': CAPITAL if vendetta else ROUTE,
            'hive_successor_project': hive_city(settled)['project']['id'], 'events': events}


def compare_cases(rows):
    control, vendetta = [[row['state'] for row in item['output']['checkpoints']] for item in rows]
    expected = deepcopy(physical(control[-1]))
    scout = player_actor(expected, HIVE)
    scout.update(x=CAPITAL[0], y=CAPITAL[1], order_code=2)
    hive_city(expected)['project'] = {'id': 2, 'name': 'scout-patrol'}
    university = expected['research']['player:3']
    if university['owned_tech_ids'] != [2, 3]:
        raise ProtocolError('Original Commlink-only University technologies changed')
    university['owned_tech_ids'] = [0, 2]
    if control[0] != vendetta[0] or physical(vendetta[-1]) != expected:
        raise ProtocolError('Original settled Hive guard pair differs beyond the verified Hive and University differences')
