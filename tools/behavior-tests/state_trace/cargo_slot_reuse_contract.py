"""Validate original replacement Transport allocation and boarding after sea fall."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import cargo_post_sea_fall_contract as post
from ui.spatial import VIEWPORT_SPACE
from ui.workshop_naval_launch_contract import BUILD_NOTICE, SHIP


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/cargo-slot-reuse.json'
DOCUMENT = SOURCE.parent / 'cargo-slot-reuse-contract.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-cargo-post-sea-fall.json'
PREFIX_CASE = 'gaian-original-scout-post-sea-fall-west-fall'
PROFILE = 'cargo-slot-reuse-v1'
CITY = post.prior.CITY
PROJECT = 68
SCOUT = dict(post.prior.RELEASED, tile=CITY)
SHIP_ACTOR = dict(post.prior.SHIP, tile=CITY, order=0, spent=0)
BOARD_LABEL = 'SENTRY/BOARD TRANSPORT'


def city(state):
    base, = [row for row in state['bases'] if row['owner'] == post.prior.GAIANS]
    if (base['native_slot'], base['x'], base['y'], base['project']['id']) != (0, *CITY, PROJECT):
        raise ProtocolError('Original replacement Transport lost its Workshop project in the same base')
    return base


def physical(state):
    return {key: value for key, value in post.physical_world(state).items()
            if key not in {'cargo_slot_reuse_presentation', 'cargo_slot_reuse_port', 'cargo_slot_reuse_trace'}}


def expected_unit(actors, slot):
    record, = [row for row in actors if row['native_slot'] == slot]
    return record


def check_world(points, fixture, build):
    phases = ['after-west', 'prepared', 'new-round']
    if build:
        phases += ['inspect-empty', 'action-main', 'action-menu', 'board-scout']
    if [row['id'] for row in points] != phases:
        raise ProtocolError('Original replacement Transport lost its captured route')
    states = {row['id']: row['state'] for row in points}
    roster = post.prior.bloom.ROSTER
    for index, (phase, state) in enumerate(states.items()):
        settled = index >= 2
        new_ship = settled and build
        scout = dict(SCOUT, spent=0 if settled else 3, order=int(phase == 'board-scout'))
        actors = [scout, SHIP_ACTOR] if new_ship else [scout]
        mode = [0, -1] if not settled else [1, 7 if phase in {'inspect-empty', 'board-scout'} else 0]
        wanted = 1 if index == 0 else fixture['declared_minerals'] if index == 1 else 0 if build else 2
        if (state['turn'] != (4 if settled else 3) or len(state['units']) != (8 if new_ship else 7)
                or {row['owner'] for row in state['units']} != roster or {row['owner'] for row in state['bases']} != roster
                or {row['id'] for row in state['players']} != roster or set(state['research']) != roster
                or set(state['ecology']['treasuries']) != roster or len(state['bases']) != 7
                or state['terrain']['tile_count'] != 1600 or city(state)['resources']['minerals'] != wanted
                or state['cargo_native'] != {'actors': actors, 'selection': mode, 'camera': [0, *post.prior.SHORE]}):
            raise ProtocolError('Original replacement Transport changed guarded world, stock, cargo or selection')
        for actor in actors:
            unit = expected_unit(state['units'], actor['slot'])
            if (unit['owner'], [unit['x'], unit['y']], unit['prototype_id'], unit['order_code'],
                    unit['movement_spent_thirds'], unit['damage'], unit['home_native_slot']) != (
                        post.prior.GAIANS, CITY, actor['prototype'], actor['order'], actor['spent'], 0,
                        -1 if actor['slot'] == 0 else 0):
                raise ProtocolError('Original replacement Transport or Scout differs between native and all-player views')
        if settled and state['cargo_slot_reuse_port'] != {
            'design': SHIP, 'garrison': [0, 7] if new_ship else [0], 'modal_state': int(phase == 'action-menu'),
        }:
            raise ProtocolError('Original replacement Transport lost its real design, garrison or menu state')
    before, prepared = (states[key] for key in ('after-west', 'prepared'))
    expected = deepcopy(physical(before))
    city(expected)['resources']['minerals'] = fixture['declared_minerals']
    if (physical(prepared) != expected or prepared['terrain'] != before['terrain']
            or prepared['lowland_tiles'] != before['lowland_tiles']):
        raise ProtocolError('Original replacement mineral input changed unrelated state')
    if build:
        baseline = states['new-round']
        for phase in phases[3:]:
            after = states[phase]
            expected = deepcopy(physical(baseline))
            if phase == 'board-scout':
                expected_unit(expected['units'], 0)['order_code'] = 1
            if (physical(after) != expected or after['terrain'] != baseline['terrain']
                    or after['lowland_tiles'] != baseline['lowland_tiles']):
                raise ProtocolError('Original replacement Transport inspection or boarding changed another native field')
    return states


def check_paint(states, build):
    for phase, state in list(states.items())[2:]:
        paint = state['cargo_slot_reuse_presentation']
        ship = phase in {'inspect-empty', 'board-scout'}
        expected = {'unit': 'TRANSPORT' if ship else 'SCOUT PATROL', 'moves': 'MOVES: 3' if ship else 'MOVES: 1',
                    'orders': 'NO ORDERS', 'coordinates': '(19,67)', 'height': 'ELEV: 285M',
                    'terrain': 'FLAT & ARID', 'mission-year': 'MISSION YEAR 2104',
                    'stack-focus': 'Transport' if ship else 'Scout Patrol'}
        if build:
            expected['production-notice'] = BUILD_NOTICE
        if ship:
            expected['cargo'] = 'CARGO: 0/2' if phase == 'inspect-empty' else 'CARGO: 1/2'
        menu = {row['id']: row for row in paint['menu']}
        if phase == 'action-menu':
            board = menu.get('command-board', {})
            if (board.get('label'), board.get('tone'), menu.get('action-header', {}).get('selected')) != (BOARD_LABEL, 'light', True):
                raise ProtocolError('Original replacement Transport lost its actual enabled boarding control')
        elif set(menu) != ({'main-menu', 'action-header', 'action-label'} if phase in {'action-main', 'board-scout'} else set()):
            raise ProtocolError('Original replacement Transport main menu lifecycle differs')
        left = 209 if ship or not build else 275
        if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
                or {key: value['label'] for key, value in paint['elements'].items()} != expected
                or paint['elements']['stack-focus']['bounds'] != [left, 707, left + 65, 755]):
            raise ProtocolError('Original replacement Transport cargo or original viewport projection changed')


def check_events(events, fixture, build):
    names = ['base-production-entry', *(['vehicle-create-entry', 'vehicle-create-return'] if build else []),
             'base-production-return']
    if [row['kind'] for row in events] != names:
        raise ProtocolError('Original replacement Transport lost its verified production and allocation chronology')
    expected_minerals = [fixture['declared_minerals'], *([0, 0, 0] if build else [2])]
    for index, (row, minerals) in enumerate(zip(events, expected_minerals, strict=True)):
        created = build and index >= 2
        if ((row['turn'], row['owner'], row['x'], row['y'], row['project_id'], row['units'], row['minerals'])
                != (4, 1, *CITY, PROJECT, 8 if created else 7, minerals)
                or row.get('slot') != (7 if build and index == 2 else None)
                or row['gaian'] != ([SCOUT, SHIP_ACTOR] if created else [SCOUT])):
            raise ProtocolError('Original replacement Transport call changed its guarded owner, slot or raw link')


def normalize(points, fixture, events):
    if (fixture['profile'], fixture['prefix_case'], fixture['city'], fixture['project_id'], fixture['initial_turn'],
            fixture['next_turn'], fixture['natural_minerals']) != (PROFILE, PREFIX_CASE, CITY, PROJECT, 3, 4, 1):
        raise ProtocolError('Original replacement Transport changed its declared scenario')
    if fixture['declared_minerals'] not in (1, 31):
        raise ProtocolError('Original replacement Transport stock input was undeclared')
    build = fixture['declared_minerals'] == 31
    states = check_world(points, fixture, build)
    check_paint(states, build)
    check_events(events, fixture, build)
    return {'replacement_slot': 7 if build else None, 'scout_raw_link': 7,
            'cargo_before_boarding': 0 if build else None, 'cargo_after_boarding': 1 if build else None,
            'events': events}


def compare_cases(rows):
    control, built = [{row['id']: row['state'] for row in item['output']['checkpoints']} for item in rows]
    expected_prepared = deepcopy(physical(control['prepared']))
    city(expected_prepared)['resources']['minerals'] = 31
    expected_settled = deepcopy(physical(control['new-round']))
    city(expected_settled)['resources']['minerals'] = 0
    expected_settled['units'].append(expected_unit(built['new-round']['units'], 7))
    if (control['after-west'] != built['after-west'] or physical(built['prepared']) != expected_prepared
            or physical(built['new-round']) != expected_settled
            or control['new-round']['terrain'] != built['new-round']['terrain']):
        raise ProtocolError('Original replacement Transport pair diverged beyond the stock or ship')
