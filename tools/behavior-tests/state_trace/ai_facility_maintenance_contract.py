"""Validate the original free/paid installed facility checks and treasury effects."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-facility-maintenance.json'
HIVE = 'player:2'
UNIVERSITY = 'player:3'
ROSTER = {f'player:{slot}' for slot in range(1, 8)}
SITES = {2: (1, 1, 3), 3: (2, 12, 8)}
DEFINITIONS = {'facility_definitions': {
    '1': {'name': 'Headquarters', 'nominal_maintenance': 0},
    '4': {'name': 'Perimeter Defense', 'nominal_maintenance': 0},
    '6': {'name': 'Recreation Commons', 'nominal_maintenance': 1},
    '8': {'name': 'Network Node', 'nominal_maintenance': 1},
}, 'faction_granted_facilities': {HIVE: [4], UNIVERSITY: [8]}}
BUDGET = ('budget-cost-entry', 'budget-cost-return')
CHARGE = ('facility-cost-entry', 'facility-cost-return', 'facility-debit', 'facility-ledger')
MAINTENANCE = ('maintenance-entry', 'maintenance-return')
FIELDS = {'kind', 'turn', 'owner', 'slot', 'x', 'y', 'facility_bits', 'credits', 'ledger'}
EXTRA = {BUDGET[0]: {'facility'}, BUDGET[1]: {'facility', 'cost'}, CHARGE[0]: {'facility'},
         **{kind: {'facility', 'cost'} for kind in CHARGE[1:]}}


def base(state, owner):
    matches = [b for b in state['bases'] if b['owner'] == owner]
    if len(matches) != 1:
        raise ProtocolError('Original maintenance checkpoint lost its single owned base')
    return matches[0]


def check_worlds(points, installed):
    labels = ['first-city', 'held', 'facility-context', 'year-2102', 'year-2103']
    if ([p['id'] for p in points] != labels or [p['state']['turn'] for p in points] != [1, 1, 1, 2, 3]):
        raise ProtocolError('Original maintenance missed its declared fixture and upkeep checkpoints')
    worlds = {point['id']: point['state'] for point in points}
    for index, state in enumerate(worlds.values()):
        finances = state['maintenance_state']
        if ({p['id'] for p in state['players']} != ROSTER or set(state['research']) != ROSTER
                or set(finances['treasuries']) != ROSTER
                or set(finances['installed_facilities']) != {b['id'] for b in state['bases']}):
            raise ProtocolError('Original maintenance lost its complete roster, bases or faction finances')
        hive_facilities = [1, 4, 6] if installed and index >= 2 else [1, 4]
        for number, expected in ((2, hive_facilities), (3, [1, 8])):
            city = base(state, f'player:{number}')
            if ((city['native_slot'], city['x'], city['y']) != SITES[number]
                    or finances['installed_facilities'][city['id']] != expected):
                raise ProtocolError('Original maintenance native installation differed from its declared and stock inputs')
    expected = deepcopy(worlds['held'])
    if installed:
        expected['maintenance_state']['installed_facilities'][base(expected, HIVE)['id']].append(6)
    if worlds['facility-context'] != expected:
        raise ProtocolError('Original maintenance fixture altered another observed state field')
    funds = [worlds[year]['maintenance_state']['treasuries'] for year in ('facility-context', 'year-2102', 'year-2103')]
    if ([row[HIVE]['credits'] for row in funds] != [10, 10, 10 if installed else 11]
            or [row[UNIVERSITY]['credits'] for row in funds] != [10, 11, 12]
            or [row[HIVE]['facility_maintenance'] for row in funds[:2]] != [0, 0]
            or funds[-1][HIVE]['facility_maintenance'] not in ((0, 1) if installed else (0,))
            or any(row[UNIVERSITY]['facility_maintenance'] != 0 for row in funds)):
        raise ProtocolError('Original maintenance settled finances disagreed with the controlled first fee')
    return worlds


def validate_rows(rows, installed):
    hive = [1, 4, 6] if installed else [1, 4]
    order = [(1, 2, kind) for _ in hive for kind in BUDGET]
    for owner, facilities in ((2, hive), (3, [1, 8])):
        order.extend((2, owner, kind) for kind in (MAINTENANCE[0], *(CHARGE * len(facilities)), MAINTENANCE[1]))
    if any(type(row) is not dict for row in rows) or [(r.get('turn'), r.get('owner'), r.get('kind')) for r in rows] != order:
        raise ProtocolError('Original installed facility cost or debit chronology changed')
    for row in rows:
        owner = row['owner']
        bits = 0x52 if owner == 2 and installed else 0x12 if owner == 2 else 0x102
        if (set(row) != FIELDS | EXTRA.get(row['kind'], set())
                or any(type(value) is not int for key, value in row.items() if key != 'kind')
                or (row['slot'], row['x'], row['y']) != SITES[owner] or row['facility_bits'] != bits):
            raise ProtocolError('Original facility fee did not match its verified base, owner or native fields')
    cursor = 0
    for facility in hive:
        first, returned = rows[cursor:cursor + 2]
        if ((first['facility'], returned['facility'], returned['cost']) != (facility, facility, int(facility == 6))
                or [(row['credits'], row['ledger']) for row in (first, returned)] != [(10, 0)] * 2):
            raise ProtocolError('Original pre-debit budget quote changed funds or facility identity')
        cursor += 2
    for credits, facilities in ((11, hive), (12, [1, 8])):
        ledger = 0
        if (rows[cursor]['credits'], rows[cursor]['ledger']) != (credits, ledger):
            raise ProtocolError('Original maintenance entered with unexpected funds or ledger')
        cursor += 1
        for facility in facilities:
            block = rows[cursor:cursor + 4]
            cost = int(facility == 6)
            if ([row['facility'] for row in block] != [facility] * 4 or [row['cost'] for row in block[1:]] != [cost] * 3
                    or [(r['credits'], r['ledger']) for r in block] != [(credits, ledger)] * 2 +
                    [(credits - cost, ledger), (credits - cost, ledger + cost)]):
                raise ProtocolError('Original facility native fee, treasury debit or paid ledger differed')
            credits -= cost
            ledger += cost
            cursor += 4
        if (rows[cursor]['credits'], rows[cursor]['ledger']) != (credits, ledger):
            raise ProtocolError('Original maintenance return disagreed with its individually verified facility fees')
        cursor += 1


def normalize(rows, points, definitions, installed):
    if definitions != DEFINITIONS:
        raise ProtocolError('Original maintenance facility names, nominal costs or faction grants changed')
    worlds = check_worlds(points, installed)
    validate_rows(rows, installed)
    return {'definitions': definitions, 'hive_base': base(worlds['year-2103'], HIVE)['id'],
            'university_base': base(worlds['year-2103'], UNIVERSITY)['id'], 'events': rows}


def compare_cases(rows):
    control, staged = [row['output']['checkpoints'] for row in rows]
    for index, (old, new) in enumerate(zip(control, staged, strict=True)):
        baseline, changed = deepcopy(old['state']), deepcopy(new['state'])
        baseline.pop('facility_maintenance_trace', None)
        changed.pop('facility_maintenance_trace', None)
        if index >= 2:
            changed['maintenance_state']['installed_facilities'][base(changed, HIVE)['id']].remove(6)
        if index == 4:
            hive = changed['maintenance_state']['treasuries'][HIVE]
            hive['credits'] += 1
            hive['facility_maintenance'] = 0
        if baseline != changed:
            raise ProtocolError('Original installed-facility pair changed another settled all-player field')
