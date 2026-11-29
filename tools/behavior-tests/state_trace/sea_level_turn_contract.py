"""Validate original scheduled sea-level progression and affected lowland tiles."""

from collections import Counter
from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/sea-level-turn.json'
PROFILE = 'sea-level-turn-v1'
WARNING = 'GLOBAL SEA LEVELS ARE RISING DRAMATICALLY!'
LOWLAND = [[20, 66], [21, 67], [20, 68]]
PICKED_TILE = [21, 67]
CITY = [19, 67]
CITY_ID = 'base:player:1:19:67:0'
SCHEDULE_FIELDS = ('step', 'threshold', 'progress', 'pending', 'sea_level', 'warming_level')
GREEN = (116, 156, 56)
HUD = {
    False: [
        ('elevation', 'ELEV: 10M', (145, 621, 236, 639), GREEN),
        ('endangered', 'ENDANGERED', (145, 637, 238, 652), (255, 0, 0)),
        ('terrain', 'FLAT & ARID', (145, 650, 236, 668), GREEN),
    ],
    True: [
        ('terrain', 'OCEAN SHELF', (145, 621, 236, 639), GREEN),
        ('depth', 'DEPTH: 37M', (145, 637, 238, 652), GREEN),
    ],
}


def terrain(before, after):
    result = bloom.terrain(before, after)
    if any(old[1:3] != new[1:3] for old, new in zip(before, after, strict=True)):
        raise ProtocolError('Original climate census changed tile-coordinate order')
    bands = Counter(str(row[3] >> 5) for row in after)
    result['altitude_band_counts'] = dict(sorted(bands.items()))
    result['land_to_water'] = [new[1:3] for old, new in zip(before, after, strict=True)
                               if old[3] >> 5 >= 3 and new[3] >> 5 < 3]
    return result


def schedule(values):
    return dict(zip(SCHEDULE_FIELDS, values, strict=True))


def samples(state):
    return [row[3:5] for row in state['lowland_tiles']['records']]


def check_world(points, positive):
    labels = ['held', 'prepared', *(['sea-rise-warning'] if positive else []), 'settled-map', 'selected-lowland']
    if ([point['id'] for point in points] != labels
            or [point['state']['turn'] for point in points] != [1, 1] + [2] * (len(labels) - 2)):
        raise ProtocolError('Original sea-level route lost its bounded mission-year checkpoints')
    states = [point['state'] for point in points]
    for index, state in enumerate(states):
        flooded = positive and index >= 2
        census = state['terrain']
        display_tiles = state['lowland_tiles']['records']
        if ({p['id'] for p in state['players']} != bloom.ROSTER or set(state['research']) != bloom.ROSTER
                or {b['owner'] for b in state['bases']} != bloom.ROSTER
                or {u['owner'] for u in state['units']} != bloom.ROSTER
                or len(state['bases']) != 7 or len(state['units']) != 7
                or set(state['ecology']['treasuries']) != bloom.ROSTER):
            raise ProtocolError('Original sea-level scenario lost an all-faction world census')
        if ([row[1:3] for row in display_tiles] != LOWLAND + [CITY] or census['tile_count'] != 1600
                or state['sea_level']['shoreline_contour_at_zero'] != 60
                or samples(state) != [[72 if flooded else 96, 60]] * 3 + [[96, 64]]
                or census['altitude_band_counts'] != ({'2': 3, '3': 1597} if flooded else {'3': 1600})
                or census['land_to_water'] != (LOWLAND if flooded else []) or census['fungus_tiles']):
            raise ProtocolError('Original lowland reclassification escaped the three verified tile locations')
    return states


