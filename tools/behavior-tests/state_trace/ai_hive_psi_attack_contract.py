"""Guard a bounded original Hive Mind Worm encounter and all-player checkpoint series."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ai-hive-psi-attack.json'
PLAYERS = {f'player:{owner}' for owner in range(1, 8)}
ATTACKER = 'unit:player:2:mind-worms'
DEFENDER = 'unit:player:1:scout-patrol'
TILE_A, TILE_D = [1, 5], [2, 6]
DEFINITIONS = {
    '2': {'name': 'Scout Patrol', 'prototype_id': 2,
          'weapon': {'id': 0, 'name': 'Hand Weapons', 'value': 1},
          'armor': {'id': 0, 'name': 'No Armor', 'value': 1}},
    '8': {'name': 'Mind Worms', 'prototype_id': 8,
          'weapon': {'id': 15, 'name': 'Psi Attack', 'value': -1},
          'armor': {'id': 9, 'name': 'Psi Defense', 'value': -1}},
}


def actor(state, identity):
    matches = [unit for unit in state['units'] if unit['id'] == identity]
    if len(matches) != 1:
        raise ProtocolError('Original psi checkpoint lost a uniquely identified participant')
    return matches[0]


def xy(unit):
    return [unit['x'], unit['y']]


def check_fixture(held, staged, fixture):
    baseline = deepcopy(held)
    defender = actor(baseline, DEFENDER)
    worm = actor(baseline, ATTACKER)
    if (xy(defender), defender['damage'], defender['order_code'], xy(worm), worm['damage']) != ([19, 67], 0, 2, [1, 3], 0):
        raise ProtocolError('Original psi participants did not start in their independently observed tiles')
    for unit, tile in ((worm, TILE_A), (defender, TILE_D)):
        unit.update(x=tile[0], y=tile[1])
    defender['damage'] = fixture['defender_damage']
    for row in baseline['encounter']['relations']:
        if row[:2] in ([1, 2], [2, 1]):
            row[2] |= fixture['added_relationship_flags']
    before, after = baseline['encounter'].pop('tiles'), staged['encounter']['tiles']
    if len(before) != 2 or len(after) != 2:
        raise ProtocolError('Original encounter lost its two declared tile records')
    for old, new, role, position, owner in zip(before, after, ('attacker_tile', 'defender_tile'), (TILE_A, TILE_D), (2, 1), strict=True):
        if ([old['x'], old['y']] != position or old['role'] != role or old['territory_owner'] != 2
                or not old['visible_mask'] & 4 or old['items'] & 3
                or dict(old, occupant=owner, items=old['items'] | 2) != new):
            raise ProtocolError('Original psi fixture changed unrelated encounter tile fields')
    staged_comparable = deepcopy(staged)
    staged_comparable['encounter'].pop('tiles')
    if baseline != staged_comparable:
        raise ProtocolError('Original psi placement changed an undeclared all-player state field')


def check_worlds(points, fixture):
    if ([point['id'] for point in points] != ['held', 'prepared', 'resolved']
            or [point['state']['turn'] for point in points] != [1, 1, 2]):
        raise ProtocolError('Original psi trace lost its ordered MY2101 and MY2102 checkpoints')
    held, staged, resolved = (point['state'] for point in points)
    check_fixture(held, staged, fixture)
    attacked = fixture['defender_damage'] == 9
    base_ids = {base['id'] for base in held['bases']}
    starting_units = {unit['id'] for unit in held['units']}
    for state in (held, staged, resolved):
        if ({player['id'] for player in state['players']} != PLAYERS or set(state['research']) != PLAYERS
                or {base['owner'] for base in state['bases']} != PLAYERS
                or {base['id'] for base in state['bases']} != base_ids
                or [row[:2] for row in state['encounter']['relations']]
                != [[o, p] for o in range(1, 8) for p in range(8)]):
            raise ProtocolError('Original psi checkpoint lost all-player state, bases or a directed relationship slot')
    if len(starting_units) != 8 or {unit['id'] for unit in resolved['units']} != starting_units - ({DEFENDER} if attacked else set()):
        raise ProtocolError('Original psi combat did not preserve the other units and account for the Scout')
    worm = actor(resolved, ATTACKER)
    if (xy(worm), worm['damage'], worm['movement_spent_thirds']) != ((TILE_A, 3, 3) if attacked else ([1, 3], 0, 3)):
        raise ProtocolError('Original Hive Mind Worm outcome and world tile changed')
    if not attacked:
        scout = actor(resolved, DEFENDER)
        if (xy(scout), scout['damage']) != (TILE_D, 5):
            raise ProtocolError('Original survived Gaian Scout outcome and world tile changed')
    return attacked


def check_events(events, damage, attacked):
    context = {'kind', 'turn', 'active', 'unit_count', 'base_count'}
    names = {'enemy-turn': {'faction'}, 'battle-fight': {'attacker', 'target', 'offset', 'table_offset', 'option'},
             'battle-compute': {'attacker', 'defender', 'combat_type'},
             'battle-compute-return': {'attacker', 'defender', 'combat_type', 'offense', 'defense'},
             'vehicle-remove': {'unit'}}
    for event in events:
        if (not isinstance(event, dict) or event.get('kind') not in names
                or set(event) != context | names[event['kind']]):
            raise ProtocolError('Malformed original psi native event')
    compute = ['battle-compute', 'battle-compute-return'] * 2
    phase = ['battle-fight', *compute]
    battle = [*phase, *phase, 'vehicle-remove'] if attacked else phase
    order = ['enemy-turn', *battle] + ['enemy-turn'] * 6
    if [event['kind'] for event in events] != order:
        raise ProtocolError('Original psi native evaluation, commitment or removal chronology changed')
    turns = [event for event in events if event['kind'] == 'enemy-turn']
    expected_turns = [(faction, 1) for faction in range(2, 8)] + [(0, 2)]
    if ([(event['faction'], event['turn'], event['active'], event['unit_count']) for event in turns]
            != [(faction, turn, faction, 8 - int(attacked and faction != 2)) for faction, turn in expected_turns]):
        raise ProtocolError('Original psi battle did not resolve before the next ordinary faction turn')
    prefix = events[:len(battle) + 1]
    if (any((event['turn'], event['active'], event['unit_count']) != (1, 2, 8) for event in prefix)
            or any(event['base_count'] != 7 for event in events)):
        raise ProtocolError('Original psi battle escaped the stated Hive turn or changed the seven-base census')
    fight = [event for event in prefix if event['kind'] == 'battle-fight']
    if ([event['option'] for event in fight] != ([0, 1] if attacked else [0])
            or any(event['target'] != TILE_D or (event['offset'], event['table_offset']) != (2, 0) for event in fight)):
        raise ProtocolError('Original Hive fight selection changed its evaluated or committed target')
    attacker = {'owner': 2, 'prototype_id': 8, 'slot': 2, 'x': TILE_A[0], 'y': TILE_A[1],
                'damage': 0, 'order': 24, 'morale': 1}
    defender = {'owner': 1, 'prototype_id': 2, 'slot': 0, 'x': TILE_D[0], 'y': TILE_D[1],
                'damage': damage, 'order': 2, 'morale': 1}
    for index, row in enumerate(fight):
        if row['attacker'] != dict(attacker, order=24 if index == 0 else 88):
            raise ProtocolError('Original Hive fight entry did not bind the declared worms and their tile')
        start = 2 + index * len(phase)
        for entry, returned in ((events[start], events[start + 1]), (events[start + 2], events[start + 3])):
            if ((entry['attacker'], entry['defender'], entry['combat_type']) != (row['attacker'], defender, 0)
                    or any(entry[key] != returned[key] for key in entry if key != 'kind')
                    or any(type(returned[key]) is not int or returned[key] <= 0 for key in ('offense', 'defense'))):
                raise ProtocolError('Original psi strength return disagreed with the verified native participant entry')
    if attacked and prefix[-1]['unit'] != dict(defender, damage=13):
        raise ProtocolError('Original committed psi combat lost the exact Gaian Scout removal event')


def normalize(points, fixture, definitions, events):
    if definitions != DEFINITIONS:
        raise ProtocolError('Original Scout or Mind Worm loaded combat component definition changed')
    attacked = check_worlds(points, fixture)
    check_events(events, fixture['defender_damage'], attacked)
    return {'definitions': definitions, 'attacker': ATTACKER, 'defender': DEFENDER,
            'committed': attacked, 'events': events}


def compare_cases(rows):
    control, engaged = [row['output']['checkpoints'] for row in rows]
    if control[0] != engaged[0]:
        raise ProtocolError('Original psi pair started with differing all-player state')
    staged = deepcopy(control[1])
    actor(staged['state'], DEFENDER)['damage'] = 9
    if staged != engaged[1]:
        raise ProtocolError('Original psi pair changed a staged field beyond the declared Scout damage')
