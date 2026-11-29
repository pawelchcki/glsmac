"""Validate original University Applied Physics completion by ordinary labs."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_research_completion_contract as completion, ai_university_research_variant_contract as prior
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-university-physics-completion.json'
DOCUMENT = SOURCE.parent / 'ai-university-physics-completion-contract.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-research-variant.json'
PREFIX_CASE = 'gaian-original-university-research-variant-vendetta'
PROFILE = 'ai-university-physics-completion-v1'
TECH_NAMES = {0: 'Biogenetics', 2: 'Information Networks', 3: 'Applied Physics', 4: 'Social Psych'}
CITY, TECHNOLOGY, SUCCESSOR = [12, 8], 3, 4
PHASES = ['held', 'prepared', *(f'resolved-{year}' for year in range(2102, 2108))]
UNIVERSITY = completion.UNIVERSITY


def research(owned, target, labs):
    return {'owned_tech_ids': owned, 'target_id': target, 'accumulated': labs}


def check_world(points, fixture):
    if ([row['id'] for row in points] != PHASES or fixture['profile'] != PROFILE or fixture['prior_case'] != PREFIX_CASE
            or (fixture['bilateral_flags'], fixture['completion_turn'], fixture['target']) != (24, 7, TECHNOLOGY)):
        raise ProtocolError('Original Applied Physics completion changed its declared scenario')
    states = [point['state'] for point in points]
    roster = prior.guard.bloom.ROSTER
    initial, pre_completion, completed = [2], [0, 2], [0, 2, 3]
    expected_research = [research(initial, -1, 0)] * 2 + [research(pre_completion, -1, 0)]
    expected_research += [research(pre_completion, TECHNOLOGY, labs) for labs in (2, 4, 7, 9)]
    expected_research += [research(completed, SUCCESSOR, 0)]
    for index, (state, science) in enumerate(zip(states, expected_research, strict=True)):
        turn = (1, 1, 2, 3, 4, 5, 6, 7)[index]
        extra = turn >= 5
        if (state['turn'] != turn or state['research'][UNIVERSITY] != science
                or {row['id'] for row in state['players']} != roster or set(state['research']) != roster
                or {row['owner'] for row in state['bases']} != roster or {row['owner'] for row in state['units']} != roster
                or set(state['ecology']['treasuries']) != roster or len(state['bases']) != 7
                or len(state['units']) != (8 if extra else 7) or state['terrain']['tile_count'] != 1600):
            raise ProtocolError('Original Applied Physics calendar, research or all-faction projection differs')
        hive = [row for row in state['units'] if row['owner'] == 'player:2']
        if ([(row['native_slot'], row['prototype_id'], row['x'], row['y']) for row in hive]
                != ([(1, 2, 1, 3), (7, 2, 1, 3)] if extra else [(1, 2, 1, 3)])):
            raise ProtocolError('Original Applied Physics campaign lost the earlier Hive reinforcement')
        context = state['capital_guard_native']
        locations = state['university_locations']
        scout = prior.guard.player_actor(state, UNIVERSITY)
        if (context['camera'] != {'zoom_factor': 0, 'target_tile': [19, 67]}
                or len(context['relations']) != 56
                or any(context['relations'][key] != (24 if index else 0) for key in prior.guard.DIRECTED)
                or locations['city_tile'][1:3] != CITY or locations['city_tile'][9] & 1 != 1
                or locations['scout_tile'][1:3] != [scout['x'], scout['y']]
                or any(row[6] & 2 for row in locations.values())):
            raise ProtocolError('Original Applied Physics lost the verified ownership context and native visibility')
        if index != 1:
            view = state['capital_guard_presentation']
            if ((view['space'], view['size']) != (VIEWPORT_SPACE, [1024, 768])
                    or {key: val['label'] for key, val in view['elements'].items()} != {
                        'mission-year': f'MISSION YEAR {2100 + turn}', 'turn-complete': 'TURN COMPLETE',
                        'gaia-city': "GAIA'S LANDING",
                    }):
                raise ProtocolError('Original Applied Physics turn lost its measured Gaian viewport')
    return states


def check_events(rows, before, after, names):
    edges = completion.verify_rows(rows)
    entry, threshold = rows[:2]
    contribution, required, measured = entry['contribution'], threshold['required'], threshold['accumulated']
    if (names != TECH_NAMES or [entry['x'], entry['y']] != CITY or (contribution, required, measured) != (3, 10, 12)
            or completion.research(entry) != before['research'][UNIVERSITY]
            or completion.research(rows[-1]) != after['research'][UNIVERSITY]
            or not 0 < entry['accumulated'] < required <= measured
            or contribution <= 0 or entry['accumulated'] + contribution != measured
            or completion.research(threshold) != research([0, 2], TECHNOLOGY, measured)
            or completion.research(edges['advance-entry']) != completion.research(threshold)):
        raise ProtocolError('Original Applied Physics verified threshold does not account for the research contribution')
    if (any(row['tech'] != TECHNOLOGY for row in rows[3:6])
            or rows[6]['result'] != TECHNOLOGY or completion.research(rows[3]) != research([0, 2], -1, measured)
            or any(completion.research(row) != research([0, 2, 3], -1, measured) for row in rows[4:7])):
        raise ProtocolError('Original Applied Physics award disagrees with its ownership write')
    if (any(completion.research(row) != research([0, 2, 3], -1, 0) for row in rows[7:9])
            or rows[9]['result'] != SUCCESSOR
            or any(completion.research(row) != research([0, 2, 3], SUCCESSOR, 0) for row in rows[9:])):
        raise ProtocolError('Original Applied Physics did not reset labs and choose the verified successor')
    base, = [row for row in before['bases'] if row['owner'] == UNIVERSITY and [row['x'], row['y']] == CITY]
    if [row['id'] for row in after['bases'] if row['owner'] == UNIVERSITY and [row['x'], row['y']] == CITY] != [base['id']]:
        raise ProtocolError('Original Applied Physics base identity differs from the paired settled world')
    return base['id'], required, contribution, measured


def semantic_events(rows, names):
    events = []
    for row in rows:
        event = dict(kind=row['kind'], turn=row['turn'], active=UNIVERSITY, owner=UNIVERSITY,
                     research=completion.research(row))
        item = row.get('tech', row.get('result'))
        if item is not None:
            event['technology'] = {'id': item, 'name': names[item]}
        events.append(event)
    return events


def normalize(points, fixture, rows, names):
    states = check_world(points, fixture)
    base, required, contribution, measured = check_events(rows, *states[-2:], names)
    return {'base': base, 'base_tile': CITY, 'required_labs': required, 'remaining_at_entry': required - rows[0]['accumulated'],
            'base_labs_contribution': contribution, 'accumulated_at_threshold': measured,
            'labs_above_requirement_at_threshold': measured - required, 'events': semantic_events(rows, names)}
