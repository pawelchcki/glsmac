"""Validate original sea fall beneath a loaded Transport and the Scout outcome."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from state_trace import sea_level_fall_contract as falling, sea_level_turn_contract as rising
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/cargo-sea-fall.json'
PROFILE = 'cargo-sea-fall-v1'
SHORE, CITY = [21, 67], [19, 67]
GAIANS = 'player:1'
GREEN = (116, 156, 56)
HUD = {
    False: [
        ('terrain', 'OCEAN SHELF', (145, 621, 236, 639), GREEN),
        ('depth', 'DEPTH: 38M', (145, 637, 238, 652), GREEN),
        ('endangered', 'ENDANGERED', (145, 650, 236, 665), (255, 0, 0)),
        ('scout-order', 'SENTRY/BOARD', (10, 707, 134, 725), GREEN),
    ],
    True: [
        ('elevation', 'ELEV: 10M', (145, 621, 236, 639), GREEN),
        ('terrain', 'FLAT & ARID', (145, 637, 238, 652), GREEN),
        ('scout-order', 'NO ORDERS', (10, 707, 134, 725), GREEN),
    ],
}


def actor(slot, prototype, order, link, spent):
    return {'slot': slot, 'tile': SHORE, 'prototype': prototype, 'order': order, 'transport_link': link,
            'spent': spent, 'damage': 0}


SCOUT = actor(0, 2, 1, 7, 0)
SHIP = actor(7, 68, 2, -1, 3)
RELEASED = dict(SCOUT, order=0)


def physical_world(state):
    return {key: value for key, value in rising.physical_world(state).items()
            if key not in {'cargo_native', 'cargo_sea_fall_trace'}}


def check_world(points, lowers):
    labels = ['launch-loaded', 'hold-loaded', 'prepared', *(['sea-fall-warning'] if lowers else []),
              'settled-map', 'picked-shore']
    if ([point['id'] for point in points] != labels
            or [point['state']['turn'] for point in points] != [2] * 3 + [3] * (len(labels) - 3)):
        raise ProtocolError('Original cargo sea fall lost its bounded turn checkpoints')
    states = [point['state'] for point in points]
    for name, state in zip(labels, states, strict=True):
        emerged = lowers and name in {'sea-fall-warning', 'settled-map', 'picked-shore'}
        if ({row['id'] for row in state['players']} != bloom.ROSTER or set(state['research']) != bloom.ROSTER
                or {row['owner'] for row in state['bases']} != bloom.ROSTER
                or {row['owner'] for row in state['units']} != bloom.ROSTER
                or set(state['ecology']['treasuries']) != bloom.ROSTER
                or len(state['bases']) != 7 or len(state['units']) != (7 if emerged else 8)):
            raise ProtocolError('Original cargo sea fall lost an all-faction world census')
        terrain = state['terrain']
        coast = [[72, 50], [96 if emerged else 72, 50 if name in labels[:2] else 59], [72, 50], [96, 64]]
        if (rising.samples(state) != coast or terrain['tile_count'] != 1600 or terrain['land_to_water']
                or terrain['water_to_land'] != ([SHORE] if emerged else [])
                or terrain['altitude_band_counts'] != ({'2': 30, '3': 1570} if emerged else {'2': 31, '3': 1569})):
            raise ProtocolError('Original cargo sea fall lost its coastal contour and emerged tile scope')
        native = state['cargo_native']
        actors = [RELEASED] if emerged else [SCOUT, dict(SHIP, order=0) if name == 'launch-loaded' else
                                             dict(SHIP, spent=0) if state['turn'] == 3 else SHIP]
        units = [unit for unit in state['units'] if unit['owner'] == GAIANS]
        projection = [(unit['native_slot'], [unit['x'], unit['y']], unit['prototype_id'], unit['order_code'],
                       unit['movement_spent_thirds'], unit['damage']) for unit in units]
        expected = [(row['slot'], row['tile'], row['prototype'], row['order'], row['spent'], row['damage'])
                    for row in actors]
        selection = [1, 7] if name == 'launch-loaded' else [1, 0] if emerged and name != 'sea-fall-warning' else [0, -1]
        camera = [0, *SHORE] if name == 'picked-shore' else [0, *CITY]
        if (native['actors'] != actors or projection != expected or native['selection'] != selection
                or native['camera'] != camera):
            raise ProtocolError('Original loaded Transport, Scout order, link or map location changed')
    return states


def check_events(events, states, progress):
    lowers = progress == 19
    prepared = rising.schedule([1, 20, progress, -1, 0, 0])
    advanced = dict(prepared, progress=progress + 1)
    applied = rising.schedule([1, 20, 0, 0, -1, 0])
    expected = [('schedule-check', prepared), ('progress-write', advanced)]
    if lowers:
        expected += [(name, applied) for name in ('climate-entry', 'vehicle-remove-entry', 'vehicle-remove-return',
                                                  'climate-return', 'sea-fall-notice')]
    if [(event['kind'], event['climate']) for event in events] != expected:
        raise ProtocolError('Original loaded Transport lost its native schedule, removal or notice chronology')
    for index, event in enumerate(events):
        removed = index >= 4
        result = [RELEASED] if removed else [SCOUT, SHIP]
        if ((event['turn'], event['active_slot'], event['bases'], event['units']) != (3, 7, 7, 7 if removed else 8)
                or event['gaian'] != result or event['tiles'] != rising.samples(states[3 if index >= 5 else 2])
                or event.get('slot') != (7 if index == 3 else None)):
            raise ProtocolError('Original falling-sea removal call disagrees with the native vehicle or terrain state')
    expected_states = [rising.schedule([0] * 6)] * 2 + [prepared] + [applied if lowers else advanced] * (len(states) - 3)
    if [state['sea_level'] for state in states] != [dict(row, shoreline_contour_at_zero=60) for row in expected_states]:
        raise ProtocolError('Original climate call chronology disagrees with independent world checkpoints')


def check_paint(states, lowers):
    def labels(state):
        view = state['sea_level_presentation']
        if (view['space'], view['size']) != (VIEWPORT_SPACE, [1024, 768]):
            raise ProtocolError('Original cargo sea fall changed the measured viewport space')
        return {key: value['label'] for key, value in view['elements'].items() if 'label' in value}

    expected = {key: label for key, label, _, _ in HUD[lowers]}
    expected.update({'mission-year': 'MISSION YEAR 2103', 'coordinates': '(21,67)', 'unit-name': 'SCOUT PATROL'})
    settled, picked = states[-2:]
    if (labels(states[0]) != {'selected-unit': 'TRANSPORT', 'cargo': 'CARGO: 1/2', 'tile-terrain': 'OCEAN SHELF',
                             'tile-coordinates': '(21,67)', 'year': 'MISSION YEAR 2102'}
            or labels(picked) != expected or physical_world(settled) != physical_world(picked)
            or settled['terrain'] != picked['terrain']):
        raise ProtocolError('Original loaded and inspected shore HUD disagrees with its native checkpoints')
    if lowers and labels(states[3]) != {'caption': 'CHIEF PLANETOLOGIST', 'message': falling.WARNING, 'ok': 'OK'}:
        raise ProtocolError('Original falling sea lost its measured warning controls')


def normalize(points, fixture, events):
    progress = fixture['initial_progress']
    if (progress not in (18, 19) or fixture['shore_tile'] != SHORE or fixture['contour_before'] != 50
            or fixture['contour_prepared'] != 59 or fixture['schedule'] != {'step': 1, 'threshold': 20, 'pending': -1}):
        raise ProtocolError('Original cargo sea fall changed its declared fixture')
    lowers = progress == 19
    states = check_world(points, lowers)
    check_events(events, states, progress)
    check_paint(states, lowers)
    return {'shore_tile': SHORE, 'sea_level_after': states[-1]['sea_level']['sea_level'],
            'transport_survives': not lowers, 'scout_survives': True, 'events': events}


def compare_cases(rows):
    control, lowered = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for name in ('launch-loaded', 'hold-loaded', 'prepared'):
        for key in ('terrain', 'lowland_tiles', 'cargo_native'):
            if control[name][key] != lowered[name][key]:
                raise ProtocolError('Original loaded-Transport pair diverged before the declared due-turn difference')
        if physical_world(control[name]) != physical_world(lowered[name]):
            raise ProtocolError('Original loaded-Transport pair changed the prepared all-player world')
    before, after = control['settled-map'], lowered['settled-map']
    expected = deepcopy(physical_world(before))
    expected['units'] = [unit for unit in expected['units'] if unit['native_slot'] != 7]
    expected['units'][0]['order_code'] = 0
    city, shore = (tuple(CITY), tuple(SHORE))
    before_city, after_city = [state['lowland_tiles']['records'][3] for state in (before, after)]
    if (physical_world(after) != expected or rising.differences(before, after) != {city, shore}
            or (before_city[9] ^ after_city[9]) != 0x40000000 or before_city[:9] + before_city[10:] != after_city[:9] + after_city[10:]
            or lowered['sea-fall-warning']['terrain'] != after['terrain']):
        raise ProtocolError('Original sea fall changed the settled world outside the observed loaded ship or tile differences')
