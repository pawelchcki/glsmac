"""Validate original Peacekeeper Road and Solar Collector order and tile changes."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_rival_former_contract as former


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-rival-infrastructure.json'
OWNER = 'player:7'
TILE = (15, 59)
ROAD = {'id': 5, 'name': 'Road', 'item_bit': 4}
SOLAR = {'id': 3, 'name': 'Solar Collector', 'item_bit': 64}
ITEMS = 0x20109402
ROSTER = {f'player:{slot}' for slot in range(1, 8)}


def pick_former(units):
    matches = [unit for unit in units if (unit['owner'], unit['prototype_id']) == (7, 1)]
    if len(matches) != 1:
        raise ProtocolError('Original infrastructure fixture requires one original Peacekeeper Formers')
    return matches[0]


def read_actors(states):
    actors = {}
    for turn, state in states.items():
        if ({player['id'] for player in state['players']} != ROSTER or set(state['research']) != ROSTER
                or [p['id'] for p in state['players'] if p['is_human']] != ['player:1']):
            raise ProtocolError('Original infrastructure run lost its controlled seven-player opening')
        cities = [city for city in state['bases'] if city['owner'] == OWNER]
        units = [unit for unit in state['units'] if (unit['owner'], unit['prototype_id']) == (OWNER, 1)]
        if len(cities) != 1 or len(units) != 1:
            raise ProtocolError('Original infrastructure changes escaped their single observed owner/base fixture')
        unit = units[0]
        if ((unit['native_slot'], unit['x'], unit['y'], unit['home_native_slot']) != (7, *((14, 60) if turn == 1 else TILE), -1)
                or (cities[0]['x'], cities[0]['y']) != (14, 60)):
            raise ProtocolError('Original infrastructure lost its observed actor placement or original home field')
        tile = state['former_work_tile']
        if (tile['x'], tile['y'], tile['altitude'], tile['territory_owner_slot']) != (*TILE, 3, 7):
            raise ProtocolError('Original infrastructure tile did not bind to the independently read Peacekeeper land')
        actors[turn] = unit
    if ([actors[1]['order_code'], actors[1]['work_counter']] != [0, 0]
            or states[1]['research'][OWNER]['owned_tech_ids'] != [0, 6]):
        raise ProtocolError('Original infrastructure starting unit or technology did not read back the declared source')
    return actors


def validate_turn(turn, group, states, actors):
    action = ROAD if turn == 2 else SOLAR
    completes = turn in (2, 6)
    assignment = turn in (2, 3)
    expected = list(former.ORDER)
    if assignment:
        expected.insert(1, 'ai-assignment')
    if completes:
        expected.insert(-2, 'work-order-clear')
    if [row['kind'] for row in group] != expected:
        raise ProtocolError('Original infrastructure assignment, work or completion call order changed')
    events = {row['kind']: row for row in group}
    entered = events['terraform-entry']
    returned = events['terraform-return']
    previous = former.settled_fields(states[turn], actors[turn])
    settled = former.settled_fields(states[turn + 1], actors[turn + 1])
    work = 2 * max(0, turn - 3)
    items = ITEMS if turn == 2 else ITEMS | ROAD['item_bit']
    order = action['id'] + 4
    before = (order, work, 0, items)
    after = (0, 0, 3, items | action['item_bit']) if completes else (order, work + 2, 3, items)
    if ((entered['action'], entered['mode'], returned['action'], returned['result']) != (action['id'], 1, action['id'], int(completes))
            or (previous[0], previous[1], previous[3]) != (0 if assignment else order, work, items)
            or former.fields(events['unit-action-entry']) != (previous[0], work, 0, items)
            or any(former.fields(events[kind]) != before for kind in ('enemy-move-return', 'terraform-entry', 'work-order-write'))
            or (assignment and former.fields(events['ai-assignment']) != before)):
        raise ProtocolError('Original infrastructure work did not match its owned assignment or prior tile')
    if (former.fields(returned) != after or former.fields(events['unit-action-return']) != after or settled != after
            or (completes and former.fields(events['work-order-clear']) != (0, 0, 3, items))):
        raise ProtocolError('Original infrastructure progress or exact added bit disagreed with the settled tile')


def normalize(rows, points, definitions):
    states = {point['state']['turn']: point['state'] for point in points}
    if list(states) != list(range(1, 8)) or definitions != [ROAD, SOLAR]:
        raise ProtocolError('Original infrastructure fixtures or loaded action definitions differed')
    actors = read_actors(states)
    for row in rows:
        extra = former.EXTRAS.get(row.get('kind')) if type(row) is dict else None
        if (extra is None or set(row) != former.CORE | extra
                or any(type(value) is not int for key, value in row.items() if key != 'kind')
                or (row['owner'], row['active'], row['slot'], row['home'], row['design'], row['x'], row['y']) != (7, 7, 7, -1, 1, *TILE)):
            raise ProtocolError('Original infrastructure event escaped its verified slot, owner or tile')
    groups = [(turn, list(group)) for turn, group in groupby(rows, key=lambda row: row['turn'])]
    if [turn for turn, _ in groups] != [2, 3, 4, 5, 6]:
        raise ProtocolError('Original infrastructure lost one of its observed work turns')
    for turn, group in groups:
        validate_turn(turn, group, states, actors)
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], owner=OWNER, unit=actors[1]['id'], tile=list(TILE),
                     tile_items=row['items'], order_code=row['order'], work_counter=row['work'], movement_spent_thirds=row['spent'])
        event.update({field: row[field] for field in former.EXTRAS[row['kind']]})
        events.append(event)
    return {'unit': actors[1]['id'], 'actions': definitions, 'tile': list(TILE), 'events': events}
