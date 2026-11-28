"""Validate original rival movement actions and their component position writes."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-rival-movement.json'
RIVALS = tuple(range(2, 8))
SPARTA = 5
PHASES = ('faction-upkeep', 'enemy-turn')
FIELDS = {
    **{kind: {'faction'} for kind in PHASES},
    'unit-action-entry': {'slot', 'owner', 'design', 'x', 'y', 'order', 'spent'},
    'unit-action-return': {'slot', 'owner', 'design', 'x', 'y', 'order', 'spent'},
    'position-write': {'slot', 'owner', 'design', 'x', 'y', 'order', 'spent', 'write'},
}
CORE = {'kind', 'turn', 'active'}
WRITE_ORDER = ['lift-x', 'lift-y', 'drop-x', 'drop-y'] * 2
ACTION_ORDER = ['unit-action-entry', *['position-write'] * len(WRITE_ORDER), 'unit-action-return']


def unit_state(row):
    return row['x'], row['y'], row['order'], row['spent']


def settled_unit_state(row):
    return row['x'], row['y'], row['order_code'], row['movement_spent_thirds']


def on_map(row, world):
    x, y = row['x'], row['y']
    return 0 <= x < world['width'] and 0 <= y < world['height'] and (x + y) % 2 == 0


def validate_rows(rows):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original rival movement event')
        expected = FIELDS.get(row['kind'])
        if (expected is None or set(row) != CORE | expected
                or any(type(value) is not int for key, value in row.items() if key not in {'kind', 'write'})
                or ('write' in row and row['write'] not in WRITE_ORDER)):
            raise ProtocolError('Malformed original rival movement event')
    groups = [(active, list(events)) for active, events in groupby(rows, key=lambda row: row['active'])]
    if [active for active, _ in groups] != [*RIVALS, 0, 1]:
        raise ProtocolError('Original rival movement lost its complete observed faction order')
    for active, events in groups:
        turn = 1 if active in RIVALS else 2
        if any(row['turn'] != turn or row.get('faction', active) != active for row in events):
            raise ProtocolError('Original rival movement event escaped its phase or native turn')
        actions = 2 if active == SPARTA else int(active in RIVALS)
        phase_kinds = list(PHASES if active != 1 else PHASES[:1])
        if [row['kind'] for row in events] != phase_kinds + ACTION_ORDER * actions:
            raise ProtocolError('Original rival movement action boundaries changed')
    return groups


def validate_action(action, expected, world):
    entry, *writes, returned = action
    if unit_state(entry) != expected or not on_map(entry, world):
        raise ProtocolError('Original unit action did not begin at its preceding settled tile')
    if [row['write'] for row in writes] != WRITE_ORDER:
        raise ProtocolError('Original unit lift and drop component order changed')
    previous = entry
    for write in writes:
        untouched = 'y' if write['write'].endswith('-x') else 'x'
        if write[untouched] != previous[untouched]:
            raise ProtocolError('Original coordinate write changed the unobserved axis')
        previous = write
    if (any(on_map(row, world) for row in writes[:-1]) or not on_map(returned, world)
            or (returned['x'], returned['y']) != (writes[-1]['x'], writes[-1]['y'])
            or (entry['x'], entry['y']) == (returned['x'], returned['y'])
            or returned['spent'] <= entry['spent'] or any(row['spent'] != returned['spent'] for row in writes)):
        raise ProtocolError('Original unit action missed its final placed tile or spent movement')
    return unit_state(returned)


def normalize_events(rows, before, after, actors):
    world = before['map']
    if (world != {'width': 40, 'height': 80} or after['map'] != world or (before['turn'], after['turn']) != (1, 2)
            or set(actors) != set(range(1, 8))):
        raise ProtocolError('Original rival movement requires the complete seven-faction opening fixture')
    initial = {unit['owner']: unit for unit in before['units']}
    final = {unit['owner']: unit for unit in after['units']}
    owners = {f'player:{slot}' for slot in actors}
    if (len(before['units']) != 7 or len(after['units']) != 7 or initial.keys() != owners or final.keys() != owners
            or initial['player:1'] != final['player:1']):
        raise ProtocolError('Original rival movement checkpoint unit inventory or held human unit changed')
    events = []
    for active, group in validate_rows(rows):
        if active not in RIVALS:
            events.extend(group)
            continue
        owner = f'player:{active}'
        start, finish = initial[owner], final[owner]
        if start['id'] != finish['id'] or start['prototype'] != finish['prototype']:
            raise ProtocolError('Original rival movement unit identity changed at the settled endpoints')
        events.extend(group[:len(PHASES)])
        actions = group[len(PHASES):]
        native_slot, design = actors[active]
        if any((row['slot'], row['owner'], row['design']) != (native_slot, active, design) for row in actions):
            raise ProtocolError('Original rival movement event did not match its native actor')
        previous = settled_unit_state(start)
        for offset in range(0, len(actions), len(ACTION_ORDER)):
            previous = validate_action(actions[offset:offset + len(ACTION_ORDER)], previous, world)
        if previous != settled_unit_state(finish):
            raise ProtocolError('Original rival movement final action disagreed with the settled unit')
        for row in actions:
            event = dict(kind=row['kind'], turn=row['turn'], active=active, owner=owner, unit=start['id'],
                         design_id=design, x=row['x'], y=row['y'], order_code=row['order'], movement_spent_thirds=row['spent'])
            if row['kind'] == 'position-write':
                event['write'] = row['write']
            events.append(event)
    return events
