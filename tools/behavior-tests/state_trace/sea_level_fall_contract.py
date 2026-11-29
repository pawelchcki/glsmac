"""Validate original scheduled sea-level fall and emerged shelf tiles."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom, sea_level_turn_contract as rising
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/sea-level-fall.json'
PROFILE = 'sea-level-fall-v1'
WARNING = 'GLOBAL SEA LEVELS ARE FALLING DRAMATICALLY!'
SHELF = [[20, 66], [21, 67], [20, 68]]
PICKED_TILE = [21, 67]
CITY = [19, 67]
CITY_ID = 'base:player:1:19:67:0'
GREEN = (116, 156, 56)
HUD = {
    False: [
        ('terrain', 'OCEAN SHELF', (145, 621, 236, 639), GREEN),
        ('depth', 'DEPTH: 38M', (145, 637, 238, 652), GREEN),
        ('endangered', 'ENDANGERED', (145, 650, 236, 668), (255, 0, 0)),
    ],
    True: [
        ('elevation', 'ELEV: 10M', (145, 621, 236, 639), GREEN),
        ('terrain', 'FLAT & ARID', (145, 637, 238, 652), GREEN),
    ],
}


def terrain(before, after):
    result = rising.terrain(before, after)
    result['water_to_land'] = [new[1:3] for old, new in zip(before, after, strict=True)
                               if old[3] >> 5 < 3 and new[3] >> 5 >= 3]
    return result


def check_world(points, falling):
    labels = ['held', 'prepared', *(['sea-fall-warning'] if falling else []), 'settled-map', 'selected-lowland']
    if ([point['id'] for point in points] != labels
            or [point['state']['turn'] for point in points] != [1, 1] + [2] * (len(labels) - 2)):
        raise ProtocolError('Original sea-level route lost its bounded mission-year checkpoints')
    states = [point['state'] for point in points]
    for index, state in enumerate(states):
        emerged = falling and index >= 2
        census = state['terrain']
        display_tiles = state['lowland_tiles']['records']
        if ({p['id'] for p in state['players']} != bloom.ROSTER or set(state['research']) != bloom.ROSTER
                or {b['owner'] for b in state['bases']} != bloom.ROSTER
                or {u['owner'] for u in state['units']} != bloom.ROSTER
                or len(state['bases']) != 7 or len(state['units']) != 7
                or set(state['ecology']['treasuries']) != bloom.ROSTER):
            raise ProtocolError('Original sea-level scenario lost an all-faction world census')
        if ([row[1:3] for row in display_tiles] != SHELF + [CITY] or census['tile_count'] != 1600
                or state['sea_level']['shoreline_contour_at_zero'] != 60
                or rising.samples(state) != [[96 if emerged else 72, 59]] * 3 + [[96, 64]]
                or census['altitude_band_counts'] != ({'3': 1600} if emerged else {'2': 3, '3': 1597})
                or census['water_to_land'] != (SHELF if emerged else [])
                or census['land_to_water'] or census['fungus_tiles']):
            raise ProtocolError('Original shelf emergence escaped the three verified tile locations')
    return states


def check_events(events, states, progress):
    falling = progress == 19
    prepared = rising.schedule([1, 20, progress, -1, 0, 0])
    advanced = {**prepared, 'progress': progress + 1}
    applied = rising.schedule([1, 20, 0, 0, -1, 0])
    expected = [('schedule-check', prepared, rising.samples(states[1])), ('progress-write', advanced, rising.samples(states[1]))]
    if falling:
        expected.extend([('climate-entry', applied, rising.samples(states[1])),
                         ('climate-return', applied, rising.samples(states[2])),
                         ('sea-fall-notice', applied, rising.samples(states[2]))])
    if ([(event['kind'], event['climate'], event['tiles']) for event in events] != expected
            or any((event['turn'], event['active_slot'], event['bases'], event['units']) != (2, 7, 7, 7)
                   for event in events)):
        raise ProtocolError('Original scheduled progress did not follow the verified climate and notice call chronology')
    expected_states = [rising.schedule([0] * 6), prepared] + [applied if falling else advanced] * (len(states) - 2)
    if [s['sea_level'] for s in states] != [dict(source, shoreline_contour_at_zero=60) for source in expected_states]:
        raise ProtocolError('Original native climate events disagree with the independent world fields')


def check_paint(states, falling):
    picked = states[-1]
    hud = picked['sea_level_presentation']
    elements = hud['elements']
    expected = {name: label for name, label, _, _ in HUD[falling]}
    expected.update({'mission-year': 'MISSION YEAR 2102', 'tile-coordinates': '(21,67)'})
    if ((hud['space'], hud['size']) != (VIEWPORT_SPACE, [1024, 768])
            or picked['picked_tile'] != {'tile': PICKED_TILE, 'zoom_factor': 0}
            or {name: item['label'] for name, item in elements.items()} != expected
            or rising.physical_world(picked) != rising.physical_world(states[-2]) or picked['terrain'] != states[-2]['terrain']):
        raise ProtocolError('Original selected shelf HUD disagrees with the independent settled location')
    if falling:
        notice = states[2]['sea_level_presentation']
        elements = notice['elements']
        if ((notice['space'], notice['size']) != (VIEWPORT_SPACE, [1024, 768])
                or set(elements) != {'caption', 'message', 'ok', 'illustration'}
                or [elements[key]['label'] for key in ('caption', 'message', 'ok')]
                != ['CHIEF PLANETOLOGIST', WARNING, 'OK']):
            raise ProtocolError('Original falling sea lost the independently displayed warning')


def normalize(points, fixture, events):
    progress = fixture['initial_progress']
    if (progress not in (18, 19) or fixture['shelf_tiles'] != SHELF or fixture['test_contour'] != 59
            or fixture['schedule'] != {'step': 1, 'threshold': 20, 'pending': -1}):
        raise ProtocolError('Original sea-level route changed its declared source setup')
    states = check_world(points, progress == 19)
    check_events(events, states, progress)
    check_paint(states, progress == 19)
    return {'initial_progress': progress, 'sea_level_before': 0, 'sea_level_after': states[-1]['sea_level']['sea_level'],
            'water_to_land': states[-1]['terrain']['water_to_land'], 'events': events}


def compare_cases(rows):
    control, lowered = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for identity in ('held', 'prepared'):
        left, right = control[identity], lowered[identity]
        if (rising.physical_world(left) != rising.physical_world(right) or left['terrain'] != right['terrain']
                or left['lowland_tiles'] != right['lowland_tiles']):
            raise ProtocolError('Original sea-level pair did not start from the same held or prepared world')
    before, after = control['settled-map'], lowered['settled-map']
    expected = deepcopy(rising.physical_world(before))
    city = next(base for base in expected['bases'] if base['id'] == CITY_ID)
    if (city['jobs'], city['worked_tile_mask'], city['resources']) != (
            {'workers': 1, 'specialist_codes': []}, 3, {'minerals': 10, 'nutrients': 2}):
        raise ProtocolError('Original below-threshold city labor or nutrients changed')
    city['jobs'] = {'workers': 0, 'specialist_codes': [1]}
    city['worked_tile_mask'] = 1
    city['resources']['nutrients'] = 1
    if (rising.physical_world(after) != expected or rising.differences(before, after) != set(map(tuple, SHELF))
            or lowered['sea-fall-warning']['terrain'] != after['terrain']):
        raise ProtocolError('Original falling sea changed world state outside the observed shelf and Gaian base effects')
