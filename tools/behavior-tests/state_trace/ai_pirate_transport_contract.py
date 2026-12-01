"""Validate the Pirates' original port and offshore transport actions."""

from copy import deepcopy
from pathlib import Path

from compare import read_json
from protocol import ProtocolError
from state_trace import ai_pirate_naval_contract as naval
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-pirate-transport.json'
DOCUMENT = SOURCE.parent / 'ai-pirate-transport-contract.md'
PROFILE = 'ai-pirate-transport-deployment-v1'
SCOUT, SHIP = 7, 8
SITES = {'port': [2, 76], 'offshore': [1, 75], 'seam': [39, 75],
         'second-port': [37, 75], 'gaia': [13, 53]}
DESIGN = {'name': 'transport-foil', 'chassis_id': 3, 'weapon_id': 19, 'armor_id': 0, 'reactor_id': 1,
          'cargo_capacity': 2, 'nominal_cost': 3, 'chassis_speed': 4, 'domain': 1}
PIRATE_BASES = [(6, 'Safe Haven', [2, 76]), (7, 'Port Svensgaard', [37, 75])]


def check_input(fixture):
    prefix, = read_json(naval.CASES)['cases']
    location = fixture['initial_foil_placement']
    expected = dict(prefix['input']['fixture'], kind='original-pirate-transport-coastal-deployment',
                    profile=PROFILE, initial_foil_placement=location)
    if fixture != expected or location not in (SITES['port'], SITES['offshore']):
        raise ProtocolError('Original Pirates transport requires the frozen build prefix and a declared placement')


def actor(slot, tile, order, spent, words):
    return {'slot': slot, 'owner': 7, 'design': 2 if slot == SCOUT else 3, 'tile': tile, 'damage': 0,
            'order': order, 'spent': spent, 'order_words': words}


def scout_actor(spent, second_word):
    return actor(SCOUT, SITES['port'], 2, spent, [2, second_word])


def check_fixture(built, prepared, offshore):
    expected = deepcopy(built)
    if offshore:
        foil = expected['units'][SHIP]
        foil['x'], foil['y'] = SITES['offshore']
        expected['transport_pair']['actors'][1]['tile'] = SITES['offshore']
        coast = expected['terrain']['sites']['offshore']
        if (coast[3] >> 5, coast[4], coast[9] & 3) != (2, 50, 0):
            raise ProtocolError('Original Pirates placement needs an empty shelf tile')
        coast[8] = 7
        coast[9] |= 2
    if prepared != expected:
        raise ProtocolError('Original Pirates deployment input changed an unrelated actor, order word or tile')


def check_presentation(state):
    phase = state['turn']
    paint = state['presentation']['paint']
    native = state['presentation']['native']
    labels = {
        'mission-year': (f'MISSION YEAR {2100 + phase}', [789, 729, 890 if phase == 4 else 889, 738]),
        'turn-complete': ('TURN COMPLETE', [839, 579, 957, 589]),
        'gaia-city': ("GAIA'S LANDING", [488, 324, 569, 335]),
        'gaia-governor': ('(GOV: FORMERS)', [489, 338, 569, 349]),
    }
    if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
            or native['camera'][:3] != [0, 13, 53] or native['battle_rectangles']
            or native['modal_state'] != 0 or native['hud_mode'] != 0
            or {key: (value['label'], value['bounds']) for key, value in paint['elements'].items()} != labels
            or any(value['measurement'] != 'glyph-pixels' for value in paint['elements'].values())):
        raise ProtocolError('Original Pirates transport map camera or measured HUD changed')


