"""Validate two original University free and ongoing technology choices."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_capital_guard_contract as guard, ai_technology_contract as technology
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-university-research-variant.json'
DOCUMENT = SOURCE.parent / 'ai-university-research-variant-contract.md'
FIRST_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-capital-guard.json'
SECOND_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-guard-second.json'
PROFILE = 'ai-university-research-variant-v1'
UNIVERSITY = technology.UNIVERSITY
TECH_NAMES = {0: 'Biogenetics', **technology.TECH_NAMES}
CHOICES = {8: (3, 32), 24: (0, 3)}
PHASES = ['held', 'prepared', 'resolved-2102', 'resolved-2103']


def prior_world(state):
    return {key: value for key, value in state.items() if key not in {'university_locations', 'university_variant'}}


def check_world(points, flags):
    if [row['id'] for row in points] != PHASES:
        raise ProtocolError('Original University research variant lost an all-player phase')
    states = [point['state'] for point in points]
    roster = guard.bloom.ROSTER
    for index, state in enumerate(states):
        turn = (1, 1, 2, 3)[index]
        if (state['turn'] != turn or {row['id'] for row in state['players']} != roster
                or {row['owner'] for row in state['bases']} != roster or {row['owner'] for row in state['units']} != roster
                or set(state['research']) != roster or set(state['ecology']['treasuries']) != roster
                or len(state['bases']) != 7 or len(state['units']) != 7 or state['terrain']['tile_count'] != 1600):
            raise ProtocolError('Original University research variant lost its full seven-faction world')
        position = state['university_locations']
        native = state['capital_guard_native']
        gaian_mask = 2
        relations = native['relations']
        scout = guard.player_actor(state, UNIVERSITY)
        if (len(relations) != 56 or any(relations[name] != (flags if index else 0) for name in guard.DIRECTED)
                or native['camera'] != {'zoom_factor': 0, 'target_tile': guard.GAIA}
                or position['city_tile'][1:3] != [12, 8] or position['city_tile'][9] & 1 != 1
                or position['scout_tile'][1:3] != [scout['x'], scout['y']] or position['scout_tile'][9] & 2 != 2
                or any(row[6] & gaian_mask for row in position.values())):
            raise ProtocolError('Original University research variant lost native position, visibility or relationship readback')
        if index != 1:
            paint = state['capital_guard_presentation']
            if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
                    or {key: row['label'] for key, row in paint['elements'].items()} != {
                        'mission-year': f'MISSION YEAR {2100 + turn}', 'turn-complete': 'TURN COMPLETE',
                        'gaia-city': "GAIA'S LANDING",
                    }):
                raise ProtocolError('Original University research variant lost its painted Gaian map context')
    return states


def check_shape(rows):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original University variant event')
        extras = technology.EXTRAS.get(row.get('kind'))
        if (extras is None or set(row) != technology.CORE | extras or not isinstance(row['source'], str)
                or not isinstance(row['owned'], list) or any(type(tech) is not int for tech in row['owned'])
                or any(type(value) is not int for key, value in row.items() if key not in {'kind', 'source', 'owned'})):
            raise ProtocolError('Malformed original University variant event')
    if (tuple((row['turn'], row['source'], row['kind']) for row in rows) != technology.ORDER
            or any(row['active'] != (3 if row['turn'] else 0) for row in rows)):
        raise ProtocolError('Original University variant lost its verified choice order or caller faction')


def choice(rows, states, flags, names):
    check_shape(rows)
    if names != TECH_NAMES:
        raise ProtocolError('Original University variant loaded different technology definitions')
    free, target = CHOICES[flags]
    technology.check_acquisition(*rows[:3], 2)
    technology.check_acquisition(*rows[6:9], free)
    first = {'owned_tech_ids': [2], 'target_id': -1, 'accumulated': 0}
    held = sorted([2, free])
    gained = {'owned_tech_ids': held, 'target_id': -1, 'accumulated': 0}
    ongoing = {'owned_tech_ids': held, 'target_id': target, 'accumulated': 2}
    if ([state['research'][UNIVERSITY] for state in states] != [first, first, gained, ongoing]
            or [technology.research(rows[index]) for index in (2, 3, 4, 6)] != [first] * 4
            or (rows[3]['free_selection_count'], rows[5]['target'], rows[5]['result'], rows[5]['accumulated'], rows[5]['owned'])
            != (1, free, free, 0, [2])
            or rows[9]['result'] != free or technology.research(rows[9]) != gained
            or technology.research(rows[10]) != dict(ongoing, target_id=-1)
            or rows[11]['result'] != target or technology.research(rows[11]) != ongoing):
        raise ProtocolError('Original University free acquisition or ongoing target did not match its settled research')
    return free, target


def semantic_events(rows, names):
    result = []
    for row in rows:
        active = f"player:{row['active']}" if row['active'] else None
        event = dict(kind=row['kind'], source=row['source'], turn=row['turn'], owner=UNIVERSITY,
                     active=active, research=technology.research(row))
        identity = row.get('tech', row.get('result'))
        if identity is not None:
            event['technology'] = {'id': identity, 'name': names[identity]}
        if 'free_selection_count' in row:
            event['free_selection_count'] = row['free_selection_count']
        if 'other_faction' in row:
            event.update(other_faction_slot=row['other_faction'], share_flag=row['share'])
        result.append(event)
    return result


def normalize(points, fixture, rows, names):
    flags = fixture['bilateral_flags']
    if (fixture['profile'] != PROFILE or flags not in CHOICES or fixture['gaian_tile'] != guard.GAIA
            or fixture['hive_capital'] != guard.CAPITAL or fixture['next_turn'] != 3):
        raise ProtocolError('Original University research variant changed its declared pair')
    states = check_world(points, flags)
    free, target = choice(rows, states, flags, names)
    loaded = {identity: {'id': identity, 'name': names[identity]} for identity in (2, free, target)}
    return {'flags': flags, 'fixed_grant': loaded[2], 'free_choice': loaded[free], 'ongoing_choice': loaded[target],
            'events': semantic_events(rows, names)}


def compare_cases(rows):
    control, vendetta = [[row['state'] for row in case['output']['checkpoints']] for case in rows]
    earlier, later = [state[1]['capital_guard_native']['relations'] for state in (control, vendetta)]
    expected = {key: 24 if key in guard.DIRECTED else value for key, value in earlier.items()}
    if (control[0] != vendetta[0] or later != expected
            or control[1]['university_locations'] != vendetta[1]['university_locations']):
        raise ProtocolError('Original University variant did not share its starting state before the Vendetta change')
    before, after = [state[-1]['university_variant']['events'] for state in (control, vendetta)]
    if before[:5] != after[:5]:
        raise ProtocolError('Original University variants differed before the alternate free decision')
