"""Validate three original University technology paths against the settled world."""

from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-technology.json'
UNIVERSITY = 'player:3'
TECH_IDS = (2, 3, 32)
TECH_NAMES = {2: 'Information Networks', 3: 'Applied Physics', 32: 'Planetary Networks'}
CORE = {'kind', 'source', 'turn', 'active', 'accumulated', 'target', 'owned'}
EXTRAS = {
    'acquisition-entry': {'tech', 'other_faction', 'share'},
    'ownership-write': {'tech'},
    'acquisition-return': {'tech'},
    'advance-entry': {'free_selection_count'},
    'advance-return': {'result'},
    'selection-entry': set(),
    'selection-return': {'result'},
}
ORDER = (
    (0, 'setup-player', 'acquisition-entry'),
    (0, 'setup-player', 'ownership-write'),
    (0, 'setup-player', 'acquisition-return'),
    (1, 'production-phase', 'advance-entry'),
    (1, 'tech-advance', 'selection-entry'),
    (1, 'tech-advance', 'selection-return'),
    (1, 'tech-advance', 'acquisition-entry'),
    (1, 'tech-advance', 'ownership-write'),
    (1, 'tech-advance', 'acquisition-return'),
    (1, 'production-phase', 'advance-return'),
    (2, 'tech-research', 'selection-entry'),
    (2, 'tech-research', 'selection-return'),
)


def research(row):
    return {'owned_tech_ids': row['owned'], 'target_id': row['target'], 'accumulated': row['accumulated']}


def check_acquisition(entry, write, returned, technology):
    expected = sorted(entry['owned'] + [technology])
    if (any(row['tech'] != technology for row in (entry, write, returned))
            or (entry['other_faction'], entry['share']) != (0, 0) or technology in entry['owned']
            or write['owned'] != expected or returned['owned'] != expected
            or any(row['target'] != -1 or row['accumulated'] != 0 for row in (entry, write, returned))):
        raise ProtocolError('Original University technology acquisition disagreed with its verified ownership change')


def normalize_events(rows, history, names):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original University technology event')
        extras = EXTRAS.get(row['kind'])
        if (extras is None or set(row) != CORE | extras or not isinstance(row['source'], str)
                or not isinstance(row['owned'], list) or any(type(tech) is not int for tech in row['owned'])
                or any(type(value) is not int for key, value in row.items() if key not in {'kind', 'source', 'owned'})):
            raise ProtocolError('Malformed original University technology event')
    if tuple((row['turn'], row['source'], row['kind']) for row in rows) != ORDER:
        raise ProtocolError('Original University technology call order was incomplete or changed')
    if any(row['active'] != (3 if row['turn'] else 0) for row in rows) or names != TECH_NAMES:
        raise ProtocolError('Original University technology faction or loaded technology definitions differed')
    settled = {point: state['research'][UNIVERSITY] for point, state in history.items()}
    expected_states = {'first-city': rows[2], 'held-year-2101': rows[2], 'year-2102': rows[9],
                       'held-year-2102': rows[9], 'year-2103': rows[11]}
    if settled != {point: research(row) for point, row in expected_states.items()}:
        raise ProtocolError('Original University technology events disagreed with the independent settled checkpoints')
    check_acquisition(*rows[:3], 2)
    check_acquisition(*rows[6:9], 3)
    advance, select, selected, acquire, returned = (rows[i] for i in (3, 4, 5, 6, 9))
    if (advance['free_selection_count'] != 1 or research(advance) != research(rows[2])
            or research(select) != research(advance) or research(acquire) != research(select)
            or selected['result'] != selected['target'] or selected['result'] != acquire['tech']
            or selected['owned'] != acquire['owned'] or selected['accumulated'] != 0
            or returned['result'] != acquire['tech'] or research(returned) != research(rows[8])):
        raise ProtocolError('Original University round-one selection did not feed its free advance')
    select, selected = rows[10:12]
    if (select['target'] != -1 or select['accumulated'] <= 0 or select['owned'] != returned['owned']
            or selected['accumulated'] != select['accumulated'] or selected['owned'] != select['owned']
            or selected['result'] != 32 or selected['target'] != selected['result'] or selected['result'] in selected['owned']):
        raise ProtocolError('Original University ongoing research target conflicted with selection result or ownership')
    events = []
    for row in rows:
        active = f"player:{row['active']}" if row['active'] else None
        event = dict(kind=row['kind'], source=row['source'], turn=row['turn'], owner=UNIVERSITY,
                     active=active, research=research(row))
        technology = row.get('tech', row.get('result'))
        if technology is not None:
            event['technology'] = {'id': technology, 'name': names[technology]}
        if 'free_selection_count' in row:
            event['free_selection_count'] = row['free_selection_count']
        if 'other_faction' in row:
            event.update(other_faction_slot=row['other_faction'], share_flag=row['share'])
        events.append(event)
    return events
