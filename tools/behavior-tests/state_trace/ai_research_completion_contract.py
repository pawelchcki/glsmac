"""Validate original University research completion against stable year states."""

from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-research-completion.json'
UNIVERSITY = 'player:3'
TECH_NAMES = {0: 'Biogenetics', 32: 'Planetary Networks'}
CORE = {'kind', 'turn', 'active', 'accumulated', 'target', 'owned'}
EVENT_FIELDS = {
    'research-entry': {'contribution', 'x', 'y'},
    'threshold-test': {'required'},
    'advance-entry': set(),
    'acquisition-entry': {'tech'},
    'ownership-write': {'tech'},
    'acquisition-return': {'tech'},
    'advance-return': {'result'},
    'labs-reset': set(),
    'selection-entry': set(),
    'selection-return': {'result'},
    'research-return': set(),
}


def research(row):
    return {'accumulated': row['accumulated'], 'target_id': row['target'], 'owned_tech_ids': row['owned']}


def verify_rows(rows):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original research completion event')
        extras = EVENT_FIELDS.get(row['kind'])
        if (extras is None or set(row) != CORE | extras or (row['turn'], row['active']) != (6, 3)
                or not isinstance(row['owned'], list) or any(type(tech) is not int for tech in row['owned'])
                or any(type(value) is not int for name, value in row.items() if name not in {'kind', 'owned'})):
            raise ProtocolError('Malformed original research completion event')
    if [row['kind'] for row in rows] != list(EVENT_FIELDS):
        raise ProtocolError('Original research completion call sequence was incomplete or changed')
    return {row['kind']: row for row in rows}


def normalize_events(rows, before, after, names):
    by_kind = verify_rows(rows)
    if (before['turn'], after['turn']) != (6, 7) or names != TECH_NAMES:
        raise ProtocolError('Original research completion fixture or loaded technology definitions differed')
    entry, threshold = by_kind['research-entry'], by_kind['threshold-test']
    prior, settled = before['research'][UNIVERSITY], after['research'][UNIVERSITY]
    if research(entry) != prior or research(rows[-1]) != settled:
        raise ProtocolError('Original research call disagreed with the independent year checkpoints')
    locations = (UNIVERSITY, entry['x'], entry['y'])
    identities = [{row['id'] for row in state['bases'] if (row['owner'], row['x'], row['y']) == locations}
                  for state in (before, after)]
    if len(identities[0]) != 1 or identities[0] != identities[1]:
        raise ProtocolError('Original research contribution could not be linked to its settled base identity')
    contribution, required = entry['contribution'], threshold['required']
    if (entry['target'] != 32 or 32 in entry['owned'] or not 0 < entry['accumulated'] < required <= threshold['accumulated']
            or contribution <= 0 or threshold['accumulated'] != entry['accumulated'] + contribution
            or threshold['target'] != entry['target'] or threshold['owned'] != entry['owned']
            or research(threshold) != research(by_kind['advance-entry'])):
        raise ProtocolError('Original research labs did not account for the measured completion threshold')
    technology, labs = entry['target'], threshold['accumulated']
    newly_owned = sorted(entry['owned'] + [technology])
    acquisition, write, acquisition_return, advance_return = rows[3:7]
    if (any(row['tech'] != technology for row in (acquisition, write, acquisition_return))
            or advance_return['result'] != technology or acquisition['owned'] != entry['owned']
            or any(row['owned'] != newly_owned for row in (write, acquisition_return, advance_return))
            or any(row['accumulated'] != labs or row['target'] != -1 for row in rows[3:7])):
        raise ProtocolError('Original research acquisition did not retain the verified ownership transition')
    reset, select, selected = rows[7:10]
    if (any(row['accumulated'] != 0 or row['owned'] != newly_owned for row in rows[7:])
            or reset['target'] != -1 or select['target'] != -1
            or selected['result'] != 0 or selected['target'] != selected['result']
            or selected['target'] in newly_owned or research(selected) != settled):
        raise ProtocolError('Original research did not reset its labs and install the observed next target')
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], active=UNIVERSITY, owner=UNIVERSITY, research=research(row))
        item = row.get('tech', row.get('result'))
        if item is not None:
            event['technology'] = {'id': item, 'name': names[item]}
        events.append(event)
    base, = identities[0]
    return {'base': base, 'required_labs': required, 'remaining_at_entry': required - entry['accumulated'],
            'base_labs_contribution': contribution, 'events': events}