def check_world(state, phase, offshore):
    factions = {f'player:{slot}': name for slot, name in naval.FACTIONS.items()}
    pirate_bases = [(b['native_slot'], b['name'], [b['x'], b['y']]) for b in state['bases'] if b['owner'] == naval.PIRATES]
    if ({p['id']: p['faction'] for p in state['players']} != factions
            or set(state['research']) != set(factions) or set(state['diplomacy']['relationships']) != set(factions)
            or {unit['owner'] for unit in state['units']} != set(factions)
            or {base['owner'] for base in state['bases']} != set(factions)
            or len(state['units']) != 9 or len(state['bases']) != 8 or pirate_bases != PIRATE_BASES):
        raise ProtocolError('Original Pirates transport checkpoint lost the seven-faction world')
    if (state['turn'] != (5 if phase == 'settled' else 4)
            or state['naval_designs']['3'] != DESIGN or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original Pirates transport design, turn or map census disagrees')
    tile = SITES['port']
    if offshore and phase != 'built':
        tile = SITES['offshore' if phase == 'prepared' else 'second-port']
    target = SITES['second-port'] if offshore and phase == 'settled' else SITES['port']
    pair = state['transport_pair']['actors']
    if pair != [scout_actor(3, 71 if phase == 'settled' else 72), actor(SHIP, tile, 24, 9, target)]:
        raise ProtocolError('Original Pirates transport position, cargo order or movement account disagrees')
    for measured in pair:
        unit = state['units'][measured['slot']]
        if (unit['native_slot'], unit['owner'], unit['prototype_id'], [unit['x'], unit['y']], unit['home_native_slot'],
            unit['damage'], unit['order_code'], unit['movement_spent_thirds']) != (
                measured['slot'], naval.PIRATES, measured['design'], measured['tile'], 6, measured['damage'],
                measured['order'], measured['spent']):
            raise ProtocolError('Original Pirates transport native pair disagrees with the independent world census')
    site_rows = state['terrain']['sites']
    if (site_rows['port'][9] & 3 != 3
            or site_rows['offshore'][9] & 3 != (2 if offshore and phase == 'prepared' else 0)
            or site_rows['second-port'][9] & 3 != (3 if offshore and phase == 'settled' else 1)
            or any(site_rows[name][1:3] != xy for name, xy in SITES.items())
            or any((site_rows[name][3] >> 5, site_rows[name][4]) != (2, 50)
                   for name in ('port', 'offshore', 'seam', 'second-port'))):
        raise ProtocolError('Original Pirates ship position does not match its port or ocean shelf terrain')
    check_presentation(state)


def check_phase(events):
    turn_rows = [row for row in events if row['kind'] == 'enemy-turn']
    turns = [(row['faction'], row['active'], row['turn']) for row in turn_rows]
    if (turns != [(slot, slot, 4) for slot in range(2, 8)] + [(0, 0, 5)]
            or events[:6] != turn_rows[:6] or events[-1] != turn_rows[-1]
            or any((row['unit_count'], row['base_count']) != (9, 8) for row in events)
            or any((row['active'], row['turn']) != (7, 4) for row in events[6:-1])):
        raise ProtocolError('Original Pirates transport escaped the complete ordinary AI round')
    return events[6:-1]


def pair_at(event, foil, scout_spent):
    if event['actors'] != [scout_actor(scout_spent, 71), foil]:
        raise ProtocolError('Original Pirates action changed the actor, cargo state, order words or outcome')


def check_port(local):
    if [row['kind'] for row in local] != ['unit-action-entry', 'unit-action-return'] * 3:
        raise ProtocolError('Original Pirates port sequence lost an action, stationary state or cargo boundary')
    port = SITES['port']
    start = actor(SHIP, port, 24, 0, port)
    waiting = actor(SHIP, port, 0, 9, port)
    end = actor(SHIP, port, 24, 9, port)
    edges = [(SHIP, start, 0, None), (SHIP, waiting, 0, 1),
             (SCOUT, waiting, 0, None), (SCOUT, waiting, 3, 1),
             (SHIP, waiting, 3, None), (SHIP, end, 3, 1)]
    for row, (slot, foil, spent, result) in zip(local, edges, strict=True):
        if (row['slot'], row.get('result')) != (slot, result):
            raise ProtocolError('Original Pirates port action order or native return changed')
        pair_at(row, foil, spent)
    return []


def check_offshore(local):
    move = ['unit-action-entry'] + ['foil-position-write'] * 16 + ['unit-action-return']
    if [row['kind'] for row in local] != move * 2 + ['unit-action-entry', 'unit-action-return'] * 2:
        raise ProtocolError('Original Pirates offshore sequence lost an action, position write or cargo boundary')
    start = actor(SHIP, SITES['offshore'], 24, 0, SITES['port'])
    seam = actor(SHIP, SITES['seam'], 24, 3, SITES['second-port'])
    port = actor(SHIP, SITES['second-port'], 0, 9, SITES['second-port'])
    end = actor(SHIP, SITES['second-port'], 24, 9, SITES['second-port'])
    edges = [
        (0, SHIP, start, 0, None), (17, SHIP, seam, 0, 0),
        (18, SHIP, seam, 0, None), (35, SHIP, port, 0, 0),
        (36, SCOUT, port, 0, None), (37, SCOUT, port, 3, 1),
        (38, SHIP, port, 3, None), (39, SHIP, end, 3, 1),
    ]
    for index, slot, foil, spent, result in edges:
        row = local[index]
        if (row['slot'], row.get('result')) != (slot, result):
            raise ProtocolError('Original Pirates offshore action order or native return changed')
        pair_at(row, foil, spent)
    writes = [(index + 6, row['actors'][1]['tile'], row['actors'][1]['spent'])
              for index, row in enumerate(local) if row['kind'] == 'foil-position-write'
              and min(row['actors'][1]['tile']) >= 0]
    if writes != [(14, SITES['offshore'], 3), (22, SITES['seam'], 3),
                  (32, SITES['seam'], 6), (40, SITES['second-port'], 6)]:
        raise ProtocolError('Original Pirates offshore coordinate writes missed the wrapped route')
    for row in local:
        if row['kind'] == 'foil-position-write':
            foil = row['actors'][1]
            if (row['active_vehicle'] != SHIP or foil['spent'] not in (3, 6)
                    or foil != actor(SHIP, foil['tile'], 24, foil['spent'], SITES['second-port'])):
                raise ProtocolError('Original Pirates offshore write lost the original Foil or destination words')
            pair_at(row, foil, 0)
    return [{'event_index': index, 'tile': tile, 'movement_spent_thirds': spent}
            for index, tile, spent in writes]


def normalize(points, fixture, events):
    check_input(fixture)
    if [point['id'] for point in points] != ['built', 'prepared', 'settled']:
        raise ProtocolError('Original Pirates transport route omitted a checkpoint')
    offshore = fixture['initial_foil_placement'] == SITES['offshore']
    built, prepared, settled = (point['state'] for point in points)
    check_fixture(built, prepared, offshore)
    for point in points:
        check_world(point['state'], point['id'], offshore)
    local = check_phase(events)
    writes = check_offshore(local) if offshore else check_port(local)
    return {'foil_slot': SHIP, 'scout_slot': SCOUT, 'owner': naval.PIRATES, 'cargo_capacity': DESIGN['cargo_capacity'],
            'scout_boarding_word_writes': 0, 'scout_boarded_foil': False, 'complete_position_writes': writes,
            'events': events}
