"""Validate original Pirates transport, cargo release and Scout movement."""

from copy import deepcopy
from pathlib import Path

from compare import read_json
from protocol import ProtocolError
from state_trace import ai_pirate_transport_contract as prior


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-pirate-boarded.json'
DOCUMENT = SOURCE.parent / 'ai-pirate-boarded-contract.md'
PROFILE = 'ai-pirate-boarded-scout-v1'
SCOUT, SHIP, SITES = prior.SCOUT, prior.SHIP, prior.SITES
CARGO = {'scout_slot': SCOUT, 'foil_slot': SHIP, 'order': 1, 'link': SHIP}
CARGO_SITES = {'release-water': [2, 74], 'scout-land': [3, 73]}
WATER, LAND = CARGO_SITES.values()


def check_input(fixture):
    cases = read_json(prior.CASES)['cases']
    matches = [row['input']['fixture'] for row in cases
               if row['input']['fixture']['initial_foil_placement'] == fixture['initial_foil_placement']]
    if len(matches) != 1 or fixture != dict(matches[0], kind='original-pirate-boarded-scout',
                                            profile=PROFILE, initial_cargo=CARGO):
        raise ProtocolError('Original Pirates cargo fixture differs from the verified build prefix and declared boarded Scout')


def check_fixture(built, prepared, offshore):
    expected = deepcopy(built)
    if offshore:
        ready = deepcopy(prepared)
        scout = built['units'][SCOUT]
        ready['units'][SCOUT] = scout
        ready['transport_pair']['actors'][0] = built['transport_pair']['actors'][0]
        ready['terrain']['sites']['port'] = built['terrain']['sites']['port']
        prior.check_fixture(built, ready, offshore=True)
        expected = deepcopy(ready)
        expected['terrain']['sites']['port'][9] &= ~2
    tile = SITES['offshore' if offshore else 'port']
    expected['units'][SCOUT].update(x=tile[0], y=tile[1], order_code=1)
    expected['transport_pair']['actors'][0].update(tile=tile, order=1, order_words=[SHIP, 72])
    if prepared != expected:
        raise ProtocolError('Original Pirates cargo fixture changed unrelated actor, order or terrain fields')


def scout(tile, order, spent, words):
    return prior.actor(SCOUT, tile, order, spent, words)


def foil(tile, order, spent, words):
    return prior.actor(SHIP, tile, order, spent, words)


