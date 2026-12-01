"""Validate the measured original Hive Needlejet evaluation and flight."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.ai_hive_chopper_contract import ROSTER, check_presentation


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-needlejet.json'
DOCUMENT = SOURCE.parent / 'ai-hive-needlejet-contract.md'
PROFILE = 'ai-hive-needlejet-vacant-capital-v1'
BONUS = {'faction': 'HIVE', 'starting_unit_id': 2, 'starting_technology': 'DocAir'}
RECIPE = (5, 0, 0, 1)
DESIGN_SLOT = 128
DESIGN = {'id': DESIGN_SLOT, 'name': 'Gun Penetrator', 'components': list(RECIPE), 'abilities': 0,
          'chassis_speed': 8, 'domain': 2}
TURN_CONTROL = [890, 584]
SITES = {'hive': [1, 3], 'gaia': [19, 67], 'air': [19, 69], 'scout': [21, 67]}
KNOWN_SITES = ('air', 'scout', 'gaia')
PATH = [[17, 69], [16, 68], [15, 67], [14, 66], [13, 65],
        [12, 64], [11, 63], [10, 62], [9, 61], [8, 60]]
TARGET_SLOTS = (0, 3, 4, 5, 6, 7)


def check_fixture(held, ready):
    actors = deepcopy(held['units'])
    actors[0]['visibility_mask'] = 4
    actors[2].update(x=19, y=69, prototype_id=DESIGN_SLOT, prototype='gun-penetrator')
    relations = deepcopy(held['diplomacy'])
    for source, peer in ((1, 2), (2, 1)):
        statuses = relations['relationships'][f'player:{source}']['status']
        if statuses[peer] != 0:
            raise ProtocolError('Original Needlejet fixture begins with an already-known relationship')
        statuses[peer] = 24
    if (ready['units'] != actors or ready['diplomacy'] != relations
            or any(held[key] != ready[key] for key in ('map', 'players', 'bases', 'research', 'design'))
            or held['units'][0]['visibility_mask'] != 0):
        raise ProtocolError('Original Needlejet fixture changed an unrelated actor, city, design or relationship')
    terrain = deepcopy(held['terrain'])
    for label in KNOWN_SITES:
        row = terrain['sites'][label]
        if row[3] >> 5 != 3 or row[6] != 2:
            raise ProtocolError('Original Needlejet fixture started outside the declared land and visibility')
        row[6] = 6
    air = terrain['sites']['air']
    if air[9] & 3:
        raise ProtocolError('Original Needlejet entry tile was occupied')
    air[8] = 2
    air[9] |= 2
    city, = [row for row in terrain['base_visibility'] if row['owner'] == 'player:1']
    if city['mask'] != 2:
        raise ProtocolError('Original Needlejet fixture began with different city visibility')
    city['mask'] = 6
    if ready['terrain'] != terrain:
        raise ProtocolError('Original Needlejet fixture changed an unrelated tile or city visibility')


def air_actor(tile, spent, order):
    return {'slot': 2, 'owner': 2, 'prototype_id': DESIGN_SLOT, 'x': tile[0], 'y': tile[1],
            'damage': 0, 'order': order, 'morale': 1, 'spent': spent}


def check_flight(events, ready):
    turns = [(row['faction'], row['turn']) for row in events if row['kind'] == 'enemy-turn']
    if (len(events) != 113 or turns != [(faction, 1) for faction in range(2, 8)] + [(0, 2)]
            or events[0]['kind'] != 'enemy-turn'
            or any((row['unit_count'], row['base_count']) != (8, 7) for row in events)):
        raise ProtocolError('Original Needlejet omitted part of the ordinary seven-faction turn')
    targets = []
    for index, slot in enumerate(TARGET_SLOTS, start=2):
        actor = ready['units'][slot]
        target = [actor['x'], actor['y']]
        call = events[index]
        aircraft = air_actor(SITES['air'], 0, 0)
        del aircraft['spent']
        if (call['kind'] != 'battle-fight' or call['option'] != 0 or call['target'] != target
                or call['attacker'] != aircraft or actor['native_slot'] != slot or target == SITES['gaia']):
            raise ProtocolError('Original Needlejet target evaluation differs or commits an attack')
        targets.append({'event_index': index, 'slot': slot, 'owner': actor['owner'], 'tile': target})
    cursor, previous, flight = 1, SITES['air'], []
    for i, tile in enumerate(PATH):
        prior_actor = air_actor(previous, i * 3, 24 if i else 0)
        entry = events[cursor]
        if entry['kind'] != 'air-action-entry' or entry['actor'] != prior_actor:
            raise ProtocolError('Original Needlejet action did not start from its prior tile and movement expenditure')
        cursor += 1 + (len(targets) if i == 0 else 0)
        current = air_actor(tile, (i + 1) * 3, 24)
        for row in events[cursor:cursor + 7]:
            if row['kind'] != 'air-position-write':
                raise ProtocolError('Original Needlejet position rewrite omitted its intermediate state')
            actor = row['actor']
            if min(actor['x'], actor['y']) >= 0 or dict(actor, x=tile[0], y=tile[1]) != current:
                raise ProtocolError('Original Needlejet position rewrite escaped the observed aircraft or tile sequence')
        write, departure = events[cursor + 7:cursor + 9]
        if (write['kind'] != 'air-position-write' or write['actor'] != current
                or departure['kind'] != 'air-action-return' or departure['actor'] != current
                or departure['result'] != 0):
            raise ProtocolError('Original Needlejet completed flight tile, spent movement or return changed')
        flight.append({'event_index': cursor + 7, 'tile': tile, 'movement_spent_thirds': current['spent']})
        cursor += 9
        previous = tile
    if (any(row['kind'] != 'enemy-turn' for row in events[cursor:])
            or any((row['active'], row['turn']) != (2, 1) for row in events[:cursor])):
        raise ProtocolError('Original Needlejet flight escaped the Hive turn')
    return targets, flight


def check_world(state, phase, expected_aircraft, turn):
    plane, scout = state['units'][2], state['units'][0]
    actual = ([plane['x'], plane['y']], plane['prototype_id'], plane['movement_spent_thirds'], plane['order_code'])
    city, = [base for base in state['bases'] if base['owner'] == 'player:1']
    gaia = state['terrain']['sites']['gaia']
    if ({row['id'] for row in state['players']} != ROSTER or set(state['research']) != ROSTER
            or {row['owner'] for row in state['bases']} != ROSTER or {row['owner'] for row in state['units']} != ROSTER
            or set(state['diplomacy']['relationships']) != ROSTER or len(state['units']) != 8
            or len(state['bases']) != 7 or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original Needlejet lost part of the seven-faction world')
    if (state['turn'] != turn or state['design'] != DESIGN or state['research']['player:2']['owned_tech_ids'] != [39, 43]
            or actual != expected_aircraft or (plane['native_slot'], plane['owner'], plane['damage']) != (2, 'player:2', 0)
            or ([scout['x'], scout['y']], scout['native_slot'], scout['owner'], scout['prototype_id'], scout['damage'],
                scout['movement_spent_thirds']) != (SITES['scout'], 0, 'player:1', 2, 0, 3 if turn == 1 else 0)):
        raise ProtocolError('Original Needlejet actor, materialized design or Scout differs')
    if (gaia[1:3] != SITES['gaia'] or gaia[9] & 3 != 1 or [city['x'], city['y']] != SITES['gaia']
            or any([unit['x'], unit['y']] == SITES['gaia'] for unit in state['units'])):
        raise ProtocolError('Original Needlejet capital was occupied or changed hands')
    if state['presentation']['native']['camera'][:3] != [0, 19, 67]:
        raise ProtocolError('Original Needlejet map is centered on a different tile')
    check_presentation(state, phase)


def normalize(points, fixture, events):
    if ([row['id'] for row in points] != ['held', 'prepared', 'settled']
            or (fixture['source_bonus'], fixture['aircraft_tile'], fixture['defender_tile'], fixture['vacant_capital_tile'],
                fixture['target_actor_visibility_mask'], fixture['bilateral_status_word'])
            != (BONUS, SITES['air'], SITES['scout'], SITES['gaia'], 4, 24)):
        raise ProtocolError('Original Needlejet omitted a declared input or checkpoint')
    held, ready, settled = (point['state'] for point in points)
    check_fixture(held, ready)
    for point, details in zip(points, ((SITES['hive'], 2, 0, 0),
                                       (SITES['air'], DESIGN_SLOT, 0, 0), (PATH[-1], DESIGN_SLOT, 30, 24)), strict=True):
        phase = point['id']
        check_world(point['state'], phase, details, 2 if phase == 'settled' else 1)
    if ({(row['id'], row['owner']) for row in settled['units']} != {(row['id'], row['owner']) for row in ready['units']}
            or {(row['id'], row['owner']) for row in settled['bases']} != {(row['id'], row['owner']) for row in ready['bases']}):
        raise ProtocolError('Original Needlejet turn replaced an actor or city')
    targets, flight = check_flight(events, ready)
    return {'aircraft_slot': 2, 'aircraft_owner': 'player:2', 'evaluated_targets': targets,
            'vacant_capital_tile': SITES['gaia'], 'commit_entries': 0, 'flight': flight, 'events': events}
