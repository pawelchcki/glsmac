"""Validate a paired original first-city ecology response and warning lifecycle."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ecology-bloom.json'
BLOOM_TILE = [20, 62]
CITY = 'base:player:1:19:67:0'
SCENES = ('interlude-cover', 'interlude-story', 'fungus-warning')
INPUTS = {'interlude-cover': (510, 492), 'interlude-story': (314, 326), 'fungus-warning': (510, 431)}
WARNING = "FUNGUS GROWS NEAR GAIA'S LANDING!"
FUNGUS = 32
ROSTER = {f'player:{slot}' for slot in range(1, 8)}


def terrain(entry, current):
    return {'tile_count': len(current), 'census_sha256': hashlib.sha256(json.dumps(current, separators=(',', ':')).encode()).hexdigest(),
            'changes_from_entry': [{'before': old, 'after': new} for old, new in zip(entry, current, strict=True) if old != new],
            'fungus_tiles': [row[1:3] for row in current if row[9] & FUNGUS]}


def city_and_owner(state):
    city = state['ecology']['cities'][CITY]
    return {'damage': city['damage'], **state['ecology']['faction_counters']['player:1']}


def normalized_world(state):
    world = deepcopy({key: value for key, value in state.items() if key not in ('ecology_presentation', 'ecology_trace')})
    ecology = world['ecology']
    ecology['cities'][CITY]['damage'] = 0
    ecology['faction_counters']['player:1'] = {'clean_minerals_modifier': 0, 'ecology_accumulator': 0}
    ecology.pop('terrain')
    return world


def check_worlds(points, positive):
    labels = ['held', 'eco-entry', 'eco-input', *(SCENES if positive else ()), 'eco-return', 'resolved']
    if ([point['id'] for point in points] != labels or [point['state']['turn'] for point in points] != [1] + [2] * (len(labels) - 1)):
        raise ProtocolError('Original ecology lost its ordered ordinary upkeep and scene checkpoints')
    by_id = {point['id']: point['state'] for point in points}
    for state in by_id.values():
        ecology = state['ecology']
        if ({p['id'] for p in state['players']} != ROSTER or set(state['research']) != ROSTER
                or {u['owner'] for u in state['units']} != ROSTER or {b['owner'] for b in state['bases']} != ROSTER
                or len(state['units']) != 7 or len(state['bases']) != 7
                or set(ecology['faction_counters']) != ROSTER or set(ecology['treasuries']) != ROSTER
                or set(ecology['cities']) != {city['id'] for city in state['bases']}
                or ecology['cities'][CITY]['facility_ids'] != [1]):
            raise ProtocolError('Original ecology world missed a faction, city, unit or installed facility')
    entry, staged = by_id['eco-entry'], by_id['eco-input']
    expected = deepcopy(entry)
    expected['ecology_event']['event_index'] += 1
    expected['ecology']['cities'][CITY]['damage'] = 200 if positive else 0
    expected['ecology']['terrain'] = staged['ecology']['terrain']
    if expected != staged:
        raise ProtocolError('Original ecology fixture changed an unrelated world, city or faction field')
    return by_id


def check_terrain(worlds, positive):
    before = [55000, *BLOOM_TILE, 97, 64, 1, 0, 1, 0, 0, 4194304]
    revealed = before.copy()
    revealed[6] = 2
    fungus = revealed.copy()
    fungus[9] = FUNGUS
    for phase, state in worlds.items():
        terrain = state['ecology']['terrain']
        if terrain['tile_count'] != 1600:
            raise ProtocolError('Original ecology map census changed size')
        if phase in ('held', 'eco-entry'):
            if terrain['fungus_tiles'] or (phase == 'eco-entry' and terrain['changes_from_entry']):
                raise ProtocolError('Original ecology entry already contains a bloom or unrelated terrain difference')
            continue
        bloomed = positive and phase in ('fungus-warning', 'eco-return', 'resolved')
        options = (revealed, fungus) if positive and phase in SCENES[:2] else ((fungus,) if bloomed else (revealed,))
        if not any(terrain['changes_from_entry'] == [{'before': before, 'after': after}]
                   and terrain['fungus_tiles'] == ([BLOOM_TILE] if after == fungus else []) for after in options):
            raise ProtocolError('Original ecology outcome differs from the single observed world-tile transition')


def check_events(worlds, events, pressure):
    expected = [('enemy-turn', 1, slot) for slot in range(2, 8)] + [('enemy-turn', 2, 0)]
    stages = ('eco-entry', 'eco-input', 'eco-return')
    expected.extend((label, 2, 1) for label in stages)
    if [(row['kind'], row['turn'], row['active']) for row in events] != expected:
        raise ProtocolError('Original ecology no longer follows the ordinary rival round at Gaian upkeep')
    if ([row['faction'] for row in events[:7]] != [2, 3, 4, 5, 6, 7, 0]
            or any((row['unit_count'], row['base_count']) != (7, 7) for row in events)):
        raise ProtocolError('Original ecology native roster or world changed unexpectedly')
    expected_counters = [(0, 0, 0), (pressure, 0, 0), (pressure, int(bool(pressure)), 266 if pressure else 0)]
    for index, (phase, values) in enumerate(zip(stages, expected_counters, strict=True), 7):
        state = worlds[phase]
        event = events[index]
        if (state['ecology_event']['event_index'] != index
                or (event['damage'], event['clean_minerals_modifier'], event['ecology_accumulator']) != values
                or any(event[key] != value for key, value in city_and_owner(state).items())):
            raise ProtocolError('Original ecology damage or faction counter disagreed with the paired native event')


def check_paint(worlds, positive):
    elements_by_phase = {'eco-return': {'map-warning'} if positive else set(),
                         'resolved': {'mission-year', 'terrain', 'tile-coordinates'} if positive else {'mission-year'}}
    if positive:
        elements_by_phase.update({'interlude-cover': {'title', 'subtitle', 'book', 'date', 'ok'},
                                  'interlude-story': {'opening-words', 'story-text'},
                                  'fungus-warning': {'caption', 'message', 'illustration', 'ok'}})
    for phase, roles in elements_by_phase.items():
        paint = worlds[phase]['ecology_presentation']
        elements = paint['elements']
        if (paint['space'], paint['size'], set(elements)) != (VIEWPORT_SPACE, [1024, 768], roles):
            raise ProtocolError('Original ecology did not measure the full declared paint projection')
        for element in elements.values():
            x1, y1, x2, y2 = element['bounds']
            if not (0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768):
                raise ProtocolError('Original ecology paint falls outside the observed viewport')
        if phase in INPUTS:
            element = elements['story-text' if phase == 'interlude-story' else 'ok']
            x, y = INPUTS[phase]
            x1, y1, x2, y2 = element['bounds']
            if not (x1 <= x < x2 and y1 <= y < y2):
                raise ProtocolError('Original ecology click missed its observed page or control')


def normalize(points, fixture, events):
    pressure = fixture['ecological_damage_input']
    if pressure not in (0, 200) or fixture['visible_tile'] != BLOOM_TILE:
        raise ProtocolError('Original ecology does not support another comparison input')
    worlds = check_worlds(points, bool(pressure))
    check_terrain(worlds, bool(pressure))
    check_events(worlds, events, pressure)
    check_paint(worlds, bool(pressure))
    return {'base': CITY, 'bloom_tile': BLOOM_TILE if pressure else None, 'events': events}


def compare_cases(rows):
    control, positive = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for phase in ('held', 'eco-entry'):
        if control[phase] != positive[phase]:
            raise ProtocolError('Original ecology comparison diverged before the declared damage input')
    for phase in ('eco-input', 'eco-return', 'resolved'):
        if normalized_world(control[phase]) != normalized_world(positive[phase]):
            raise ProtocolError(f'Original ecology comparison changed another all-player world field at {phase}')
