"""Validate an original rival's Forest assignment, work and tile completion."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-rival-former.json'
OWNER = 'player:2'
TILE = (1, 1)
FOREST = {'id': 4, 'name': 'Forest', 'item_bit': 0x200000}
ORDER_CODE = FOREST['id'] + 4
CORE = {'kind', 'turn', 'active', 'slot', 'owner', 'design', 'x', 'y', 'order', 'work', 'spent', 'items', 'home'}
ORDER = ('unit-action-entry', 'enemy-move-return', 'terraform-entry', 'work-order-write',
         'terraform-return', 'unit-action-return')
EXTRAS = {**{kind: set() for kind in ORDER}, 'ai-assignment': set(), 'work-order-clear': set(),
          'terraform-entry': {'action', 'mode'}, 'terraform-return': {'action', 'result'}}


def pick_former(units):
    candidates = [unit for unit in units if (unit['owner'], unit['prototype_id']) == (2, 1)]
    if len(candidates) != 1:
        raise ProtocolError('Original Hive fixture lacks one verified Formers')
    return candidates[0]


def starting_actor(history):
    owners = {f'player:{slot}' for slot in range(1, 8)}
    for point in history.values():
        if ({player['id'] for player in point['players']} != owners or set(point['research']) != owners
                or [player['id'] for player in point['players'] if player['is_human']] != ['player:1']):
            raise ProtocolError('Original Hive work needs all seven factions and the human Gaian control')
    actors = [{unit['native_slot']: unit for unit in point['units']
               if (unit['owner'], unit['prototype_id']) == (OWNER, 1)} for point in history.values()]
    if len(actors[0]) != 1:
        raise ProtocolError('Original Hive first city lacks one source-provisioned Formers')
    slot, = actors[0]
    if any(set(units) != {slot} for units in actors):
        raise ProtocolError('Original Hive work lost the single fixture actor')
    first = actors[0][slot]
    if ((first['x'], first['y'], first['order_code'], first['work_counter'], first['home_native_slot']) != (1, 3, 0, 0, -1)
            or any(tech not in history[1]['research'][OWNER]['owned_tech_ids'] for tech in (6, 43))):
        raise ProtocolError('Original Hive source bonus did not match the initial unit and technologies')
    return slot, {turn: units[slot] for turn, units in zip(history, actors, strict=True)}


def fields(row):
    return row['order'], row['work'], row['spent'], row['items']


def settled_fields(state, actor):
    return actor['order_code'], actor['work_counter'], actor['movement_spent_thirds'], state['former_work_tile']['items']


def validate_rows(rows, slot):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original rival Former event')
        extras = EXTRAS.get(row['kind'])
        if (extras is None or set(row) != CORE | extras
                or any(type(value) is not int for key, value in row.items() if key != 'kind')
                or (row['active'], row['owner'], row['slot'], row['design'], row['home'], row['x'], row['y'])
                != (2, 2, slot, 1, -1, *TILE)):
            raise ProtocolError('Original rival Former event did not match its owned fixture unit or tile')
    groups = {turn: list(events) for turn, events in groupby(rows, key=lambda row: row['turn'])}
    if list(groups) != [3, 4, 5, 6] or sum(map(len, groups.values())) != len(rows):
        raise ProtocolError('Original rival Former event chronology differs from the four observed work turns')
    return groups


def validate_turn(turn, group, states, actors):
    completes = turn == 6
    expected = list(ORDER)
    if turn == 3:
        expected.insert(1, 'ai-assignment')
    if completes:
        expected.insert(-2, 'work-order-clear')
    if [row['kind'] for row in group] != expected:
        raise ProtocolError('Original rival Former assignment, work or completion call boundaries changed')
    events = {row['kind']: row for row in group}
    entered, returned = events['terraform-entry'], events['terraform-return']
    before, after = settled_fields(states[turn], actors[turn]), settled_fields(states[turn + 1], actors[turn + 1])
    work = 2 * (turn - 3)
    if ((entered['action'], entered['mode'], returned['action'], returned['result']) != (4, 1, 4, int(completes))
            or entered['items'] & FOREST['item_bit'] or before[1] != work or before[3] != entered['items']
            or fields(entered) != (ORDER_CODE, work, 0, entered['items'])
            or fields(events['work-order-write']) != fields(entered)
            or fields(events['enemy-move-return']) != fields(entered)
            or fields(events['unit-action-entry'])[1:] != (work, 0, entered['items'])):
        raise ProtocolError('Original rival Former work did not consume the verified selected order and prior tile')
    if turn == 3 and (events['unit-action-entry']['order'] == ORDER_CODE or fields(events['ai-assignment']) != fields(entered)):
        raise ProtocolError('Original rival Former AI assignment did not install the observed work order')
    expected_items = entered['items'] | (FOREST['item_bit'] if completes else 0)
    processed = (0 if completes else ORDER_CODE, 0 if completes else work + 2, 3, expected_items)
    if (fields(returned) != processed or fields(events['unit-action-return']) != processed or after != processed
            or (completes and fields(events['work-order-clear']) != (0, 0, 3, entered['items']))):
        raise ProtocolError('Original rival Former work or Forest-bit change disagreed with the native return or settled tile')


def normalize(rows, checkpoints, definition):
    states = {point['state']['turn']: point['state'] for point in checkpoints}
    if list(states) != list(range(1, 8)) or definition != FOREST:
        raise ProtocolError('Original rival Former fixture or loaded Forest definition differed')
    slot, actors = starting_actor(states)
    for turn in range(2, 8):
        if (actors[turn]['x'], actors[turn]['y']) != TILE:
            raise ProtocolError('Original rival Former checkpoint did not reach its observed work tile')
    for turn, group in validate_rows(rows, slot).items():
        validate_turn(turn, group, states, actors)
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], owner=OWNER, unit=actors[1]['id'],
                     tile=[row['x'], row['y']], tile_items=row['items'], order_code=row['order'],
                     work_counter=row['work'], movement_spent_thirds=row['spent'])
        event.update({key: row[key] for key in EXTRAS[row['kind']]})
        events.append(event)
    return {'unit': actors[1]['id'], 'action': definition, 'events': events}
