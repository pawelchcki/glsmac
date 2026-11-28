"""Validate original facility selection and replacement against the settled world."""

from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-facility-production.json'
UNIVERSITY = 'player:3'
LOCATION = (12, 8)
SLOT = 2
TANKS = 3
TANKS_MASK = 1 << TANKS
PROJECTS = {2: 'scout-patrol', -TANKS: 'recycling-tanks', 1: 'formers'}
QUEUES = ('selection-entry', 'selection-return', 'queue-change-entry', 'queue-change-return')
PRODUCTION = ('production-entry', 'production-return')
TIMELINE = (
    (12, (PRODUCTION[0], *QUEUES, *QUEUES, PRODUCTION[1], *QUEUES)),
    (13, PRODUCTION), (14, PRODUCTION), (15, PRODUCTION), (16, (*PRODUCTION, *QUEUES)),
)
FIELDS = {'turn', 'owner', 'x', 'y', 'project_id', 'minerals', 'mineral_surplus', 'facility_bits_0_7', 'energy_credits'}
EXTRAS = {'production-return': {'result'}, 'selection-return': {'selected'}, 'queue-change-entry': {'selected'}}


def university_city(world):
    matches = [base for base in world['bases'] if base['owner'] == UNIVERSITY and (base['x'], base['y']) == LOCATION]
    if len(matches) != 1 or matches[0]['native_slot'] != SLOT:
        raise ProtocolError('Original facility trace lost its University Base identity')
    return matches[0]


def project(row):
    return row['project_id'], row['minerals']


def validate_events(rows, worlds):
    if any(type(row) is not dict for row in rows):
        raise ProtocolError('Malformed original facility event')
    expected_order = [(turn, kind) for turn, kinds in TIMELINE for kind in kinds]
    if [(row.get('turn'), row.get('kind')) for row in rows] != expected_order:
        raise ProtocolError('Original facility production chronology changed')
    for row in rows:
        required = FIELDS | EXTRAS.get(row['kind'], set()) | {'kind'}
        if (set(row) != required or any(type(row[key]) is not int for key in required - {'kind'})
                or (row['owner'], row['x'], row['y']) != (3, *LOCATION) or row['project_id'] not in PROJECTS
                or row['facility_bits_0_7'] != 2 or row['mineral_surplus'] != 3):
            raise ProtocolError('Original facility event escaped its verified native fields')
        if row['kind'] == 'production-return' and row['result'] != 0:
            raise ProtocolError('Original facility production returned an unexpected result')

    starts = [index for index, row in enumerate(rows) if row['kind'] == 'selection-entry']
    for index, previous, chosen, minerals in zip(starts, (2, 2, -TANKS, -TANKS),
                                                 (2, -TANKS, -TANKS, 1), (11, 1, 1, 13), strict=True):
        entry, selection, forwarding, committed = rows[index:index + len(QUEUES)]
        if ([project(row) for row in (entry, selection, forwarding, committed)] !=
                [(previous, minerals)] * 3 + [(chosen, minerals)]
                or [selection['selected'], forwarding['selected']] != [chosen, chosen]
                or len({row['energy_credits'] for row in (entry, selection, forwarding, committed)}) != 1):
            raise ProtocolError('Original facility selection disagreed with its paired native queue change')

    expected_projects = {12: (2, 8), 13: (-TANKS, 1), 14: (-TANKS, 4), 16: (-TANKS, 10), 17: (1, 13)}
    for turn, expected in expected_projects.items():
        world = worlds[turn]
        city = university_city(world)
        if ((city['project']['id'], city['resources']['minerals']) != expected
                or city['project']['name'] != PROJECTS[expected[0]]
                or world['university_facility']['installed'] is not False
                or world['university_facility']['facility_bits_0_7'] != 2
                or set(world['energy_credits']) != {f'player:{index}' for index in range(1, 8)}):
            raise ProtocolError('Original facility trace disagreed with its all-player checkpoints')
    production_edges = [project(row) for row in rows if row['kind'] in PRODUCTION]
    if production_edges != [(2, 8), (-TANKS, 1), (-TANKS, 1), (-TANKS, 4), (-TANKS, 4),
                            (-TANKS, 7), (-TANKS, 7), (-TANKS, 10), (-TANKS, 10), (-TANKS, 13)]:
        raise ProtocolError('Original facility mineral stocks disagreed with the observed production cycle')

    def home_scouts(world):
        return {(unit['native_slot'], unit['prototype_id']) for unit in world['units']
                if unit['owner'] == UNIVERSITY and unit['home_native_slot'] == SLOT and unit['prototype'] == 'scout-patrol'}

    born = home_scouts(worlds[13]) - home_scouts(worlds[12])
    if born != {(14, 2)}:
        raise ProtocolError('Original facility selection lacked the independently observed preceding Scout Patrol')
    return born.pop()[0]


def normalize_events(rows, checkpoints):
    worlds = {point['state']['turn']: point['state'] for point in checkpoints}
    born_slot = validate_events(rows, worlds)
    events = []
    for row in rows:
        event = {key: value for key, value in row.items() if key not in {'owner', 'x', 'y', 'project_id', 'selected'}}
        event['project'] = {'id': row['project_id'], 'name': PROJECTS[row['project_id']]}
        if 'selected' in row:
            event['selected'] = {'id': row['selected'], 'name': PROJECTS[row['selected']]}
        events.append(event)
    return {'owner': UNIVERSITY, 'base': university_city(worlds[12])['id'], 'scout_birth_native_slot': born_slot,
            'watched_facility_byte_writes': 0, 'events': events}
