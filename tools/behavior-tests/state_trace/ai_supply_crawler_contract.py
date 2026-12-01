"""Validate the original Hive Crawler’s route and the paired nutrient result."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.ai_hive_chopper_contract import ROSTER
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-supply-crawler.json'
DOCUMENT = SOURCE.parent / 'ai-supply-crawler-contract.md'
PROFILE = 'ai-supply-crawler-home-nutrients-v1'
CRAWLER, BASE = 2, 1
BONUS = {'faction': 'HIVE', 'starting_unit_id': 5, 'technology': 'IndAuto'}
DESIGN = {'id': 5, 'name': 'Supply Crawler', 'components': [0, 20, 0, 1], 'abilities': 0,
          'chassis_speed': 1, 'domain': 0}
PATH = [[1, 3], [3, 3], [5, 3]]
HIVE_HOME = 'base:player:2:1:3:0'
MINERAL_SITES = [[1, 3], [9, 13], [12, 8], [14, 60], [19, 67], [32, 20], [37, 53]]
CHECKPOINTS = {'held': 1, 'prepared': 1, **{f'year-{turn}': turn for turn in range(2, 6)}}


def check_input(fixture):
    expected = {'kind': 'original-hive-stock-crawler-with-declared-home',
                'profile': PROFILE, 'width': 40, 'height': 80, 'terrain': 'farm-resource',
                'faction': 'GAIANS', 'difficulty': 'Citizen', 'reference_rng_seed': 1,
                'mineral_resource_sites': MINERAL_SITES, 'source_bonus': BONUS,
                'initial_home_slot': fixture['initial_home_slot']}
    if fixture != expected or expected['initial_home_slot'] not in (-1, BASE):
        raise ProtocolError('Original Crawler case lost its declared source, home or terrain input')


def check_fixture(held, prepared, home):
    expected = deepcopy(held)
    if home == BASE:
        expected['units'][CRAWLER].update(home_native_slot=BASE, home_base=HIVE_HOME)
    if prepared != expected:
        raise ProtocolError('Original Crawler home input changed another actor, tile or resource')


def check_presentation(state):
    native, paint = (state['presentation'][key] for key in ('native', 'paint'))
    year = state['turn']
    expected = {'mission-year': (f'MISSION YEAR {2100 + year}', [789, 729, 890 if year == 4 else 889, 738]),
                'turn-complete': ('TURN COMPLETE', [839, 579, 957, 589]),
                'gaia-city': ("GAIA'S LANDING", [488, 331, 569, 342])}
    observed = {key: (value['label'], value['bounds']) for key, value in paint['elements'].items()}
    if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768]) or observed != expected
            or native['camera'][:3] != [0, 19, 67] or native['modal_state'] != 0
            or native['battle_rectangles'] or native['hud_mode'] != 0):
        raise ProtocolError('Original Crawler map missed the measured location or control')


def resource_result(state, home):
    base = state['hive_resources']
    year = state['turn']
    extra = 3 if home == BASE and year == 5 else 0
    intake = (base['nutrient_intake'], base['nutrient_intake_2'], base['nutrient_surplus'],
              base['nutrients_stored'], base['minerals_stored'])
    if (intake != (5, 5 + extra, 3 + extra, (year - 1) * 3 + extra, 5 + (year - 1) * 3)
            or (base['x'], base['y'], base['owner'], base['population'], base['mask'], base['nutrient_consumption'])
                != (1, 3, 2, 1, 3, 2)):
        raise ProtocolError('Original Crawler receiving base disagrees with the observed nutrient or mineral account')
    return {'raw_intake': intake[0], 'adjusted_intake': intake[1], 'surplus': intake[2],
            'nutrients_stored': intake[3], 'minerals_stored': intake[4]}


def check_world(state, phase, home):
    unit = state['units'][CRAWLER]
    cities = state['bases']
    year = CHECKPOINTS[phase]
    if ({p['id'] for p in state['players']} != ROSTER or set(state['research']) != ROSTER
            or {row['owner'] for row in state['units']} != ROSTER or {row['owner'] for row in cities} != ROSTER
            or set(state['diplomacy']['relationships']) != ROSTER or len(state['units']) != 8 or len(cities) != 7
            or state['terrain']['tile_count'] != 1600 or state['design'] != DESIGN
            or state['research']['player:2']['owned_tech_ids'] != [43, 46]):
        raise ProtocolError('Original Crawler lost the stock design or the seven-faction world')
    tile = PATH[min(year - 1, 2)]
    order = [0, 24, 0, 3, 3][year - 1]
    spent = 0 if year == 1 else 3
    actor = (unit['native_slot'], unit['owner'], unit['prototype_id'], [unit['x'], unit['y']], unit['damage'],
             unit['home_native_slot'], unit['home_base'], unit['order_code'], unit['movement_spent_thirds'])
    probe = {'order_words': [-1, -1] if year == 1 else PATH[2], 'adjacent_order_bytes': [0, 0], 'work': 0}
    if (state['turn'] != year or actor != (CRAWLER, 'player:2', 5, tile, 0, home,
                                          HIVE_HOME if home == BASE else None, order, spent)
            or state['crawler_order'] != probe):
        raise ProtocolError('Original Crawler route or home binding differs from the native observation')
    terrain = state['terrain']['route_tiles']
    if ([row[1:3] for row in terrain] != PATH
            or any((row[3] >> 5, row[4], row[7], row[9] & 0x8000) != (3, 64, 2, 0x8000) for row in terrain)
            or not terrain[0][9] & 0x20000
            or any(not row[9] & 0x20000000 for row in terrain[1:])
            or not terrain[PATH.index(tile)][9] & 2):
        raise ProtocolError('Original Crawler left its native farm/resource tiles or occupancy')
    check_presentation(state)
    return resource_result(state, home)


def actor(tile, order, spent, home, target=None):
    return {'slot': CRAWLER, 'owner': 2, 'prototype_id': 5, 'x': tile[0], 'y': tile[1], 'damage': 0, 'morale': 1,
            'order': order, 'spent': spent, 'home': home, 'work': 0, 'order_words': PATH[2] if target is None else target,
            'adjacent_order_bytes': [0, 0]}


def check_events(events, home):
    turns = [(e['faction'], e['active'], e['turn']) for e in events if e['kind'] == 'enemy-turn']
    needed = [(slot, slot, year + (slot == 0)) for year in range(1, 5) for slot in (2, 3, 4, 5, 6, 7, 0)]
    if (len(events) != 56 or turns != needed or any((e['base_count'], e['unit_count']) != (7, 8) for e in events)
            or any(e['active'] != 2 for e in events if 'actor' in e)):
        raise ProtocolError('Original Crawler trace missed part of the four original rival rounds')
    expected = [
        (1, 1, 'crawler-action-entry', actor(PATH[0], 0, 0, home, [-1, -1]), None),
        (2, 1, 'crawler-order-write', actor(PATH[0], 24, 0, home, [-1, -1]), None),
        (10, 1, 'crawler-position-write', actor(PATH[1], 24, 3, home), None),
        (11, 1, 'crawler-action-return', actor(PATH[1], 24, 3, home), 0),
        (19, 2, 'crawler-action-entry', actor(PATH[1], 24, 0, home), None),
        (27, 2, 'crawler-position-write', actor(PATH[2], 24, 3, home), None),
        (28, 2, 'crawler-order-write', actor(PATH[2], 0, 3, home), None),
        (29, 2, 'crawler-action-return', actor(PATH[2], 0, 3, home), 0),
        (37, 3, 'crawler-action-entry', actor(PATH[2], 0, 0, home), None),
        (38, 3, 'crawler-order-write', actor(PATH[2], 24, 0, home), None),
        (39, 3, 'crawler-order-write', actor(PATH[2], 3, 0, home), None),
        (40, 3, 'crawler-action-return', actor(PATH[2], 3, 3, home), 0),
        (48, 4, 'crawler-action-entry', actor(PATH[2], 3, 0, home), None),
        (49, 4, 'crawler-action-return', actor(PATH[2], 3, 3, home), 0),
    ]
    for index, year, kind, state, result in expected:
        row = events[index]
        if (row['turn'], row['kind'], row['actor'], row.get('result')) != (year, kind, state, result):
            raise ProtocolError('Original Crawler changed its action, order, position or home field')
    for flags in (events[3:10], events[20:27]):
        for write in flags:
            state = write['actor']
            tile = [state['x'], state['y']]
            if write['kind'] != 'crawler-position-write' or min(tile) >= 0 or state != actor(tile, 24, 3, home):
                raise ProtocolError('Original Crawler position writes missed their scoped relocation substeps')


def normalize(points, fixture, events):
    check_input(fixture)
    if [p['id'] for p in points] != list(CHECKPOINTS):
        raise ProtocolError('Original Crawler route lost a declared checkpoint')
    home = fixture['initial_home_slot']
    held, prepared = (p['state'] for p in points[:2])
    check_fixture(held, prepared, home)
    resources = {p['id']: check_world(p['state'], p['id'], -1 if p['id'] == 'held' else home) for p in points}
    check_events(events, home)
    return {'crawler_slot': CRAWLER, 'home_slot': home, 'route': PATH, 'assignment_write_index': 39,
            'settled_orders': [0, 24, 0, 3, 3], 'hive_resources': resources, 'events': events}
