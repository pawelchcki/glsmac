"""Validate original base hurry expenditures against all-faction balance changes."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hurry-energy.json'
TURN_ORDER = [2, 3, 4, 5, 6, 7, 1]
SPENDERS = {4, 5}
CORE = {'kind', 'turn', 'owner', 'x', 'y', 'project', 'minerals', 'credits'}
STORE_FIELDS = {'hurry-minerals': 'minerals', 'hurry-debit': 'credits', 'base-collection': 'credits'}
EVENTS = {'hurry-entry', 'hurry-return'} | set(STORE_FIELDS)


def validate_rows(rows):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original AI hurry energy event')
        kind = row['kind']
        expected = CORE | ({'before'} if kind in STORE_FIELDS else set())
        if (kind not in EVENTS or set(row) != expected
                or any(type(value) is not int for key, value in row.items() if key != 'kind')):
            raise ProtocolError('Malformed original AI hurry energy event')
    phases = [(slot, list(group)) for slot, group in groupby(rows, key=lambda row: row['owner'])]
    if [slot for slot, _ in phases] != TURN_ORDER:
        raise ProtocolError('Original AI hurry energy trace lacks the complete faction order')
    for slot, group in phases:
        stores = ['hurry-minerals', 'hurry-debit'] if slot in SPENDERS else []
        if [row['kind'] for row in group] != ['hurry-entry', *stores, 'hurry-return', 'base-collection']:
            raise ProtocolError('Original AI hurry energy trace missed its ordered calls and stores')
    return phases


def normalize_events(rows, before, after):
    owners = {f'player:{slot}' for slot in TURN_ORDER}
    if ((before['turn'], after['turn']) != (2, 3)
            or any(set(point['energy_credits']) != owners for point in (before, after))):
        raise ProtocolError('Original AI hurry energy checkpoints lack the declared round or full treasury roster')
    names = {base['project']['id']: base['project']['name'] for state in (before, after) for base in state['bases']}
    bases = [{(base['owner'], base['x'], base['y']): base for base in state['bases']} for state in (before, after)]
    events = []
    for slot, group in validate_rows(rows):
        owner = f'player:{slot}'
        entry = group[0]
        base_key = (owner, entry['x'], entry['y'])
        if (any(base_key not in world for world in bases)
                or bases[0][base_key]['id'] != bases[1][base_key]['id']):
            raise ProtocolError('Original AI hurry energy event lost its persistent city owner or position')
        turn = 3 if slot == 1 else 2
        final = bases[1][base_key]
        credits, minerals = before['energy_credits'][owner], entry['minerals']
        for row in group:
            kind = row['kind']
            if (row['turn'], row['x'], row['y']) != (turn, entry['x'], entry['y']) or row['project'] not in names:
                raise ProtocolError('Original AI hurry energy event escaped its world or observed round')
            event = dict(kind=kind, turn=turn, owner=owner, base=final['id'], minerals=row['minerals'],
                         credits=row['credits'], project={'id': row['project'], 'name': names[row['project']]})
            if kind in STORE_FIELDS:
                field = STORE_FIELDS[kind]
                event.update(before=row['before'], delta=row[field] - row['before'])
            if kind == 'hurry-minerals':
                if row['before'] != minerals or event['delta'] < 0:
                    raise ProtocolError('Original AI hurry mineral result did not follow its entry stock')
                minerals = row['minerals']
            if kind in ('hurry-debit', 'base-collection'):
                if row['before'] != credits or (kind == 'hurry-debit' and event['delta'] >= 0):
                    raise ProtocolError('Original AI hurry or collection store broke its treasury sequence')
                credits = row['credits']
            if row['credits'] != credits or (kind != 'base-collection' and row['minerals'] != minerals):
                raise ProtocolError('Original AI hurry chronology contained an unpaired credit or mineral change')
            if kind != 'base-collection' and row['project'] != entry['project']:
                raise ProtocolError('Original AI hurry changed its queued project inside the call')
            events.append(event)
        if credits != after['energy_credits'][owner]:
            raise ProtocolError('Original AI hurry and collection did not reconcile with the settled treasury')
        if slot in SPENDERS and (entry['project'] != final['project']['id'] or minerals != final['resources']['minerals']):
            raise ProtocolError('Original AI hurry project or mineral store disagreed with settled city state')
    return events