def check_world(state, phase, offshore):
    canon = {f'player:{slot}': faction for slot, faction in prior.naval.FACTIONS.items()}
    if ({p['id']: p['faction'] for p in state['players']} != canon
            or set(state['research']) != set(canon) or set(state['diplomacy']['relationships']) != set(canon)
            or {u['owner'] for u in state['units']} != set(canon) or {b['owner'] for b in state['bases']} != set(canon)
            or len(state['units']) != 9 or len(state['bases']) != 8
            or [(b['native_slot'], b['name'], [b['x'], b['y']]) for b in state['bases']
                if b['owner'] == prior.naval.PIRATES] != prior.PIRATE_BASES
            or state['naval_designs']['3'] != prior.DESIGN or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original Pirates cargo checkpoint lost the original design or seven-faction world')
    if state['turn'] != (5 if phase == 'settled' else 4):
        raise ProtocolError('Original Pirates cargo checkpoint is in the wrong mission year')
    original_port = SITES['port']
    tile = SITES['offshore'] if offshore and phase == 'prepared' else original_port
    if phase == 'prepared':
        pair = [scout(tile, 1, 3, [SHIP, 72]), foil(tile, 24, 9, original_port)]
    elif offshore:
        pair = [scout(LAND, 24, 3, [2, 70]), foil(WATER, 24, 9, SITES['second-port'])]
    else:
        pair = [scout(original_port, 2, 3, [SHIP, 71]), foil(original_port, 24, 9, original_port)]
    if state['transport_pair']['actors'] != pair:
        raise ProtocolError('Original Pirates cargo readback changed expected position, order or link')
    for actor in pair:
        unit = state['units'][actor['slot']]
        got = (unit['native_slot'], unit['owner'], unit['prototype_id'], [unit['x'], unit['y']],
               unit['order_code'], unit['movement_spent_thirds'], unit['damage'], unit['home_native_slot'])
        needed = (actor['slot'], prior.naval.PIRATES, actor['design'], actor['tile'], actor['order'], actor['spent'],
                  actor['damage'], 6)
        if got != needed:
            raise ProtocolError('Original Pirates cargo actors disagree with the independent world census')
    prior.check_presentation(state)


def check_ground(built, prepared, settled, offshore):
    for phase, state in zip(('built', 'prepared', 'settled'), (built, prepared, settled), strict=True):
        water, land = (state['cargo_sites'][name] for name in CARGO_SITES)
        occupied = 2 if offshore and phase == 'settled' else 0
        if ((water[1:3], water[3] >> 5, water[4], water[9] & 3) != (WATER, 2, 50, occupied)
                or (land[1:3], land[3] >> 5, land[4], land[9] & 3) != (LAND, 3, 66, occupied)
                or (occupied and (water[8], land[8]) != (7, 7))):
            raise ProtocolError('Original Pirates cargo site changed the expected sea-to-land occupancy or terrain')


def check_edges(events, expected):
    for index, slot, passenger, transport, result in expected:
        event = events[index]
        if (event['kind'], event['slot'], event['actors'], event.get('result')) != (
                'unit-action-entry' if result is None else 'unit-action-return', slot, [passenger, transport], result):
            raise ProtocolError('Original Pirates cargo action changed the observed actor, release ordering or position')


def check_port(events):
    port = SITES['port']
    initial = foil(port, 24, 0, port)
    waiting = foil(port, 2, 9, port)
    end = foil(port, 24, 9, port)
    boarded = scout(port, 1, 0, [SHIP, 71])
    released = scout(port, 0, 0, [SHIP, 71])
    acted = scout(port, 2, 3, [SHIP, 71])
    if [row['kind'] for row in events[6:-1]] != ['unit-action-entry', 'unit-action-return'] * 3:
        raise ProtocolError('Original Pirates port cargo case changed its stationary sequence')
    check_edges(events, [
        (6, SHIP, boarded, initial, None), (7, SHIP, released, waiting, 1),
        (8, SCOUT, released, waiting, None), (9, SCOUT, acted, waiting, 1),
        (10, SHIP, acted, waiting, None), (11, SHIP, acted, end, 1),
    ])
    return {'carried': None, 'release': {'entry': 6, 'return': 7, 'tile': port, 'link_word': SHIP},
            'scout_arrival': {'entry': 8, 'return': 9, 'tile': port}, 'scout_link_write_indices': []}


def check_offshore(events):
    start = SITES['offshore']
    old_target = SITES['port']
    new_target = SITES['second-port']
    move = ['foil-position-write'] * 8
    word = 'scout-order-word-write'
    rest = ['unit-action-return', 'unit-action-entry']
    kinds = ['unit-action-entry'] + move + [word] * 2 + move + rest * 2 + [word] * 2 + rest + ['unit-action-return']
    if [row['kind'] for row in events[6:-1]] != kinds:
        raise ProtocolError('Original Pirates offshore cargo case changed its movement, link writes or action edges')
    carried = scout(WATER, 1, 0, [SHIP, 0])
    reached_water = foil(WATER, 0, 3, WATER)
    released = scout(WATER, 0, 0, [SHIP, 0])
    waiting = foil(WATER, 2, 9, WATER)
    landed = scout(LAND, 24, 3, [2, 70])
    check_edges(events, [
        (6, SHIP, scout(start, 1, 0, [SHIP, 71]), foil(start, 24, 0, old_target), None),
        (25, SHIP, carried, reached_water, 0), (26, SHIP, carried, reached_water, None),
        (27, SHIP, released, waiting, 1), (28, SCOUT, released, waiting, None),
        (31, SCOUT, landed, waiting, 0), (32, SHIP, landed, waiting, None),
        (33, SHIP, landed, foil(WATER, 24, 9, new_target), 1),
    ])
    stable = [(index, row['actors'][1]['tile']) for index, row in enumerate(events)
              if row['kind'] == 'foil-position-write' and min(row['actors'][1]['tile']) >= 0]
    if stable != [(14, start), (24, WATER)]:
        raise ProtocolError('Original Pirates Foil completed a different water movement')
    for event in events[7:25]:
        carrier = event['actors'][1]
        if event['active_vehicle'] != SHIP or carrier != foil(carrier['tile'], 88, 3, WATER):
            raise ProtocolError('Original Pirates cargo movement did not keep its identified Foil and immediate water destination')
    indices = [15, 16, 29, 30]
    states = [(events[i]['active_vehicle'], events[i]['actors'][0]) for i in indices]
    if states != [(SHIP, scout(start, 1, 0, [-1, 71])), (SHIP, scout(start, 1, 0, [SHIP, 0])),
                  (SCOUT, scout(WATER, 24, 0, [2, 0])), (SCOUT, scout(WATER, 24, 0, [2, 74]))]:
        raise ProtocolError('Original Pirates cargo link writes missed restoration or the Scout’s landward action')
    return {'carried': {'entry': 6, 'return': 25, 'from': start, 'to': WATER, 'link_word': SHIP},
            'release': {'entry': 26, 'return': 27, 'tile': WATER, 'link_word': SHIP},
            'scout_arrival': {'entry': 28, 'return': 31, 'tile': LAND}, 'scout_link_write_indices': indices}


def normalize(points, fixture, events):
    check_input(fixture)
    if [p['id'] for p in points] != ['built', 'prepared', 'settled']:
        raise ProtocolError('Original Pirates cargo route lost a declared checkpoint')
    offshore = fixture['initial_foil_placement'] == SITES['offshore']
    built, prepared, settled = (p['state'] for p in points)
    prior.check_world(built, 'built', offshore=False)
    check_fixture(built, prepared, offshore)
    check_world(prepared, 'prepared', offshore)
    check_world(settled, 'settled', offshore)
    check_ground(built, prepared, settled, offshore)
    prior.check_phase(events)
    outcome = check_offshore(events) if offshore else check_port(events)
    return dict(outcome, scout_slot=SCOUT, foil_slot=SHIP, capacity=prior.DESIGN['cargo_capacity'], events=events)
