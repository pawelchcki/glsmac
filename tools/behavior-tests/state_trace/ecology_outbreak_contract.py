"""Validate original controlled fungus bloom and nested neutral wildlife outcomes."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ecology-outbreak.json'
NEUTRAL = 'player:0'
TARGET = bloom.BLOOM_TILE
COMMON_SCENES = ('fungus-warning', 'first-cover', 'first-story')
EXTRA_SCENES = ('second-cover', 'second-story')
STORIES = {'first-story': ('EVER SINCE THE INCIDENT', (20, 190, 277, 209)),
           'second-story': ('SUDDEN DARKNESS.', (76, 179, 219, 199))}
CLICKS = {'fungus-warning': (510, 431), 'first-cover': (510, 492), 'first-story': (314, 326),
          'second-cover': (510, 492), 'second-story': (314, 326)}
NATIVE_VISION = [[20, 60], [19, 61], [21, 61], [18, 62], [20, 62], [22, 62], [19, 63], [21, 63], [20, 64]]


def scenes(modifier):
    return COMMON_SCENES + (EXTRA_SCENES if modifier == 6 else ())


def without_terrain(state):
    world = deepcopy(state)
    world['ecology'].pop('terrain')
    return world


def comparison_world(state):
    world = without_terrain(state)
    world['ecology']['faction_counters']['player:1']['clean_minerals_modifier'] = 0
    world['players'] = [player for player in world['players'] if player['id'] != NEUTRAL]
    world['units'] = [unit for unit in world['units'] if unit['owner'] != NEUTRAL]
    world.pop('outbreak_trace', None)
    world.pop('ecology_event', None)
    return world


def check_terrain(state, phase, born):
    terrain = state['ecology']['terrain']
    if terrain['tile_count'] != 1600:
        raise ProtocolError('Original outbreak lost its complete map census')
    if phase in ('held', 'eco-entry'):
        if terrain['fungus_tiles'] or (phase == 'eco-entry' and terrain['changes_from_entry']):
            raise ProtocolError('Original outbreak entry world was already changed')
        return
    changes = terrain['changes_from_entry']
    if [change['before'][1:3] for change in changes] != (NATIVE_VISION if born else [TARGET]):
        raise ProtocolError('Original outbreak changed a different terrain or visibility location')
    for change in changes:
        before, after = change['before'], change['after']
        expected = before.copy()
        if born:
            expected[6] |= 1
        if before[1:3] == TARGET:
            expected[6] |= 2
            if phase != 'eco-input':
                expected[9] |= 32
            if born:
                expected[9] |= 2
        if after != expected:
            raise ProtocolError('Original outbreak map difference disagrees with the verified fungus, occupancy or neutral visibility')
    if terrain['fungus_tiles'] != ([] if phase == 'eco-input' else [TARGET]):
        raise ProtocolError('Original outbreak lost the single original bloom location')


def check_paint(state, phase):
    paint = state['ecology_presentation']
    elements = paint['elements']
    if phase in STORIES:
        roles = {'opening-words', 'story-text'}
        observed = 'story-text'
    elif phase.endswith('-cover'):
        roles = {'title', 'subtitle', 'book', 'date', 'ok'}
        observed = 'ok'
    elif phase == 'fungus-warning':
        roles = {'caption', 'message', 'illustration', 'ok'}
        observed = 'ok'
    else:
        roles = {'mission-year', 'terrain', 'tile-coordinates'}
        observed = None
    if (paint['space'], paint['size'], set(elements)) != (VIEWPORT_SPACE, [1024, 768], roles):
        raise ProtocolError('Original outbreak missed its declared painted view elements')
    if observed is not None:
        x, y = CLICKS[phase]
        x1, y1, x2, y2 = elements[observed]['bounds']
        if not (0 <= x1 <= x < x2 <= 1024 and 0 <= y1 <= y < y2 <= 768):
            raise ProtocolError('Original outbreak acknowledgment missed its measured control or story page')


def check_worlds(points, modifier):
    stages = scenes(modifier)
    phases = ['held', 'eco-entry', 'eco-input', *stages, 'eco-return', 'resolved']
    if ([point['id'] for point in points] != phases or [point['state']['turn'] for point in points] != [1] + [2] * (len(phases) - 1)):
        raise ProtocolError('Original native outbreak lost its ordered upkeep and interludes')
    worlds = {point['id']: point['state'] for point in points}
    for phase, state in worlds.items():
        born = phase in ('eco-return', 'resolved') and modifier == 6
        wildlife = [unit for unit in state['units'] if unit['owner'] == NEUTRAL]
        if ({player['id'] for player in state['players']} != bloom.ROSTER | ({NEUTRAL} if born else set())
                or set(state['research']) != bloom.ROSTER or {city['owner'] for city in state['bases']} != bloom.ROSTER
                or {unit['owner'] for unit in state['units'] if unit['owner'] != NEUTRAL} != bloom.ROSTER
                or len(state['units']) != (9 if born else 7) or len(state['bases']) != 7
                or state['ecology']['cities'][bloom.CITY]['facility_ids'] != [1]):
            raise ProtocolError('Original outbreak checkpoint lost a faction, unit, base or installed facility')
        if [(unit['native_slot'], unit['prototype_id'], unit['prototype'], unit['x'], unit['y'], unit['damage']) for unit in wildlife] != (
                [(7, 19, 'fungal-tower', *TARGET, 0), (8, 8, 'mind-worms', *TARGET, 0)] if born else []):
            raise ProtocolError('Original neutral force outcome changed its actual units or world location')
        check_terrain(state, phase, born)
        if phase in (*stages, 'resolved'):
            check_paint(state, phase)
    expected = without_terrain(worlds['eco-entry'])
    expected['ecology_event']['event_index'] += 1
    expected['ecology']['cities'][bloom.CITY]['damage'] = 200
    expected['ecology']['faction_counters']['player:1']['clean_minerals_modifier'] = modifier
    if expected != without_terrain(worlds['eco-input']):
        raise ProtocolError('Original outbreak fixture changed an undeclared native world field')
    return worlds


def check_events(worlds, events, modifier):
    order = ['enemy-turn'] * 7 + ['eco-entry', 'eco-input']
    if modifier == 6:
        order.extend(['wildlife-entry', 'wildlife-return'] * 2)
    order.append('eco-return')
    if ([event['kind'] for event in events] != order or [row['faction'] for row in events[:7]] != [2, 3, 4, 5, 6, 7, 0]
            or any((event['turn'], event['active'], event['base_count']) != (2, 1, 7) for event in events[7:])):
        raise ProtocolError('Original native outbreak took a different native event route')
    phases = ('eco-entry', 'eco-input', 'eco-return')
    values = ((0, 0, 0), (200, modifier, 0), (200, modifier + 1, 266))
    for phase, index, totals in zip(phases, (7, 8, len(events) - 1), values, strict=True):
        state, event = worlds[phase], events[index]
        if (state['ecology_event']['event_index'] != index
                or (event['damage'], event['clean_minerals_modifier'], event['ecology_accumulator']) != totals
                or any(event[key] != value for key, value in bloom.city_and_owner(state).items())):
            raise ProtocolError('Original outbreak counters or event anchor disagreed with the independent native world read')
    if modifier == 6:
        for slot, design, pair in ((7, 19, events[9:11]), (8, 8, events[11:13])):
            entering, returned = pair
            if (any((row['owner'], row['prototype_id'], row['x'], row['y']) != (0, design, *TARGET) for row in pair)
                    or (entering['unit_count'], returned['unit_count'], returned['slot'], returned['damage'], returned['morale'])
                    != (slot, slot + 1, slot, 0, 1)):
                raise ProtocolError('Original neutral creation arguments or live returned unit changed')


def normalize(points, fixture, events):
    modifier = fixture['clean_minerals_input']
    if (modifier not in (5, 6) or fixture['ecological_damage_input'] != 200 or fixture['visible_tile'] != TARGET):
        raise ProtocolError('Original outbreak does not support another clean-minerals or bloom fixture')
    worlds = check_worlds(points, modifier)
    check_events(worlds, events, modifier)
    return {'base': bloom.CITY, 'tile': TARGET, 'events': events}


def compare_cases(rows):
    control, positive = [{point['id']: point['state'] for point in row['output']['checkpoints']} for row in rows]
    for phase in ('held', 'eco-entry'):
        if control[phase] != positive[phase]:
            raise ProtocolError('Original outbreak pair diverged before its history fixture')
    for phase in ('eco-input', *COMMON_SCENES, 'eco-return', 'resolved'):
        if comparison_world(control[phase]) != comparison_world(positive[phase]):
            raise ProtocolError(f'Original outbreak changed another observed world field at {phase}')
