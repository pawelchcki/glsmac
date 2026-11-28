"""Validate an original Hive Mine assignment, progress, and exact tile completion."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_rival_former_contract as former


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-rival-mine.json'
OWNER = 'player:2'
START = (1, 3)
TILE = (2, 2)
MINE = {'id': 2, 'name': 'Mine', 'item_bit': 16}
ITEMS_WITH_ROAD = 0x20109406
ROSTER = {f'player:{slot}' for slot in range(1, 8)}
pick_former = former.pick_former


def read_actors(states):
    actors = {}
    for turn, state in states.items():
        if ({player['id'] for player in state['players']} != ROSTER or set(state['research']) != ROSTER
                or [player['id'] for player in state['players'] if player['is_human']] != ['player:1']):
            raise ProtocolError('Original Mine work lost its controlled seven-player opening')
        bases = [base for base in state['bases'] if base['owner'] == OWNER]
        units = [unit for unit in state['units'] if (unit['owner'], unit['prototype_id']) == (OWNER, 1)]
        if len(bases) != 1 or len(units) != 1:
            raise ProtocolError('Original Mine state lost its single observed owner and base')
        actor, = units
        coordinates = START if turn == 1 else TILE
        if ((actor['native_slot'], actor['x'], actor['y'], actor['home_native_slot']) != (2, *coordinates, -1)
                or (bases[0]['x'], bases[0]['y']) != START):
            raise ProtocolError('Original Mine work lost the verified Former position or home field')
        tile = state['former_work_tile']
        if (tile['x'], tile['y'], tile['altitude'], tile['territory_owner_slot']) != (*TILE, 3, 2):
            raise ProtocolError('Original Mine tile disagreed with the independent Hive land sample')
        actors[turn] = actor
    if ((actors[1]['order_code'], actors[1]['work_counter']) != (0, 0)
            or states[1]['research'][OWNER]['owned_tech_ids'] != [6, 43]
            or states[2]['former_work_tile']['items'] != ITEMS_WITH_ROAD & ~4):
        raise ProtocolError('Original Mine fixture missed its declared startup and pre-Road checkpoint')
    return actors


def validate_turn(turn, group, states, actors):
    assignment, completes = turn == 3, turn == 10
    expected = list(former.ORDER)
    if assignment:
        expected.insert(1, 'ai-assignment')
    if completes:
        expected.insert(-2, 'work-order-clear')
    if [row['kind'] for row in group] != expected:
        raise ProtocolError('Original Mine assignment, work or completion call order changed')
    events = {row['kind']: row for row in group}
    entered, returned = (events[kind] for kind in ('terraform-entry', 'terraform-return'))
    previous = former.settled_fields(states[turn], actors[turn])
    settled = former.settled_fields(states[turn + 1], actors[turn + 1])
    work, order, items = 2 * (turn - 3), MINE['id'] + 4, ITEMS_WITH_ROAD
    before = (order, work, 0, items)
    after = (0, 0, 3, items | MINE['item_bit']) if completes else (order, work + 2, 3, items)
    if ((entered['action'], entered['mode'], returned['action'], returned['result']) != (MINE['id'], 1, MINE['id'], int(completes))
            or (previous[0], previous[1], previous[3]) != (0 if assignment else order, work, items)
            or former.fields(events['unit-action-entry']) != (previous[0], work, 0, items)
            or any(former.fields(events[name]) != before for name in ('enemy-move-return', 'terraform-entry', 'work-order-write'))
            or (assignment and former.fields(events['ai-assignment']) != before)):
        raise ProtocolError('Original Mine work did not use its verified assignment and prior tile')
    if (former.fields(returned) != after or former.fields(events['unit-action-return']) != after or settled != after
            or (completes and former.fields(events['work-order-clear']) != (0, 0, 3, items))):
        raise ProtocolError('Original Mine work or exact added bit disagreed with the settled tile')


def normalize(rows, points, definition):
    states = {point['state']['turn']: point['state'] for point in points}
    if list(states) != list(range(1, 12)) or definition != MINE:
        raise ProtocolError('Original Mine fixture or loaded action definition differed')
    actors = read_actors(states)
    for row in rows:
        extra = former.EXTRAS.get(row.get('kind')) if type(row) is dict else None
        if (extra is None or set(row) != former.CORE | extra
                or any(type(value) is not int for key, value in row.items() if key != 'kind')
                or (row['owner'], row['active'], row['slot'], row['home'], row['design'], row['x'], row['y']) != (2, 2, 2, -1, 1, *TILE)):
            raise ProtocolError('Original Mine event escaped its verified slot, owner or tile')
    groups = [(turn, list(group)) for turn, group in groupby(rows, key=lambda row: row['turn'])]
    if [turn for turn, _ in groups] != list(range(3, 11)):
        raise ProtocolError('Original Mine work missed a declared native turn')
    for turn, group in groups:
        validate_turn(turn, group, states, actors)
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], owner=OWNER, unit=actors[1]['id'], tile=list(TILE),
                     tile_items=row['items'], order_code=row['order'], work_counter=row['work'], movement_spent_thirds=row['spent'])
        event.update({field: row[field] for field in former.EXTRAS[row['kind']]})
        events.append(event)
    return {'unit': actors[1]['id'], 'action': definition, 'tile': list(TILE), 'events': events}
