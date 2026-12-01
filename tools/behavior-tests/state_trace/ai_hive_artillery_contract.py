"""Validate two observed choices in the original Hive artillery action."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.ai_hive_chopper_contract import ROSTER, check_presentation


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-artillery.json'
DOCUMENT = SOURCE.parent / 'ai-hive-artillery-contract.md'
PROFILE = 'ai-hive-artillery-target-position-v1'
SOURCE_UNIT = 'Laser Artillery, Infantry, Laser, Scout, 0, 0, 0, None, -1, 00000000001000000000000000'
BONUS = {'faction': 'HIVE', 'starting_unit_id': 23}
DESIGN = {'id': 23, 'name': 'Laser Artillery', 'components': [0, 1, 0, 1], 'abilities': 32768,
          'chassis_speed': 1, 'domain': 0}
TURN_CONTROL = [890, 584]
SITES = {'hive': [1, 3], 'gaia': [19, 67], 'artillery': [1, 5]}
TARGETS = {'far': [3, 3], 'adjacent': [2, 6]}


def check_input(fixture):
    target = fixture['sites'].get('scout')
    if (target not in TARGETS.values() or fixture['sites'] != dict(SITES, scout=target)
            or (fixture['source_bonus'], fixture['source_unit'], fixture['target_actor_visibility_mask'],
                fixture['bilateral_status_word']) != (BONUS, SOURCE_UNIT, 4, 24)):
        raise ProtocolError('Original artillery case omits a declared scenario input')


def check_fixture(held, ready, target):
    actors = deepcopy(held['units'])
    actors[0].update(x=target[0], y=target[1], visibility_mask=4)
    gun = SITES['artillery']
    actors[2].update(x=gun[0], y=gun[1])
    relations = deepcopy(held['diplomacy'])
    for a, b in ((1, 2), (2, 1)):
        statuses = relations['relationships'][f'player:{a}']['status']
        if statuses[b] != 0:
            raise ProtocolError('Original artillery starts with an already-known directed status')
        statuses[b] = 24
    if (ready['units'] != actors or ready['diplomacy'] != relations or held['units'][0]['visibility_mask'] != 0
            or any(held[key] != ready[key] for key in ('map', 'players', 'bases', 'research', 'design'))):
        raise ProtocolError('Original artillery fixture changed an unrelated actor, city or relationship')
    terrain = deepcopy(held['terrain'])
    sites = terrain['sites']
    if sites['gaia'][9] & 3 != 3 or sites['hive'][9] & 3 != 3:
        raise ProtocolError('Original artillery fixture did not start with both occupied cities')
    sites['gaia'][9] &= ~2
    for label, owner in (('artillery', 2), ('scout', 1)):
        row = sites[label]
        if (row[3] >> 5, row[6] & 4, row[7], row[9] & 3) != (3, 4, 2, 0):
            raise ProtocolError('Original artillery target or gun starts outside empty Hive-visible land')
        row[8] = owner
        row[9] |= 2
    if ready['terrain'] != terrain:
        raise ProtocolError('Original artillery fixture changed unrelated terrain or visibility')


def gun_actor(tile, order, spent):
    return {'slot': 2, 'x': tile[0], 'y': tile[1], 'owner': 2, 'damage': 0, 'order': order,
            'prototype_id': 23, 'morale': 1, 'spent': spent}


def check_events(events, target):
    far = target == TARGETS['far']
    four = ['artillery-action-entry', 'battle-entry', 'battle-return', 'artillery-action-return']
    trio = ['artillery-action-entry', 'battle-entry', 'artillery-action-return']
    body = four * 2 + ['battle-entry', 'battle-entry'] + four * 4 if far else trio
    kinds = ['enemy-turn'] + body + ['enemy-turn'] * 6
    turn_sequence = [(row['faction'], row['turn']) for row in events if row['kind'] == 'enemy-turn']
    if ([row['kind'] for row in events] != kinds
            or turn_sequence != [(slot, 1) for slot in range(2, 8)] + [(0, 2)]
            or any((row['unit_count'], row['base_count']) != (8, 7) for row in events)
            or any((row['active'], row['turn']) != (2, 1) for row in events[:len(body) + 1])):
        raise ProtocolError('Original artillery event order, damage writes or faction turns differ')
    indices = [2, 6, 12, 16, 20, 24] if far else [2]
    start = gun_actor(SITES['artillery'], 24, 0)
    attacker = {key: value for key, value in start.items() if key != 'spent'}
    actions = []
    for index in indices:
        prior, fight = events[index - 1:index + 1]
        if (prior['actor'] != start or fight['attacker'] != attacker
                or (fight['target'], fight['offset'], fight['table_offset'], fight['option'])
                   != (target, 9 if far else 2, int(far), int(far))):
            raise ProtocolError('Original artillery actor, target or native battle option differs')
        outcome = {'battle_event_index': index, 'option': fight['option'], 'target_tile': target}
        if far:
            returned = events[index + 1]
            defender = returned['defender']
            if (returned['artillery'] != start or returned['result'] != 0
                    or (defender['slot'], defender['owner'], defender['prototype_id'], defender['x'], defender['y'],
                        defender['damage']) != (0, 1, 2, *target, 0)):
                raise ProtocolError('Original artillery battle return changed the gun or defender')
            outcome['battle_result'] = returned['result']
        departure = events[index + 1 + int(far)]
        end_actor = start if far else gun_actor(SITES['hive'], 0, 3)
        if (departure['actor'], departure['result']) != (end_actor, int(far)):
            raise ProtocolError('Original artillery did not return with the observed location, order and movement')
        outcome['action_result'] = departure['result']
        actions.append(outcome)
    if far:
        other = [(e['attacker']['slot'], e['attacker']['owner'], e['target'], e['option']) for e in events[9:11]]
        if other != [(1, 2, target, 0), (0, 1, SITES['hive'], 0)]:
            raise ProtocolError('Original artillery route changed other actors’ recorded evaluations')
    return actions


def check_world(state, phase, target):
    settled = phase == 'settled'
    far = target == TARGETS['far']
    gun, scout = state['units'][2], state['units'][0]
    if ({row['id'] for row in state['players']} != ROSTER or set(state['research']) != ROSTER
            or {row['owner'] for row in state['bases']} != ROSTER or {row['owner'] for row in state['units']} != ROSTER
            or set(state['diplomacy']['relationships']) != ROSTER or len(state['bases']) != 7 or len(state['units']) != 8
            or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original artillery checkpoint lost part of the seven-faction world')
    gun_tile = SITES['hive'] if phase == 'held' or (settled and not far) else SITES['artillery']
    gun_state = (gun['native_slot'], gun['owner'], gun['prototype_id'], [gun['x'], gun['y']], gun['damage'],
                 gun['order_code'], gun['movement_spent_thirds'])
    if (state['design'] != DESIGN or state['turn'] != (2 if settled else 1)
            or gun_state != (2, 'player:2', 23, gun_tile, 0, 24 if settled and far else 0, 3 if settled and not far else 0)
            or (scout['native_slot'], scout['owner'], scout['prototype_id'], [scout['x'], scout['y']], scout['damage'],
                scout['order_code'], scout['movement_spent_thirds'])
                != (0, 'player:1', 2, SITES['gaia'] if phase == 'held' else target, 0, 2, 0)):
        raise ProtocolError('Original artillery world changed the observed design, unit damage or positions')
    if state['presentation']['native']['camera'][:3] != [0, 19, 67]:
        raise ProtocolError('Original artillery checkpoint shows a different map camera')
    check_presentation(state, phase)


def normalize(points, fixture, events):
    check_input(fixture)
    if [row['id'] for row in points] != ['held', 'prepared', 'settled']:
        raise ProtocolError('Original artillery route omitted a checkpoint')
    target = fixture['sites']['scout']
    held, ready, settled = (point['state'] for point in points)
    check_fixture(held, ready, target)
    for point in points:
        check_world(point['state'], point['id'], target)
    for key in ('units', 'bases'):
        if {(row['id'], row['owner']) for row in ready[key]} != {(row['id'], row['owner']) for row in settled[key]}:
            raise ProtocolError('Original artillery turn replaced a unit or city')
    return {'artillery_slot': 2, 'artillery_owner': 'player:2', 'target_slot': 0, 'target_damage_before': 0,
            'target_damage_after': 0, 'target_damage_write_count': 0,
            'actions': check_events(events, target), 'events': events}
