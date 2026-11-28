"""Validate the original flood, emergency Dome and protected city outcome."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import sea_level_turn_contract as rising
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/flooded-city.json'
PROFILE = 'flooded-city-pressure-dome-v1'
POINTS = ['held', 'prepared', 'sea-rise-warning', 'settled-map', 'city-open']
DOME = 26
CITY, CITY_ID = rising.CITY, rising.CITY_ID
ROSTER = rising.bloom.ROSTER


def city(state):
    return next(base for base in state['bases'] if base['id'] == CITY_ID)


def check_world(points, protected):
    if ([point['id'] for point in points] != POINTS
            or [point['state']['turn'] for point in points] != [1, 1, 2, 2, 2]):
        raise ProtocolError('Original city flood lost its scheduled MY2102 checkpoints')
    states = [point['state'] for point in points]
    final_population, final_nutrients = (6, 7) if protected else (3, 13)
    for index, state in enumerate(states):
        if ({player['id'] for player in state['players']} != ROSTER or set(state['research']) != ROSTER
                or {base['owner'] for base in state['bases']} != ROSTER
                or {unit['owner'] for unit in state['units']} != ROSTER
                or len(state['bases']) != 7 or len(state['units']) != 7
                or set(state['ecology']['treasuries']) != ROSTER):
            raise ProtocolError('Original city flood lost its all-player census')
        civic = city(state)
        expected_dome = index >= 2 or (index == 1 and protected)
        building = state['ecology']['cities'][CITY_ID]
        if ((civic['native_slot'], civic['owner'], civic['x'], civic['y']) != (0, 'player:1', *CITY)
                or civic['population'] != [1, 6, final_population, final_population, final_population][index]
                or civic['resources']['nutrients'] != [0, 16, 16, final_nutrients, final_nutrients][index]
                or building != {'damage': 0, 'facility_ids': [1, DOME] if expected_dome else [1]}):
            raise ProtocolError('Original city flood population, provisions or installed Dome diverged')
        scout, = [unit for unit in state['units'] if unit['owner'] == 'player:1']
        if (scout['prototype'], scout['x'], scout['y'], scout['damage']) != ('scout-patrol', *CITY, 0):
            raise ProtocolError('Original flooded city did not retain its resident Scout Patrol')
        shore = state['lowland_tiles']['records']
        flooded = index >= 2
        center = [[96, 64], [96, 60], [72, 60], [72, 60], [72, 60]][index]
        terrain = state['terrain']
        if ([row[1:3] for row in shore] != rising.LOWLAND + [CITY]
                or rising.samples(state) != [[96, 64]] * 3 + [center]
                or shore[-1][9] & 3 != 3 or terrain['tile_count'] != 1600
                or terrain['altitude_band_counts'] != ({'2': 1, '3': 1599} if flooded else {'3': 1600})
                or terrain['land_to_water'] != ([CITY] if flooded else []) or terrain['fungus_tiles']):
            raise ProtocolError('Original city flood did not isolate the guarded shoreline and occupied center')
    climate = [rising.schedule([0] * 6), rising.schedule([1, 20, 19, 1, 0, 0])]
    climate += [rising.schedule([1, 20, 0, 0, 1, 0])] * 3
    if [s['sea_level'] for s in states] != [dict(sample, shoreline_contour_at_zero=60) for sample in climate]:
        raise ProtocolError('Original city flood schedule and native sea level diverged')
    return states


def check_events(events, states, protected):
    keys = ['schedule-check', 'progress-write', 'climate-entry']
    if not protected:
        keys += ['population-write', 'emergency-dome-installed', 'submerged-count-write']
    keys += ['climate-return', 'sea-rise-notice']
    if [event['kind'] for event in events] != keys:
        raise ProtocolError('Original city flood lost its native casualty and emergency Dome chronology')
    climate = [rising.schedule(v) for v in ([1, 20, 19, 1, 0, 0], [1, 20, 20, 1, 0, 0], [1, 20, 0, 0, 1, 0])]
    for index, event in enumerate(events):
        kind = event['kind']
        before_climate_return = index < len(events) - 2
        tiles = rising.samples(states[1 if before_climate_return else 2])
        pop = 6 if protected or index < 3 else 3
        installed = protected or index >= 4
        submerged = int(kind == 'submerged-count-write')
        expected = {'population': pop, 'pressure_dome': installed, 'stored_nutrients': 16, 'submerged_count': submerged}
        if ((event['turn'], event['active_slot'], event['bases'], event['units']) != (2, 7, 7, 7)
                or event['city'] != expected or event['tiles'] != tiles or event['climate'] != climate[min(index, 2)]):
            raise ProtocolError('Original city flood native event disagrees with its actual shoreline or casualty phase')
    if not protected and (events[3]['facility'], events[3]['base_slot']) != (DOME, 0):
        raise ProtocolError('Original emergency-Dome setter used unexpected arguments')


def physical_world(state):
    world = rising.physical_world(state)
    world.pop('city_presentation', None)
    world.pop('flooded_city_trace', None)
    return world


def check_paint(states):
    warning, hud, opened = (state for state in states[-3:])
    notice = warning['sea_level_presentation']
    map_hud = hud['sea_level_presentation']
    city_view = opened['city_presentation']
    if any((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768]) for paint in (notice, map_hud, city_view)):
        raise ProtocolError('Original flood paint no longer uses viewport pixels')
    if ({key: notice['elements'][key]['label'] for key in ('caption', 'message', 'ok')}
            != {'caption': 'CHIEF PLANETOLOGIST', 'message': rising.WARNING, 'ok': 'OK'}
            or {key: item['label'] for key, item in map_hud['elements'].items()}
            != {'mission-year': 'MISSION YEAR 2102', 'city-tile': '(19,67)', 'terrain': 'OCEAN SHELF', 'depth': 'DEPTH: 13M'}):
        raise ProtocolError('Original city flood warning or the settled coastal HUD diverged')
    pop = city(opened)['population']
    if (physical_world(opened) != physical_world(hud) or opened['terrain'] != hud['terrain']
            or {key: item['label'] for key, item in city_view['elements'].items()}
            != {'city-name': "GAIA'S LANDING", 'pressure-dome': 'PRESSURE DOME',
                'nutrient-intake-and-consumption': {3: '003-006', 6: '003-012'}[pop]}
            or [portrait['ordinal'] for portrait in city_view['portraits']] != list(range(pop))):
        raise ProtocolError('Original coastal city panel lost its settled Dome or citizen portrait inventory')


def normalize(points, fixture, events):
    protected = fixture['pressure_dome_preinstalled']
    if (type(protected) is not bool or fixture['city_tile'] != CITY or fixture['city_contour'] != 60
            or fixture['population'] != 6 or fixture['nutrients'] != 16 or fixture['initial_progress'] != 19):
        raise ProtocolError('Original city flood used an undeclared coastal or Dome input')
    states = check_world(points, protected)
    check_events(events, states, protected)
    check_paint(states)
    return {'city': CITY_ID, 'pressure_dome_preinstalled': protected, 'pre_flood_population': 6,
            'post_flood_population': city(states[-1])['population'], 'events': events}


def compare_cases(rows):
    control, protected = [[point['state'] for point in row['output']['checkpoints']] for row in rows]
    for index, (without, with_dome) in enumerate(zip(control, protected, strict=True)):
        expected = deepcopy(physical_world(without))
        if index == 1:
            expected['ecology']['cities'][CITY_ID]['facility_ids'].append(DOME)
        elif index >= 2:
            civic = city(expected)
            civic['population'] = 6
            if index == 2:
                civic['jobs'] = {'workers': 5, 'specialist_codes': [1]}
            else:
                civic['jobs'] = {'workers': 0, 'specialist_codes': [1] * 6}
                civic['resources']['nutrients'] = 7
        if (expected != physical_world(with_dome) or without['terrain'] != with_dome['terrain']
                or without['lowland_tiles'] != with_dome['lowland_tiles']
                or without.get('sea_level_presentation') != with_dome.get('sea_level_presentation')):
            raise ProtocolError(f'Original Dome comparison differs outside the measured city effects at {POINTS[index]}')
