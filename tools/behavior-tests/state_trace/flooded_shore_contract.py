"""Validate an original occupied shore rise, improvement removal and Scout outcome."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import sea_level_turn_contract as rising
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/flooded-shore.json'
PROFILE = 'flooded-shore-scout-improvements-v1'
SHORE = [21, 67]
FARM_AND_ROAD = 0x8004
GAIANS = 'player:1'
SCOUT = {'slot': 0, 'tile': SHORE, 'owner': 1, 'prototype': 2}
LAND = [[96, 64], [96, 60], [96, 64], [96, 64]]
SHELF = [[96, 64], [72, 60], [96, 64], [96, 64]]
GREEN = (116, 156, 56)
HUD = {
    False: [
        ('elevation', 'ELEV: 10M', (145, 621, 236, 639), GREEN, False),
        ('endangered', 'ENDANGERED', (145, 637, 238, 652), (255, 0, 0), False),
        ('terrain', 'FLAT & ARID', (145, 650, 236, 665), GREEN, False),
        ('improvements', 'FARM, ROAD', (145, 664, 236, 679), GREEN, False),
        ('unit-name', 'SCOUT PATROL', (12, 637, 136, 656), GREEN, False),
        ('unit-orders', 'NO ORDERS', (10, 707, 134, 725), GREEN, False),
    ],
    True: [
        ('terrain', 'OCEAN SHELF', (145, 621, 236, 639), GREEN, False),
        ('depth', 'DEPTH: 37M', (145, 637, 238, 652), GREEN, False),
        ('coordinates', '(21,67)', (185, 676, 236, 697), GREEN, True),
    ],
}


def physical_world(state):
    result = rising.physical_world(state)
    result.pop('flooded_shore_trace', None)
    result.pop('shore_selection', None)
    return result


def scout_units(state):
    return [unit for unit in state['units'] if unit['owner'] == GAIANS]


def check_world(points, flooded):
    names = ['first-city', 'held-on-shore', 'prepared', *(['sea-rise-warning'] if flooded else []),
             'settled-map', 'selected-shore']
    if ([point['id'] for point in points] != names
            or [point['state']['turn'] for point in points] != [1] * 3 + [2] * (len(names) - 3)):
        raise ProtocolError('Original occupied-shore route lost its move, hold or flood checkpoints')
    states = [point['state'] for point in points]
    for index, state in enumerate(states):
        underwater = flooded and index >= 3
        owners = rising.bloom.ROSTER - ({GAIANS} if underwater else set())
        if ({p['id'] for p in state['players']} != rising.bloom.ROSTER or set(state['research']) != rising.bloom.ROSTER
                or {base['owner'] for base in state['bases']} != rising.bloom.ROSTER
                or {unit['owner'] for unit in state['units']} != owners
                or len(state['bases']) != 7 or len(state['units']) != (6 if underwater else 7)):
            raise ProtocolError('Original occupied-shore world lost a faction or unrelated unit')
        tile = state['lowland_tiles']['records'][1]
        if index == 0:
            correct_items = tile[9] & (FARM_AND_ROAD | 2) == FARM_AND_ROAD
        else:
            correct_items = tile[9] == (1052672 if underwater else 1085446)
        terrain = state['terrain']
        if (tile[1:3] != SHORE or not correct_items or rising.samples(state) != (SHELF if underwater else LAND)
                or terrain['tile_count'] != 1600 or terrain['land_to_water'] != ([SHORE] if underwater else [])
                or terrain['altitude_band_counts'] != ({'2': 1, '3': 1599} if underwater else {'3': 1600})):
            raise ProtocolError('Original occupied shore did not preserve the observed contour and improvement bits')
        if not underwater:
            scout, = scout_units(state)
            if ([scout['x'], scout['y']] != (rising.CITY if index == 0 else SHORE)
                    or (scout['native_slot'], scout['prototype'], scout['damage']) != (0, 'scout-patrol', 0)
                    or (index in (1, 2) and (scout['order_code'], scout['movement_spent_thirds']) != (2, 1))):
                raise ProtocolError('Original Scout Patrol move and Hold did not reach the improved shore')
    return states


def check_events(events, states, progress):
    flooded = progress == 19
    prepared = rising.schedule([1, 20, progress, 1, 0, 0])
    stepped = {**prepared, 'progress': progress + 1}
    applied = rising.schedule([1, 20, 0, 0, 1, 0])
    ordered = [('schedule-check', prepared), ('progress-write', stepped)]
    if flooded:
        ordered += [(kind, applied) for kind in ('climate-entry', 'improvement-clear', 'vehicle-remove-entry',
                                                 'vehicle-remove-return', 'climate-return', 'sea-rise-notice')]
    if [(event['kind'], event['climate']) for event in events] != ordered:
        raise ProtocolError('Original flooded shore lost its native clear and removal chronology')
    for index, event in enumerate(events):
        alive = index < 5
        improved = index < 3
        items = 1085446 if improved else 1052674 if alive else 1052672
        if ((event['turn'], event['active_slot'], event['bases'], event['units']) != (2, 7, 7, 7 if alive else 6)
                or event['shore_items'] != items or event['gaian_units'] != ([SCOUT] if alive else [])
                or event['tiles'] != (LAND if index < 6 else SHELF)):
            raise ProtocolError('Original flooded shore event disagrees with its actual native terrain or unit phase')
    if flooded and events[4]['slot'] != 0:
        raise ProtocolError('Original shore removal targeted another vehicle slot')
    expected = [rising.schedule([0] * 6)] * 2 + [prepared] + [applied if flooded else stepped] * (len(states) - 3)
    if [s['sea_level'] for s in states] != [dict(row, shoreline_contour_at_zero=60) for row in expected]:
        raise ProtocolError('Original scheduled sea-level events disagree with their independent settled samples')


def check_selection(states, flooded):
    settled, picked = states[-2:]
    view = picked['sea_level_presentation']
    expected = {key: label for key, label, _, _, _ in HUD[flooded]}
    expected['mission-year'] = 'MISSION YEAR 2102'
    expected_world = deepcopy(physical_world(settled))
    if not flooded:
        scout, = scout_units(expected_world)
        if scout['order_code'] != 2 or scout_units(picked)[0]['order_code'] != 0:
            raise ProtocolError('Original click did not clear Hold on the surviving Scout Patrol')
        scout['order_code'] = 0
    if ((view['space'], view['size']) != (VIEWPORT_SPACE, [1024, 768])
            or {key: row['label'] for key, row in view['elements'].items()} != expected
            or picked['shore_selection'] != {'tile': SHORE, 'view': 'tile' if flooded else 'unit',
                                             'unit_slot': None if flooded else 0}
            or physical_world(picked) != expected_world or picked['terrain'] != settled['terrain']):
        raise ProtocolError('Original selected shore HUD disagrees with the verified viewport and unit outcome')
    if flooded:
        notice = states[3]['sea_level_presentation']
        if notice['elements']['message']['label'] != rising.WARNING or notice['elements']['ok']['label'] != 'OK':
            raise ProtocolError('Original shore flood lost its actual sea-rise notice')


def normalize(points, fixture, events):
    progress = fixture['initial_progress']
    if (progress not in (18, 19) or fixture['shore_tile'] != SHORE or fixture['contour'] != 60
            or fixture['improvements'] != ['farm', 'road'] or fixture['unit'] != 'scout-patrol'):
        raise ProtocolError('Original occupied-shore route changed its declared fixture')
    flooded = progress == 19
    states = check_world(points, flooded)
    check_events(events, states, progress)
    check_selection(states, flooded)
    return {'shore_tile': SHORE, 'sea_level_after': states[-1]['sea_level']['sea_level'],
            'scout_survives': not flooded, 'events': events}


def compare_cases(rows):
    left, right = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for name in ('first-city', 'held-on-shore', 'prepared'):
        if (physical_world(left[name]) != physical_world(right[name]) or left[name]['terrain'] != right[name]['terrain']
                or left[name]['lowland_tiles'] != right[name]['lowland_tiles']):
            raise ProtocolError('Original occupied-shore pair changed the prepared world outside scheduling')
    control, flooded = left['settled-map'], right['settled-map']
    expected = deepcopy(physical_world(control))
    expected['units'] = [dict(unit, native_slot=slot, id=f'unit-slot:{slot}')
                         for slot, unit in enumerate(expected['units'][1:])]
    if (physical_world(flooded) != expected or rising.differences(control, flooded) != {tuple(SHORE)}
            or right['sea-rise-warning']['terrain'] != flooded['terrain']):
        raise ProtocolError('Original shore flooding changed the world outside its observed tile and unit removal')