def check_events(events, states, progress):
    positive = progress == 19
    prepared = schedule([1, 20, progress, 1, 0, 0])
    advanced = {**prepared, 'progress': progress + 1}
    applied = schedule([1, 20, 0, 0, 1, 0])
    expected = [('schedule-check', prepared, samples(states[1])), ('progress-write', advanced, samples(states[1]))]
    if positive:
        expected.extend([('climate-entry', applied, samples(states[1])),
                         ('climate-return', applied, samples(states[2])),
                         ('sea-rise-notice', applied, samples(states[2]))])
    if ([(event['kind'], event['climate'], event['tiles']) for event in events] != expected
            or any((event['turn'], event['active_slot'], event['bases'], event['units']) != (2, 7, 7, 7)
                   for event in events)):
        raise ProtocolError('Original scheduled progress did not follow the verified climate and notice call chronology')
    expected_states = [schedule([0] * 6), prepared] + [applied if positive else advanced] * (len(states) - 2)
    if [s['sea_level'] for s in states] != [dict(source, shoreline_contour_at_zero=60) for source in expected_states]:
        raise ProtocolError('Original native climate events disagree with the independent world fields')


def physical_world(state):
    return {key: value for key, value in state.items()
            if key not in {'sea_level', 'lowland_tiles', 'terrain', 'sea_level_presentation', 'picked_tile', 'sea_level_trace'}}


def check_paint(states, positive):
    picked = states[-1]
    hud = picked['sea_level_presentation']
    elements = hud['elements']
    expected = {name: label for name, label, _, _ in HUD[positive]}
    expected.update({'mission-year': 'MISSION YEAR 2102', 'tile-coordinates': '(21,67)'})
    if ((hud['space'], hud['size']) != (VIEWPORT_SPACE, [1024, 768])
            or picked['picked_tile'] != {'tile': PICKED_TILE, 'zoom_factor': 0}
            or {name: item['label'] for name, item in elements.items()} != expected
            or physical_world(picked) != physical_world(states[-2]) or picked['terrain'] != states[-2]['terrain']):
        raise ProtocolError('Original selected lowland HUD disagrees with the independent settled location')
    if positive:
        notice = states[2]['sea_level_presentation']
        elements = notice['elements']
        if ((notice['space'], notice['size']) != (VIEWPORT_SPACE, [1024, 768])
                or set(elements) != {'caption', 'message', 'ok', 'illustration'}
                or [elements[key]['label'] for key in ('caption', 'message', 'ok')]
                != ['CHIEF PLANETOLOGIST', WARNING, 'OK']):
            raise ProtocolError('Original sea-level rise lost the independently displayed warning')


def normalize(points, fixture, events):
    progress = fixture['initial_progress']
    if (progress not in (18, 19) or fixture['lowland_tiles'] != LOWLAND or fixture['test_contour'] != 60
            or fixture['schedule'] != {'step': 1, 'threshold': 20, 'pending': 1}):
        raise ProtocolError('Original sea-level route changed its declared source setup')
    states = check_world(points, progress == 19)
    check_events(events, states, progress)
    check_paint(states, progress == 19)
    return {'initial_progress': progress, 'sea_level_before': 0, 'sea_level_after': states[-1]['sea_level']['sea_level'],
            'land_to_water': states[-1]['terrain']['land_to_water'], 'events': events}


def differences(control, raised):
    left, right = [{tuple(change['before'][1:3]): change for change in world['terrain']['changes_from_entry']}
                   for world in (control, raised)]
    return {key for key in left.keys() | right.keys() if left.get(key) != right.get(key)}


def compare_cases(rows):
    control, raised = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for identity in ('held', 'prepared'):
        left, right = control[identity], raised[identity]
        if (physical_world(left) != physical_world(right) or left['terrain'] != right['terrain']
                or left['lowland_tiles'] != right['lowland_tiles']):
            raise ProtocolError('Original sea-level pair did not start from the same held or prepared world')
    before, after = control['settled-map'], raised['settled-map']
    expected = deepcopy(physical_world(before))
    city = next(base for base in expected['bases'] if base['id'] == CITY_ID)
    if (city['jobs'], city['worked_tile_mask']) != ({'workers': 0, 'specialist_codes': [1]}, 1):
        raise ProtocolError('Original below-threshold city labor state changed')
    city['jobs'] = {'workers': 1, 'specialist_codes': []}
    city['worked_tile_mask'] = 3
    if (physical_world(after) != expected or differences(before, after) != set(map(tuple, LOWLAND))
            or raised['sea-rise-warning']['terrain'] != after['terrain']):
        raise ProtocolError('Original rising sea changed world state outside the observed tiles and Gaian labor effect')
