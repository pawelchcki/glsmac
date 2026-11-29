"""Validate the original neutral stack's first two later turns and placements."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_outbreak_contract as outbreak
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ecology-neutral-turn.json'
BASELINE = SOURCE.with_name('observations') / 'smacx-gog-2.0-ecology-outbreak.json'
LABELS = ['outbreak-2102', 'year-2103', 'year-2104']
ROUTE = [[20, 62], [21, 61], [22, 60]]
WORM, TOWER = 8, 7


def known_outbreak(baseline):
    matched = [row for row in baseline['observations'] if row['id'] == 'gaian-ecology-clean-minerals-6']
    if baseline['repeat'] != 2 or len(matched) != 1:
        raise ProtocolError('Original neutral follow-up requires the frozen positive outbreak reference')
    return matched[0]['output']['checkpoints'][-1]['state']


def check_origin(state, baseline):
    expected = {key: value for key, value in known_outbreak(baseline).items() if key != 'outbreak_trace'}
    comparable = {key: value for key, value in state.items() if key != 'neutral_tiles'}
    if comparable != expected:
        raise ProtocolError('Original neutral follow-up origin differs from the independent outbreak world')


def unit(xy, slot, design, order, spent, morale):
    return {'slot': slot, 'x': xy[0], 'y': xy[1], 'owner': 0, 'prototype_id': design,
            'order': order, 'spent': spent, 'damage': 0, 'morale': morale}


def worm(tile, order=0, spent=0):
    return unit(tile, WORM, 8, order, spent, 1)


def tower(morale=0):
    return unit(ROUTE[0], TOWER, 19, 0, 0, morale)


def settled_units(state):
    units = [row for row in state['units'] if row['owner'] == outbreak.NEUTRAL]
    return [{'slot': row['native_slot'], 'x': row['x'], 'y': row['y'], 'owner': 0,
             'prototype_id': row['prototype_id'], 'order': row['order_code'], 'spent': row['movement_spent_thirds'],
             'damage': row['damage'], 'morale': row['native_morale']} for row in units]


def check_world(points, baseline):
    if ([point['id'] for point in points] != LABELS
            or [point['state']['turn'] for point in points] != [2, 3, 4]):
        raise ProtocolError('Original neutral follow-up lost a settled calendar checkpoint')
    states = [point['state'] for point in points]
    check_origin(states[0], baseline)
    for index, state in enumerate(states):
        ecology = state['ecology']
        if ({p['id'] for p in state['players']} != outbreak.bloom.ROSTER | {outbreak.NEUTRAL}
                or set(state['research']) != outbreak.bloom.ROSTER or len(state['units']) != 9 or len(state['bases']) != 7
                or {b['owner'] for b in state['bases']} != outbreak.bloom.ROSTER
                or {u['owner'] for u in state['units']} != outbreak.bloom.ROSTER | {outbreak.NEUTRAL}
                or set(ecology['faction_counters']) != outbreak.bloom.ROSTER
                or set(ecology['treasuries']) != outbreak.bloom.ROSTER
                or set(ecology['cities']) != {city['id'] for city in state['bases']}):
            raise ProtocolError('Original neutral follow-up lost an all-player world domain or a live actor')
        if settled_units(state) != [tower(morale=0 if index else 1), worm(ROUTE[index], spent=3 if index else 0)]:
            raise ProtocolError('Original neutral phase returned a different settled tower or worms position')
        tiles = state['neutral_tiles']['route']
        if ([row[1:3] for row in tiles] != ROUTE or [row[9] & 2 for row in tiles] != [2 * (n in (0, index)) for n in range(3)]
                or ecology['terrain']['fungus_tiles'] != [ROUTE[0]] or ecology['terrain']['tile_count'] != 1600
                or any(row[8] != 0 for row in tiles) or tiles[0][6] != 3
                or (index and tiles[index][6] != 1)):
            raise ProtocolError('Original neutral follow-up occupancy, fungus or visibility disagrees with its tile route')
        if index:
            paint = state['ecology_presentation']
            elements = paint['elements']
            if ((paint['space'], paint['size'], set(elements)) != (VIEWPORT_SPACE, [1024, 768],
                    {'mission-year', 'terrain', 'tile-coordinates', 'turn-complete'})
                    or elements['tile-coordinates']['label'] != '(20,62)' or elements['terrain']['label'] != 'XENOFUNGUS'
                    or elements['mission-year']['label'] != f'MISSION YEAR {2102 + index}'):
                raise ProtocolError('Original neutral turn HUD no longer measures the persistent fungus-tile selection')
    return states


def check_round(rows, start, end, year):
    writes = ('lift-x', 'lift-y', 'drop-x', 'drop-y') * 2
    locations = [(-1, start[1]), (-1, -1), (-2, -1), (-2, -2), (-1, -2), (-1, -1), (end[0], -1), tuple(end)]
    lifecycle = ['neutral-turn-entry', 'alien-move-entry', 'alien-move-return', *['alien-position'] * 8, 'neutral-turn-return']
    if ([row['kind'] for row in rows] != lifecycle or any((row['turn'], row['active']) != (year, 0) for row in rows)):
        raise ProtocolError('Original neutral action moved outside its ordinary faction-zero phase')
    if (rows[0]['units'] != [tower(), worm(start)] or rows[1]['unit'] != worm(start)
            or rows[2]['unit'] != worm(start, order=88) or rows[2]['result'] != 0):
        raise ProtocolError('Original alien planner did not return its observed stationary order change')
    for row, name, position in zip(rows[3:-1], writes, locations, strict=True):
        if row['write'] != name or row['unit'] != worm(position, order=88, spent=3):
            raise ProtocolError('Original neutral coordinate store changed order, placement or movement spent')
    if rows[-1]['units'] != [tower(), worm(end, spent=3)]:
        raise ProtocolError('Original neutral phase return changed the stationary tower or worms endpoint')


def normalize(points, fixture, events, baseline):
    if (fixture['follow_up_turns'] != [3, 4] or fixture['ecological_damage_input'] != 200
            or fixture['clean_minerals_input'] != 6 or fixture['visible_tile'] != ROUTE[0]):
        raise ProtocolError('Original neutral follow-up input differs from the declared outbreak route')
    states = check_world(points, baseline)
    initial = known_outbreak(baseline)['outbreak_trace']['events']
    if events[:len(initial)] != initial:
        raise ProtocolError('Original neutral follow-up did not reproduce the exact birth event prefix')
    follow = events[len(initial):]
    if len(follow) != 36 or any((row['unit_count'], row['base_count']) != (9, 7) for row in follow):
        raise ProtocolError('Original neutral follow-up changed its native phase count or overall census')
    for i in range(2):
        block = follow[i * 18:(i + 1) * 18]
        if [(row['kind'], row['turn'], row['active'], row['faction']) for row in block[:6]] != [
                ('follow-enemy-turn', 2 + i, faction, faction) for faction in range(2, 8)]:
            raise ProtocolError('Original neutral turn did not follow its ordinary six rival actions')
        check_round(block[6:], ROUTE[i], ROUTE[i + 1], 3 + i)
        if block[-1]['units'] != settled_units(states[i + 1]):
            raise ProtocolError('Original neutral phase endpoints disagree with the independent settled world')
    return {'baseline_adapter_sha256': baseline['reference']['adapter_sha256'], 'birth_events_verified': len(initial),
            'events': follow, 'route': ROUTE}
