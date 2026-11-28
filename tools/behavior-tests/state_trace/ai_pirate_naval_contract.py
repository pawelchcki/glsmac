"""Validate the Pirates’ original coastal choice, built unit, and water actions."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-pirate-naval.json'
FACTIONS = {1: 'GAIANS', 2: 'HIVE', 3: 'UNIV', 4: 'MORGAN', 5: 'SPARTANS', 6: 'BELIEVE', 7: 'PIRATES'}
PIRATES = 'player:7'
BASE = (2, 76)
GUNSHIP = 22
TRANSPORT = 3
DESIGNS = {3: 'transport-foil', 21: 'sea-escape-pod', 22: 'unity-gunship'}
QUEUES = ('selection-entry', 'selection-return', 'queue-entry', 'queue-return')
BIRTH = ('vehicle-create-entry', 'vehicle-create-return')
WRITES = ('lift-x', 'lift-y', 'drop-x', 'drop-y')
CITY_FIELDS = {'kind', 'turn', 'owner', 'x', 'y', 'minerals', 'project_id'}
SHIP_FIELDS = {'kind', 'turn', 'owner', 'x', 'y', 'design', 'slot', 'order', 'spent', 'home'}


def ship(state, design):
    matches = [u for u in state['units'] if (u['owner'], u['prototype_id']) == (PIRATES, design)]
    if len(matches) != 1:
        raise ProtocolError('Original naval observation lost its distinct owner and design binding')
    return matches[0]


def city(state):
    cities = [b for b in state['bases'] if b['owner'] == PIRATES and (b['x'], b['y']) == BASE]
    if len(cities) != 1 or cities[0]['native_slot'] != 6:
        raise ProtocolError('Original naval observation lost its Pirate capital binding')
    return cities[0]


def validate_worlds(points):
    names = ['year-2101', 'year-2102', 'year-2103', 'held-before-minerals', 'after-mineral-input', 'year-2104']
    if [point['id'] for point in points] != names or [point['state']['turn'] for point in points] != [1, 2, 3, 3, 3, 4]:
        raise ProtocolError('Original naval trace missed its declared checkpoint order')
    states = {point['id']: point['state'] for point in points}
    worlds = {turn: states[f'year-{2100 + turn}'] for turn in range(1, 5)}
    for state in worlds.values():
        if ({row['id']: row['faction'] for row in state['players']} != {f'player:{k}': v for k, v in FACTIONS.items()}
                or [row['id'] for row in state['players'] if row['is_human']] != ['player:1']):
            raise ProtocolError('Original naval trace lost an observed player')
        for design, label in DESIGNS.items():
            row = state['naval_designs'][str(design)]
            if (row['name'], row['chassis_id'], row['domain']) != (label, 3, 1):
                raise ProtocolError('Original naval trace design disagreed with its loaded sea chassis')
        for point_set in state['pirate_sites'].values():
            if any(row['altitude'] != 2 or row['contour'] != 50 for row in point_set):
                raise ProtocolError('Original naval actor or base escaped the declared ocean shelf')
    if ship(worlds[1], 21)['native_slot'] != 6 or len(worlds[1]['bases']) != 7:
        raise ProtocolError('Original aquatic opening missed its Sea Escape Pod or first base census')
    if (any(u['owner'] == PIRATES and u['prototype_id'] == 21 for u in worlds[2]['units'])
            or [(b['x'], b['y']) for b in worlds[2]['bases'] if b['owner'] == PIRATES] != [BASE, (37, 75)]):
        raise ProtocolError('Original first aquatic round did not settle the expected new sea base')
    queues = [(city(worlds[turn])['project']['id'], city(worlds[turn])['resources']['minerals']) for turn in (2, 3)]
    if queues != [(2, 8), (3, 1)] or any(u['owner'] == PIRATES and u['prototype_id'] == TRANSPORT for u in worlds[3]['units']):
        raise ProtocolError('Original naval choice or stock conflicted with the settled capital')
    follow_up = city(worlds[4])
    if (follow_up['project']['id'], follow_up['resources']['minerals']) != (450, 2):
        raise ProtocolError('Original naval production conflicted with the settled follow-on project')
    held = states['held-before-minerals']
    staged = states['after-mineral-input']
    if (city(held)['project']['id'], city(held)['resources']['minerals']) != (3, 1):
        raise ProtocolError('Original naval mineral input did not start from the natural Transport queue')
    expected = deepcopy(held)
    city(expected)['resources']['minerals'] = 29
    if expected != staged:
        raise ProtocolError('Original naval mineral input changed another observed field')
    return worlds


def verify_actions(rows, start, finish, slots, tiles):
    remaining = list(rows)
    pos = (start['x'], start['y'])
    route = [list(pos)]
    spent = 0
    while remaining:
        entry = remaining.pop(0)
        if entry['kind'] != 'unit-action-entry' or (entry['x'], entry['y'], entry['spent']) != (*pos, spent):
            raise ProtocolError('Original naval action missed its previous verified position or spent movement')
        writes = []
        while remaining and remaining[0]['kind'] == 'position-write':
            writes.append(remaining.pop(0))
        if not remaining or remaining[0]['kind'] != 'unit-action-return':
            raise ProtocolError('Original naval action has no matching return')
        returned = remaining.pop(0)
        spent = returned['spent']
        if tuple(r['write'] for r in writes) != WRITES * (len(writes) // len(WRITES)):
            raise ProtocolError('Original naval coordinate lift and drop order changed')
        previous = entry
        for write in writes:
            other = 'y' if write['write'].endswith('-x') else 'x'
            if write[other] != previous[other]:
                raise ProtocolError('Original naval coordinate event unexpectedly changed both axes')
            if write['write'] == 'drop-y' and (write['x'], write['y']) in tiles:
                route.append([write['x'], write['y']])
            previous = write
        pos = (returned['x'], returned['y'])
        if pos != (previous['x'], previous['y']) or spent < entry['spent']:
            raise ProtocolError('Original naval action return disagreed with its coordinate stores or movement')
    for row in rows:
        if ((row['turn'], row['slot'], row['owner'], row['design']) != slots or any(type(v) is not int for k, v in row.items()
                                                                    if k not in {'kind', 'write'})):
            raise ProtocolError('Original naval action drifted from its observed owner, design or slot')
    if (pos, spent) != ((finish['x'], finish['y']), finish['movement_spent_thirds']):
        raise ProtocolError('Original naval actions did not reach their independently settled endpoint')
    touched = [tiles[tuple(step)] for step in route]
    if any(row['altitude'] != 2 or row['contour'] != 50 for row in touched):
        raise ProtocolError('Original naval action placed its ship outside native water terrain')
    return touched


def normalize(rows, points, tile_reads):
    worlds = validate_worlds(points)
    for row in rows:
        if type(row) is not dict:
            raise ProtocolError('Malformed original naval event')
        kind = row.get('kind')
        if kind in (*QUEUES, BIRTH[0]):
            expected = CITY_FIELDS | ({'selected'} if kind in (QUEUES[1], QUEUES[2]) else {'count'} if kind == BIRTH[0] else set())
        elif kind in ('unit-action-entry', 'unit-action-return', 'position-write', BIRTH[1]):
            expected = SHIP_FIELDS | ({'write'} if kind == 'position-write' else {'count'} if kind == BIRTH[1] else set())
        else:
            raise ProtocolError('Unrecognized original naval event')
        if set(row) != expected or row['owner'] != 7 or row['turn'] not in (2, 3):
            raise ProtocolError('Original naval event escaped its known fields, faction or turn')
    selection = rows[:4]
    if (tuple(row['kind'] for row in selection) != QUEUES
            or [(row['turn'], row['x'], row['y'], row['minerals'], row['project_id']) for row in selection] !=
            [(2, *BASE, 1, pid) for pid in (2, 2, 2, 3)]
            or [row['selected'] for row in selection[1:3]] != [TRANSPORT] * 2):
        raise ProtocolError('Original Transport Foil was not chosen and queued by the tracked AI')
    birth_candidates = [index for index, row in enumerate(rows) if row['kind'] == BIRTH[0]]
    if len(birth_candidates) != 1:
        raise ProtocolError('Original naval production lacks one verified Transport Foil creation')
    first = birth_candidates[0]
    before, returned = rows[first:first + 2]
    born = ship(worlds[4], TRANSPORT)
    slot = born['native_slot']
    if ((before['turn'], before['x'], before['y'], before['project_id'], before['minerals'], before['count']) !=
            (3, *BASE, TRANSPORT, 2, slot)
            or (returned['kind'], returned['turn'], returned['design'], returned['x'], returned['y'],
                returned['slot'], returned['count'], returned['spent'], returned['home']) !=
            (BIRTH[1], 3, TRANSPORT, *BASE, slot, slot + 1, 0, 6)):
        raise ProtocolError('Original Transport Foil birth disagreed with its project, mineral stock or appended vehicle')
    if (born['home_native_slot'], born['home_base']) != (6, city(worlds[4])['id']):
        raise ProtocolError('Original produced Transport Foil lost its verified home base or identity')
    gunship = verify_actions(rows[4:first], ship(worlds[2], GUNSHIP), ship(worlds[3], GUNSHIP),
                             (2, 6, 7, GUNSHIP), tile_reads[3])
    transport_rows = rows[first + 2:]
    transport = verify_actions(transport_rows, returned, born, (3, slot, 7, TRANSPORT), tile_reads[4])
    if ([(row['kind'], row['spent'], row['order']) for row in transport_rows] != [
            ('unit-action-entry', 0, 0), ('unit-action-return', 9, 2),
            ('unit-action-entry', 9, 2), ('unit-action-return', 9, 24)]
            or [tile['xy'] for tile in transport] != [list(BASE)]):
        raise ProtocolError('Original Transport Foil native stationary actions changed')
    if [row['xy'] for row in gunship] != [[2, 76], [1, 75], [1, 73], [1, 71], [0, 72]]:
        raise ProtocolError('Original startup Gunship missed its verified ocean route')
    return {'owner': PIRATES, 'base': city(worlds[4])['id'], 'transport_slot': born['native_slot'], 'events': rows,
            'water_routes': {'unity_gunship': gunship, 'transport_foil': transport}}
