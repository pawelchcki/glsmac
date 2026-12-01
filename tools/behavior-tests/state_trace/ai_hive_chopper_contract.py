"""Validate the observed original stock Chopper target evaluation and diversion."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-chopper.json'
DOCUMENT = SOURCE.parent / 'ai-hive-chopper-contract.md'
PROFILE = 'ai-hive-chopper-diversion-v1'
BONUS = {'faction': 'HIVE', 'starting_unit_id': 12}
GAIA, HIVE, AIR_START, TARGET = [19, 67], [1, 3], [1, 5], [2, 6]
TURN_CONTROL = [890, 584]
ROSTER = {f'player:{slot}' for slot in range(1, 8)}


def check_fixture(held, ready):
    wanted = deepcopy(held['units'])
    wanted[0].update(x=TARGET[0], y=TARGET[1], damage=9, visibility_mask=4)
    wanted[2].update(x=AIR_START[0], y=AIR_START[1])
    relations = deepcopy(held['diplomacy'])
    for source, peer in ((1, 2), (2, 1)):
        if relations['relationships'][f'player:{source}']['status'][peer] != 0:
            raise ProtocolError('Original Chopper fixture begins with an already-known relationship')
        relations['relationships'][f'player:{source}']['status'][peer] = 24
    if (ready['units'] != wanted or ready['diplomacy'] != relations
            or held['terrain']['outside_anchors_sha256'] != ready['terrain']['outside_anchors_sha256']
            or any(held[key] != ready[key] for key in ('map', 'players', 'bases', 'research',
                                                      'design_definitions'))):
        raise ProtocolError('Original Chopper fixture changed an unrelated actor, city, technology or tile')
    terrain = deepcopy(held['terrain']['anchors'])
    terrain['gaia'][9] &= ~2
    for label, occupier in (('air-start', 2), ('scout', 1)):
        row = terrain[label]
        if (row[3] >> 5, row[6] & 4, row[7], row[9] & 3) != (3, 4, 2, 0):
            raise ProtocolError('Original Chopper target and start must be available Hive-visible land')
        row[8] = occupier
        row[9] |= 2
    if ready['terrain']['anchors'] != terrain:
        raise ProtocolError('Original Chopper local occupancy differs from the read-back fixture')


def check_presentation(state, phase):
    native = state['presentation']['native']
    painted = state['presentation']['paint']
    elements = painted['elements']
    if ((painted['space'], painted['size']) != (spatial.VIEWPORT_SPACE, [1024, 768])
            or native['modal_state'] != 0 or native['hud_mode'] == 10 or native['battle_rectangles']
            or elements['turn-complete']['label'] != 'TURN COMPLETE'
            or elements['turn-complete']['bounds'] != [839, 579, 957, 589]
            or elements['mission-year']['label'] != f"MISSION YEAR {2100 + state['turn']}"
            or elements['mission-year']['bounds'] != [789, 729, 889, 738]
            or elements['gaia-city']['label'] != "GAIA'S LANDING"
            or elements['gaia-city']['bounds'] != [488, 331, 569, 342]):
        raise ProtocolError(f'Original Chopper {phase} camera/HUD checkpoint differs')


def check_events(events):
    turns = [(row['faction'], row['turn']) for row in events if row['kind'] == 'enemy-turn']
    kinds = ['enemy-turn', 'air-action-entry', 'battle-fight'] + ['air-position-write'] * 12 + ['air-action-return']
    if (len(events) != 22 or turns != [(faction, 1) for faction in range(2, 8)] + [(0, 2)]
            or [row['kind'] for row in events[:16]] != kinds
            or any((row['active'], row['turn']) != (2, 1) for row in events[:16])
            or any((row['unit_count'], row['base_count']) != (8, 7) for row in events)):
        raise ProtocolError('Original Chopper event order escaped its ordinary rival action or committed an attack')
    entry, evaluation, departure = (events[index] for index in (1, 2, 15))
    actor = entry['actor']
    if (actor != {'slot': 2, 'owner': 2, 'prototype_id': 12, 'x': 1, 'y': 5, 'damage': 0,
                  'order': 0, 'morale': 1, 'spent': 0}
            or evaluation['option'] != 0 or evaluation['target'] != TARGET
            or evaluation['attacker'] != {key: value for key, value in actor.items() if key != 'spent'}):
        raise ProtocolError('Original Chopper did not evaluate the visible Scout through the native battle routine')
    if (departure['result'] != 0
            or departure['actor'] != dict(actor, x=HIVE[0], y=HIVE[1], spent=24)):
        raise ProtocolError('Original Chopper action return did not carry the surviving aircraft to its capital')
    coordinate_writes = events[3:15]
    if any((row['actor']['slot'], row['actor']['owner'], row['actor']['prototype_id']) != (2, 2, 12)
           for row in coordinate_writes):
        raise ProtocolError('Original Chopper coordinate writes escaped the observed aircraft slot')
    occupied = [{'tile': [row['actor']['x'], row['actor']['y']], 'spent': row['actor']['spent'],
                 'event_index': index} for index, row in enumerate(coordinate_writes, start=3)
                if row['actor']['x'] >= 0 and row['actor']['y'] >= 0]
    if occupied != [{'tile': HIVE, 'spent': 3, 'event_index': 10}, {'tile': HIVE, 'spent': 24, 'event_index': 14}]:
        raise ProtocolError('Original Chopper native arrival and same-tile rewrite differ')
    return occupied


def normalize(points, fixture, events):
    if ([row['id'] for row in points] != ['held', 'prepared', 'settled']
            or (fixture['source_bonus'], fixture['attacker_tile'], fixture['defender_tile'], fixture['defender_damage'],
                fixture['target_actor_visibility_mask'], fixture['bilateral_status_word'])
                != (BONUS, AIR_START, TARGET, 9, 4, 24)):
        raise ProtocolError('Original Chopper route omitted a declared fixture or checkpoint')
    held, ready, settled = (point['state'] for point in points)
    check_fixture(held, ready)
    for index, (point, plane_tile, scout_tile) in enumerate(zip(points, (HIVE, AIR_START, HIVE),
                                                                (GAIA, TARGET, TARGET), strict=True)):
        state = point['state']
        plane, scout = state['units'][2], state['units'][0]
        designs = state['design_definitions']
        if ({row['id'] for row in state['players']} != ROSTER or set(state['research']) != ROSTER
                or {row['owner'] for row in state['bases']} != ROSTER or {row['owner'] for row in state['units']} != ROSTER
                or set(state['diplomacy']['relationships']) != ROSTER
                or len(state['bases']) != 7 or len(state['units']) != 8 or state['terrain']['tile_count'] != 1600
                or (designs['12']['name'], designs['12']['chassis_id'], designs['12']['domain'], designs['12']['chassis_speed'])
                    != ('Unity Scout Chopper', 6, 2, 8)
                or (designs['2']['name'], designs['2']['domain']) != ('Scout Patrol', 0)
                or ([plane['x'], plane['y']], plane['native_slot'], plane['prototype_id'], plane['owner'],
                    plane['damage'], plane['movement_spent_thirds'], plane['order_code'])
                    != (plane_tile, 2, 12, 'player:2', 0, 24 if index == 2 else 0, 0)
                or ([scout['x'], scout['y']], scout['native_slot'], scout['prototype_id'], scout['owner'], scout['damage'])
                    != (scout_tile, 0, 2, 'player:1', [0, 9, 8][index])
                or state['turn'] != (2 if index == 2 else 1)):
            raise ProtocolError('Original Chopper lost the observed aircraft, Scout, design or seven-player world')
        check_presentation(state, point['id'])
    if ({unit['id'] for unit in settled['units']} != {unit['id'] for unit in ready['units']}
            or {base['id'] for base in settled['bases']} != {base['id'] for base in ready['bases']}
            or ready['units'][0]['visibility_mask'] != 4
            or not settled['terrain']['anchors']['hive'][9] & 1):
        raise ProtocolError('Original Chopper phase lost the visible target, surviving roster or home city')
    arrivals = check_events(events)
    return {'aircraft_slot': 2, 'aircraft_owner': 'player:2', 'target_slot': 0, 'target_tile': TARGET,
            'evaluation_event_index': 2, 'evaluation_option': 0, 'commit_entries': 0,
            'air_action_return_index': 15, 'completed_coordinate_writes': arrivals,
            'final_aircraft_tile': HIVE, 'movement_spent_thirds': 24, 'events': events}
