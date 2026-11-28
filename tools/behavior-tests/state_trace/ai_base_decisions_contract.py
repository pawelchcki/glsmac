"""Validate and normalize the original base decision observation."""

from itertools import groupby
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-base-decisions.json'
FIELDS = {
    'production-entry': set(),
    'production-return': {'result'},
    'selection-entry': set(),
    'selection-return': {'selected'},
    'commit-entry': {'selected'},
    'commit-return': set(),
}
BASE_FIELDS = {'kind', 'turn', 'owner', 'x', 'y', 'minerals', 'project_id'}
UPKEEP_EVENTS = ['production-entry', 'production-return']
DECISION_EVENTS = ['selection-entry', 'selection-return', 'commit-entry', 'commit-return']
TURN_ORDER = [2, 3, 4, 5, 6, 7, 1]


def index_bases(state):
    bases = {(base['owner'], base['x'], base['y']): base for base in state['bases']}
    roster = {f'player:{slot}' for slot in TURN_ORDER}
    if len(bases) != 7 or {owner for owner, _, _ in bases} != roster or set(state['research']) != roster:
        raise ProtocolError('Original AI production case requires the complete seven-base opening fixture')
    return bases


def verify_event_order(rows):
    groups = [(owner, list(events)) for owner, events in groupby(rows, key=lambda row: row['owner'])]
    if [owner for owner, _ in groups] != TURN_ORDER:
        raise ProtocolError('Original AI production capture missed its complete faction order')
    for owner, group in groups:
        kinds = [row['kind'] for row in group]
        count = (len(kinds) - len(UPKEEP_EVENTS)) // len(DECISION_EVENTS)
        if ((owner == 1 and count != 0) or (owner != 1 and count < 1)
                or kinds != UPKEEP_EVENTS + DECISION_EVENTS * count):
            raise ProtocolError('Original AI production capture missed an ordered upkeep or decision boundary')
    return groups


def normalize_events(rows, before, after):
    initial_bases, final_bases = index_bases(before), index_bases(after)
    if initial_bases.keys() != final_bases.keys():
        raise ProtocolError('Original AI production event fixture base identities changed')
    project_names = {base['project']['id']: base['project']['name']
                     for bases in (initial_bases, final_bases) for base in bases.values()}
    for row in rows:
        if not isinstance(row, dict):
            raise ProtocolError('Unknown or malformed original AI production event')
        kind = row.get('kind')
        extras = FIELDS.get(kind) if isinstance(kind, str) else None
        if (extras is None or set(row) != BASE_FIELDS | extras
                or any(type(value) is not int for key, value in row.items() if key != 'kind')):
            raise ProtocolError('Unknown or malformed original AI production event')
    normalized = []
    for slot, group in verify_event_order(rows):
        owner = f'player:{slot}'
        first = group[0]
        base_key = (owner, first['x'], first['y'])
        if base_key not in initial_bases:
            raise ProtocolError('Original AI production event escaped the declared base fixture')
        initial, final = initial_bases[base_key], final_bases[base_key]
        turn = 2 if slot == 1 else 1
        queued, selected = initial['project']['id'], None
        for row in group:
            kind = row['kind']
            if (row['x'], row['y'], row['turn']) != (initial['x'], initial['y'], turn):
                raise ProtocolError('Original AI production event changed the observed base or turn')
            if kind == 'selection-return':
                selected = row['selected']
            if kind == 'commit-return':
                queued = selected
            if row['project_id'] != queued or queued not in project_names:
                raise ProtocolError('Original AI production queue disagreed with its preceding selector or checkpoint')
            minerals = (initial if kind == 'production-entry' else final)['resources']['minerals']
            if row['minerals'] != minerals:
                raise ProtocolError('Original AI production minerals disagreed with the independent settled snapshots')
            event = dict(kind=kind, turn=turn, owner=owner, base=initial['id'], minerals=row['minerals'],
                         project=dict(id=queued, name=project_names[queued]))
            if 'selected' in row:
                if row['selected'] != selected or selected not in project_names:
                    raise ProtocolError('Original AI project selection result was not forwarded or recognized')
                event['selected_project'] = dict(id=selected, name=project_names[selected])
            if 'result' in row:
                event['return_code'] = row['result']
            normalized.append(event)
        if queued != final['project']['id']:
            raise ProtocolError('Original AI production queue disagreed with the independent settled project')
    return normalized
