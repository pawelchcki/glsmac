"""Validate original Hive capital reinforcement allocation and AI action."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_capital_guard_contract as guard
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-reinforcement.json'
DOCUMENT = SOURCE.parent / 'ai-hive-reinforcement-contract.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-physics-completion.json'
PREFIX_CASE = 'gaian-original-university-applied-physics-completion'
PROFILE = 'ai-hive-reinforcement-v1'
CITY, NEW_SLOT, HIVE = guard.CAPITAL, 7, 'player:2'


def hive_scouts(state):
    return [row for row in state['units'] if row['owner'] == HIVE]


def actor(row):
    return {'slot': row['native_slot'], 'prototype_id': row['prototype_id'], 'tile': [row['x'], row['y']],
            'order': row['order_code'], 'spent': row['movement_spent_thirds'], 'damage': row['damage'],
            'home': row['home_native_slot']}


def check_world(points, fixture):
    if ([row['id'] for row in points] != ['resolved-2104', 'resolved-2105']
            or (fixture['profile'], fixture['prior_case'], fixture['bilateral_flags'], fixture['capital'],
                fixture['native_turn'], fixture['prototype_id']) != (PROFILE, PREFIX_CASE, 24, CITY, 4, 2)):
        raise ProtocolError('Original Hive reinforcement lost its declared route')
    states = [row['state'] for row in points]
    roster = set(guard.bloom.ROSTER)
    for index, state in enumerate(states):
        turn = 4 + index
        if (state['turn'] != turn or {row['id'] for row in state['players']} != roster
                or {row['owner'] for row in state['bases']} != roster or {row['owner'] for row in state['units']} != roster
                or len(state['bases']) != 7 or len(state['units']) != 7 + index or set(state['research']) != roster
                or set(state['ecology']['treasuries']) != roster or state['terrain']['tile_count'] != 1600):
            raise ProtocolError('Original Hive reinforcement lost an all-player state')
        scouts = [actor(row) for row in hive_scouts(state)]
        expected = [dict(slot=1, prototype_id=2, tile=CITY, order=2, spent=3, damage=0, home=-1)]
        if index:
            expected.append(dict(expected[0], slot=NEW_SLOT, home=1))
        base = guard.hive_city(state)
        if (scouts != expected or ([base['x'], base['y']], base['native_slot'], base['project']['id'], base['resources']['minerals'])
                != (CITY, 1, 0 if index else 2, 0 if index else 8)):
            raise ProtocolError('Original Hive reinforcement capital or Scout inventory disagrees with the settled record')
        names = state['capital_guard_native']
        relations = names['relations']
        if (names['camera'] != {'zoom_factor': 0, 'target_tile': guard.GAIA} or len(relations) != 56
                or any(relations[key] != 24 for key in guard.DIRECTED)):
            raise ProtocolError('Original Hive reinforcement changed the expected camera or relationship context')
        places = state['reinforcement_locations']
        for domain in ('bases', 'units'):
            expected = {row['id']: [row['x'], row['y']] for row in state[domain]}
            if ({key: val['tile'] for key, val in places[domain].items()} != expected
                    or any(not 0 <= val['visibility_mask'] <= 255 for val in places[domain].values())):
                raise ProtocolError('Original Hive reinforcement lost native entity location or visibility')
        if any(places['units'][row['id']]['visibility_mask'] & 2 for row in hive_scouts(state)):
            raise ProtocolError('Original Hive reinforcement exceeded its offscreen scope')
        paint = state['capital_guard_presentation']
        if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
                or {key: row['label'] for key, row in paint['elements'].items()} != {
                    'gaia-city': "GAIA'S LANDING", 'turn-complete': 'TURN COMPLETE',
                    'mission-year': f'MISSION YEAR {2100 + turn}',
                }):
            raise ProtocolError('Original Hive reinforcement lost its measured local viewport')
    return states


def check_events(events, before, after):
    order = ['production-entry', 'vehicle-create-entry', 'vehicle-create-return', 'production-return',
             'hive-dispatch-entry', *(['scout-action-entry', 'scout-action-return'] * 2)]
    if [row['kind'] for row in events] != order or any((row['turn'], row['owner']) != (4, 2) for row in events):
        raise ProtocolError('Original Hive reinforcement lost its native production or AI dispatch chronology')
    observed = [(row['x'], row['y'], row['project_id'], row['minerals']) for row in events[:5]]
    city_before, city_after = [guard.hive_city(state) for state in (before, after)]
    if (observed != [(*CITY, 2, 8), (*CITY, 2, 0), (*CITY, 2, 0), (*CITY, 0, 0), (*CITY, 0, 0)]
            or events[0]['project_id'] != city_before['project']['id'] or events[3]['project_id'] != city_after['project']['id']
            or events[3]['result'] != 0 or [row['units'] for row in events[1:3]] != [7, 8]):
        raise ProtocolError('Original Hive reinforcement production did not match the verified capital stock and queue')
    settled = [actor(row) for row in hive_scouts(after)]
    scout = settled[1]
    if events[2]['vehicle'] != dict(scout, order=0, spent=0):
        raise ProtocolError('Original Hive reinforcement allocation did not create the same idle capital Scout')
    dispatched = [dict(row, order=24, spent=0) for row in settled]
    if events[4]['scouts'] != dispatched:
        raise ProtocolError('Original Hive dispatch lost the guarded Scout orders before their actions')
    want = [dispatched[1], settled[1], dispatched[0], settled[0]]
    projections = [{key: value for key, value in row.items() if key not in {'kind', 'turn', 'owner'}} for row in events[5:]]
    if projections != want:
        raise ProtocolError('Original Hive reinforcement did not act before the resident Scout and return on capital guard')


def normalize(points, fixture, events):
    before, after = check_world(points, fixture)
    check_events(events, before, after)
    return {'capital': guard.hive_city(after)['id'], 'born_slot': NEW_SLOT, 'first_action_slots': [7, 1],
            'stock_at_production_entry': 8, 'stock_at_allocation': 0, 'successor_project': 0, 'events': events}
