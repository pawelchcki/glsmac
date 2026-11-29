"""Validate the original Hive's second-round guard and production chronology."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_capital_guard_contract as prior
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-guard-second.json'
DOCUMENT = SOURCE.parent / 'ai-hive-guard-second-contract.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-capital-guard.json'
PROFILE = 'ai-hive-guard-second-v1'


def actor(state):
    return prior.player_actor(state, prior.HIVE)


def check_world(points, flags):
    if [row['id'] for row in points] != ['resolved-2102', 'resolved-2103']:
        raise ProtocolError('Original second-round Hive trace lost a declared endpoint')
    previous, later = [row['state'] for row in points]
    roster = prior.bloom.ROSTER
    for turn, state in enumerate((previous, later), 2):
        if (state['turn'] != turn or {row['id'] for row in state['players']} != roster
                or {row['owner'] for row in state['units']} != roster or len(state['units']) != 7
                or {row['owner'] for row in state['bases']} != roster or len(state['bases']) != 7
                or set(state['research']) != roster or set(state['ecology']['treasuries']) != roster
                or state['terrain']['tile_count'] != 1600):
            raise ProtocolError('Original second Hive round lost an all-player endpoint')
        native = state['capital_guard_native']
        camera, tiles = native['camera'], native['tiles']
        scout = actor(state)
        coordinates = [scout['x'], scout['y']]
        if (camera != {'zoom_factor': 0, 'target_tile': prior.GAIA} or tiles['hive_scout'][1:3] != coordinates
                or tiles['hive_capital'][1:3] != prior.CAPITAL or not (tiles['hive_scout'][9] & 2)
                or native['unit_visibility'][prior.HIVE] != 4 or len(native['relations']) != 56
                or any(native['relations'][key] != flags for key in prior.DIRECTED)):
            raise ProtocolError('Original second Hive round lost its native actor, visibility or declared relationship')
        paint = state['capital_guard_presentation']
        if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
                or {key: row['label'] for key, row in paint['elements'].items()} != {
                    'mission-year': f'MISSION YEAR {2100 + turn}', 'turn-complete': 'TURN COMPLETE', 'gaia-city': "GAIA'S LANDING",
                }):
            raise ProtocolError('Original second Hive round lost its distinct local viewport measurement')
    census = later['second_round_terrain']
    if (census['tile_count'], census['altitude_band_counts'], census['land_to_water']) != (1600, {'3': 1600}, []):
        raise ProtocolError('Original second Hive round changed its map shape')
    return previous, later


def check_scout_event(event, state, spent, order):
    scout = actor(state)
    if ((event['slot'], event['prototype_id'], event['tile'], event['order'], event['spent'], event['damage']) !=
            (scout['native_slot'], scout['prototype_id'], [scout['x'], scout['y']], order, spent, scout['damage'])):
        raise ProtocolError('Original second-round Scout action disagrees with its guarded position, order or spent movement')


def physical(state):
    projected = prior.physical(state)
    projected.pop('second_guard_trace', None)
    projected.pop('second_round_terrain', None)
    return projected


def relation_status(fixture):
    flags = fixture['bilateral_flags']
    if (flags not in prior.FLAGS or fixture['profile'] != PROFILE or fixture['next_turn'] != 3
            or fixture['gaian_tile'] != prior.GAIA or fixture['hive_capital'] != prior.CAPITAL):
        raise ProtocolError('Original second Hive round changed its declared starting scenario')
    return flags


def check_events(events, previous, later, vendetta):
    decision = ['selection-entry', 'selection-return', 'commit-entry', 'commit-return']
    names = ['hive-upkeep-entry', 'production-entry', *([] if vendetta else decision), 'production-return',
             *([] if vendetta else decision), 'hive-dispatch-entry', 'scout-action-entry', 'scout-action-return']
    if [row['kind'] for row in events] != names or any((row['turn'], row['owner']) != (2, 2) for row in events):
        raise ProtocolError('Original second-round Hive source call chronology differs')
    projects = [2, 2] if vendetta else [0, 0, 0, 0, 2, 2, 2, 2, 2, 2]
    minerals = [6, 7] if vendetta else [6, 7, 7, 7, 6, 6, 6, 6, 6, 6]
    actual = [(row['x'], row['y'], row['project_id'], row['minerals']) for row in events[1:-3]]
    if (actual != [(*prior.CAPITAL, project, amount) for project, amount in zip(projects, minerals, strict=True)]
            or [row['selected'] for row in events if row['kind'] in ('selection-return', 'commit-entry')]
            != ([] if vendetta else [2] * 4)
            or [row['result'] for row in events if row['kind'] == 'production-return'] != [0]):
        raise ProtocolError('Original second-round Hive production or nested queue arguments differ')
    check_scout_event(events[0], previous, 3, 2 if vendetta else 0)
    for event in events[-3:-1]:
        check_scout_event(event, previous, 0, 2 if vendetta else 24)
    check_scout_event(events[-1], later, 3, 2 if vendetta else 0)


def normalize(points, fixture, events):
    flags = relation_status(fixture)
    previous, later = check_world(points, flags)
    vendetta = flags == 24
    scout = actor(later)
    tile = prior.CAPITAL if vendetta else [4, 2]
    city = prior.hive_city(later)
    if (([scout['x'], scout['y']], scout['native_slot'], scout['prototype_id'], scout['order_code'],
            scout['damage'], scout['movement_spent_thirds']) != (tile, 1, 2, 2 if vendetta else 0, 0, 3)
            or (city['project'], city['resources']['minerals']) != ({'id': 2, 'name': 'scout-patrol'},
                                                                   7 if vendetta else 6)):
        raise ProtocolError('Original second-round Hive outcome lost the verified Scout or capital state')
    check_events(events, previous, later, vendetta)
    return {'flags': flags, 'scout_tile': tile, 'scout_order': scout['order_code'], 'capital_project': city['project']['id'],
            'capital_minerals': city['resources']['minerals'], 'events': events}


def compare_cases(rows):
    control, vendetta = [item['output']['checkpoints'][-1]['state'] for item in rows]
    expected = deepcopy(physical(control))
    actor(expected).update(x=prior.CAPITAL[0], y=prior.CAPITAL[1], order_code=2)
    prior.hive_city(expected)['resources']['minerals'] = 7
    tres = expected['ecology']['treasuries'][prior.HIVE]
    university, peace = [expected['research'][player] for player in ('player:3', 'player:7')]
    if (tres['credits'], university, peace['target_id']) != (
            10, {'owned_tech_ids': [2, 3], 'target_id': 32, 'accumulated': 2}, 6):
        raise ProtocolError('Original second-round control lost its guarded treasury or research endpoints')
    tres['credits'] = 11
    university.update(owned_tech_ids=[0, 2], target_id=3)
    peace['target_id'] = 4
    earlier, later = [state['capital_guard_native']['relations'] for state in (control, vendetta)]
    added = {key: 24 if key in prior.DIRECTED else value for key, value in earlier.items()}
    if physical(vendetta) != expected or later != added:
        raise ProtocolError('Original second-round pair changed unrelated world or directed relationship fields')
