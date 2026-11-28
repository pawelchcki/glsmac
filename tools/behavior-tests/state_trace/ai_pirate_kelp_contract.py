"""Validate the original Sea Former's owned sail, Kelp order, and completed tile."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_pirate_naval_contract as naval, ai_rival_former_contract as former


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-pirate-kelp.json'
OWNER = 'player:7'
SEA_FORMER = 4
SLOT = 6
START = (2, 76)
WORK = (2, 78)
WORK_ITEMS = 0x101002
PORT_ITEMS = 0x101003
KELP = {'id': 0, 'land_name': 'Farm', 'sea_name': 'Kelp Farm', 'item_bit': 0x8000}
INITIAL = (
    ('unit-action-entry', START, 0, 0, PORT_ITEMS),
    ('navigation-order-write', START, 24, 0, PORT_ITEMS),
    ('enemy-move-return', START, 24, 0, PORT_ITEMS),
    ('arrival-order-clear', WORK, 0, 3, WORK_ITEMS),
    ('unit-action-return', WORK, 0, 3, WORK_ITEMS),
    ('unit-action-entry', WORK, 0, 3, WORK_ITEMS),
    ('planning-order-clear', WORK, 0, 3, WORK_ITEMS),
    ('navigation-order-write', WORK, 24, 3, WORK_ITEMS),
    ('ai-assignment', WORK, 4, 3, WORK_ITEMS),
)
EXTRAS = dict(former.EXTRAS, **{kind: set() for kind in ('navigation-order-write', 'arrival-order-clear', 'planning-order-clear')})


def pick_former(units):
    matches = [unit for unit in units if (unit['owner'], unit['prototype_id']) == (7, SEA_FORMER)]
    if len(matches) != 1:
        raise ProtocolError('Original Kelp fixture must have one original Pirate Sea Former')
    return matches[0]


def actor(state):
    matches = [unit for unit in state['units'] if (unit['owner'], unit['prototype_id']) == (OWNER, SEA_FORMER)]
    if len(matches) != 1 or (matches[0]['native_slot'], matches[0]['home_native_slot']) != (SLOT, -1):
        raise ProtocolError('Original Kelp fixture lost its source-granted Sea Former')
    return matches[0]


def read_worlds(points):
    worlds = {point['state']['turn']: point['state'] for point in points}
    if list(worlds) != [1, 2, 3, 4, 5]:
        raise ProtocolError('Original Kelp fixture missed one of its five settled checkpoints')
    for turn, state in worlds.items():
        if ({p['id']: p['faction'] for p in state['players']} != {f'player:{i}': name for i, name in naval.FACTIONS.items()}
                or [p['id'] for p in state['players'] if p['is_human']] != ['player:1']):
            raise ProtocolError('Original Kelp fixture lost its seven-faction roster or human player')
        performer = actor(state)
        coordinates = START if turn == 1 else WORK
        if (performer['x'], performer['y']) != coordinates:
            raise ProtocolError('Original Kelp Sea Former disagreed with its independently settled placement')
        tiles = state['sea_former_tiles']
        for name, expected in (('port', START), ('work', WORK)):
            tile = tiles[name]
            if (tile['xy'], tile['altitude'], tile['contour'], tile['territory_owner']) != (list(expected), 2, 50, 7):
                raise ProtocolError('Original Kelp terrain was not the independently verified owned shelf')
        if not tiles['port']['base_present'] or tiles['work']['base_present']:
            raise ProtocolError('Original Kelp base and work tile flags differed')
    if (worlds[1]['research'][OWNER]['owned_tech_ids'] != [5, 6, 36]
            or (actor(worlds[1])['order_code'], actor(worlds[1])['work_counter']) != (0, 0)):
        raise ProtocolError('Original Kelp startup did not load the declared ecology and idle Sea Former')
    return worlds


def validate_initial(rows):
    trace = [(row['kind'], (row['x'], row['y']), row['order'], row['spent'], row['items']) for row in rows]
    if trace != list(INITIAL) or any(row['work'] != 0 for row in rows):
        raise ProtocolError('Original Kelp departure, arrival or first order chronology changed')


def validate_work(turn, rows, state):
    completed = turn == 4
    expected = ['enemy-move-return', 'terraform-entry', 'work-order-write', 'terraform-return', 'unit-action-return']
    if turn > 1:
        expected.insert(0, 'unit-action-entry')
    if completed:
        expected.insert(-2, 'work-order-clear')
    if [row['kind'] for row in rows] != expected or any((row['x'], row['y']) != WORK for row in rows):
        raise ProtocolError('Original Kelp work escaped its verified call order or shelf tile')
    events = {row['kind']: row for row in rows}
    entered, returned = (events[name] for name in ('terraform-entry', 'terraform-return'))
    work = 2 * (turn - 1)
    before = (4, work, 3 if turn == 1 else 0, WORK_ITEMS)
    result_items = WORK_ITEMS | KELP['item_bit'] if completed else WORK_ITEMS
    after = (0, 0, 12, result_items) if completed else (4, work + 2, 12, result_items)
    if ((entered['action'], entered['mode'], returned['action'], returned['result']) != (0, 1, 0, int(completed))
            or any(former.fields(events[kind]) != before for kind in expected if kind not in
                   ('work-order-clear', 'terraform-return', 'unit-action-return'))):
        raise ProtocolError('Original Kelp work did not use its verified water assignment and counter')
    unit = actor(state)
    settled = (unit['order_code'], unit['work_counter'], unit['movement_spent_thirds'], state['sea_former_tiles']['work']['items'])
    if (former.fields(returned) != after or former.fields(events['unit-action-return']) != after or settled != after
            or (completed and former.fields(events['work-order-clear']) != (0, 0, 12, WORK_ITEMS))):
        raise ProtocolError('Original Kelp work, completion bit or movement disagreed with the settled shelf tile')


def normalize(rows, points, definition, hull):
    worlds = read_worlds(points)
    if (definition != KELP or (hull['id'], hull['name'], hull['chassis_id'], hull['domain']) != (SEA_FORMER, 'sea-formers', 3, 1)):
        raise ProtocolError('Original Kelp action definition or Sea Former hull was not the verified original')
    for row in rows:
        extra = EXTRAS.get(row.get('kind')) if type(row) is dict else None
        if (extra is None or set(row) != former.CORE | extra
                or any(type(v) is not int for k, v in row.items() if k != 'kind')
                or (row['owner'], row['active'], row['slot'], row['design'], row['home']) != (7, 7, SLOT, SEA_FORMER, -1)):
            raise ProtocolError('Original Kelp hardware event escaped its exact owned Sea Former')
    groups = [(turn, list(events)) for turn, events in groupby(rows, key=lambda row: row['turn'])]
    if [turn for turn, _ in groups] != [1, 2, 3, 4]:
        raise ProtocolError('Original Kelp trace lost a declared work turn')
    validate_initial(groups[0][1][:len(INITIAL)])
    for turn, events in groups:
        validate_work(turn, events[len(INITIAL):] if turn == 1 else events, worlds[turn + 1])
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], tile=[row['x'], row['y']], tile_items=row['items'],
                     order_code=row['order'], work_counter=row['work'], movement_spent_thirds=row['spent'])
        event.update({field: row[field] for field in EXTRAS[row['kind']]})
        events.append(event)
    return {'unit': actor(worlds[1])['id'], 'owner': OWNER, 'action': definition, 'hull': hull, 'events': events}
