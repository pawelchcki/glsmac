"""Validate original MY2102 mineral damage intermediates and settled display."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_bloom_contract as bloom
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases' / 'ecology-compute.json'
PROFILE = 'ecology-compute-v1'
GAIANS, CITY = 'player:1', 'base:player:1:19:67:0'
FARM_BITS = [0, 1, 5, 9, 13, 17]
FARM_ITEMS, BOREHOLE_ITEMS = 0x20008400, 0x01020400
TERRAIN_BITS = FARM_ITEMS | BOREHOLE_ITEMS
RAINY_CLIMATE = 113
COMMON_FACILITIES = [1, 6, 11, 22]
PRESERVE = 31
POINTS = ['stock-city', 'prepared', 'settled-2102', 'city-eco-damage']
SOURCES = ['upkeep-initial', 'base-recompute', 'upkeep-later', 'worker-recalculation']


def installed(fixture):
    return COMMON_FACILITIES + ([PRESERVE] if fixture['centauri_preserve_installed'] else [])


def state_checks(points, fixture):
    if ([point['id'] for point in points] != POINTS
            or [point['state']['turn'] for point in points] != [1, 1, 2, 2]):
        raise ProtocolError('Original Eco Damage calculation missed its bounded MY2102 turn')
    states = [point['state'] for point in points]
    for index, state in enumerate(states):
        ecology = state['ecology']
        if ({p['id'] for p in state['players']} != bloom.ROSTER or set(state['research']) != bloom.ROSTER
                or {row['owner'] for row in state['bases']} != bloom.ROSTER
                or {row['owner'] for row in state['units']} != bloom.ROSTER
                or len(state['bases']) != 7 or len(state['units']) != (7 if index < 2 else 8)
                or set(ecology['treasuries']) != bloom.ROSTER or set(ecology['faction_counters']) != bloom.ROSTER
                or set(ecology['cities']) != {base['id'] for base in state['bases']}):
            raise ProtocolError('Original Eco Damage case lost its all-player census')
        summary = ecology['cities'][CITY]
        expected_facilities = installed(fixture) if index else [1]
        counters = ecology['faction_counters'][GAIANS]
        if (summary != {'facility_ids': expected_facilities, 'damage': 0}
                or counters != {'clean_minerals_modifier': 0, 'ecology_accumulator': 0}
                or ecology['terrain']['fungus_tiles'] or ecology['terrain']['tile_count'] != 1600
                or state['research'][GAIANS] != {'owned_tech_ids': [6], 'target_id': -1, 'accumulated': 0}):
            raise ProtocolError('Original settled clean-minerals, damage, technology or installed facility context changed')
        city = state['mineral_ecology_city']
        resource = city['resources']
        if (city['base'] != CITY or (resource['x'], resource['y'], resource['owner']) != (19, 67, 1)
                or resource['population'] != (6 if index else 1)
                or [row['bit'] for row in city['tiles']] != list(range(21))
                or [row['worked'] for row in city['tiles']] != [bool(resource['mask'] & (1 << i)) for i in range(21)]):
            raise ProtocolError('Original city resource intake or worker positions do not match the observed city')
        if index:
            farms = [row['bit'] for row in city['tiles'] if row['items'] & FARM_ITEMS == FARM_ITEMS]
            boreholes = [row['bit'] for row in city['tiles'] if row['items'] & BOREHOLE_ITEMS == BOREHOLE_ITEMS]
            if (farms != FARM_BITS or boreholes != [i for i in range(21) if i not in FARM_BITS]
                    or any(row['climate'] != RAINY_CLIMATE for row in city['tiles'] if row['bit'] in FARM_BITS)):
                raise ProtocolError('Original mineral-production terrain did not read back through the actual city radius')
    return states


def native_checks(events, fixture, settled):
    expected = [
        (kind, source)
        for source in SOURCES for kind in ('minerals-entry', 'mineral-damage-write', 'minerals-return')
    ] + [('ecology-entry', None), ('ecology-return', None)]
    if [(event['kind'], event.get('source')) for event in events] != expected:
        raise ProtocolError('Original mineral computation is missing its chronological native calls and writes')
    for row in events:
        if ((row['turn'], row['owner'], row['tile'], row['population'], row['facilities'])
                != (2, 1, [19, 67], 6, installed(fixture))
                or (row['tech_ranking'], row['transcendent_thoughts'], row['clean_minerals_modifier'],
                    row['ecology_accumulator']) != (0, 0, 0, 0)):
            raise ProtocolError('Original damage observation changed its city, facilities or final scaling context')
    mitigation = fixture['centauri_preserve_installed']
    pressured = [14, 14, 14, 20] if mitigation else [27, 27, 27, 39]
    for index, value in enumerate(pressured):
        entry, store, returned = events[3 * index:3 * index + 3]
        worked, raw, adjusted, initial = (575, 25, 37, 148) if index == 3 else (559, 17, 25, 147)
        if ([row['worked_mask'] for row in (entry, store, returned)] != [worked] * 3
                or [row['mineral_intake'] for row in (entry, store, returned)] != [raw] * 3
                or [row['adjusted_mineral_intake'] for row in (entry, store, returned)] != [raw, adjusted, adjusted]
                or [row['damage'] for row in (entry, store, returned)] != [initial, value, 0]):
            raise ProtocolError('Original intermediate mitigation diverged from verified mineral intake and final damage')
    city = settled['mineral_ecology_city']['resources']
    for event in events[-2:]:
        if ([event[k] for k in ('worked_mask', 'mineral_intake', 'adjusted_mineral_intake', 'mineral_surplus', 'damage')]
                != [city['mask'], city['mineral_intake'], city['mineral_intake_2'], city['mineral_surplus'], 0]):
            raise ProtocolError('Original response did not consume the actual calculated settled Eco Damage')
    return pressured


def normalize(points, fixture, events):
    if (fixture['population'] != 6 or fixture['farm_bits'] != FARM_BITS or fixture['common_facilities'] != COMMON_FACILITIES
            or type(fixture['centauri_preserve_installed']) is not bool):
        raise ProtocolError('Original Eco Damage route changed its declared worked-terrain inputs')
    states = state_checks(points, fixture)
    pressure = native_checks(events, fixture, states[2])
    paint = states[-1]['ecology_presentation']
    elements = paint['elements']
    if ((paint['space'], paint['size'], set(elements)) != (VIEWPORT_SPACE, [1024, 768],
            {'city-name', 'damage-caption', 'damage-value', 'mineral-caption'})
            or elements['damage-caption']['label'] != 'ECO-DAMAGE:' or elements['damage-value']['label'] != '0'
            or elements['mineral-caption']['label'] != 'MINERALS' or elements['city-name']['label'] != "GAIA'S LANDING"):
        raise ProtocolError('Original city has lost its visible Eco-Damage readout')
    return {'city': CITY, 'intermediate_damage': pressure, 'settled_damage': 0, 'events': events}


def comparison_world(state, settled):
    state = deepcopy(state)
    state.pop('ecology_computation_trace', None)
    state['ecology']['cities'][CITY]['facility_ids'] = COMMON_FACILITIES
    if settled:
        state['ecology']['treasuries'][GAIANS] = {}
    return state


def compare_cases(rows):
    first, second = [row['output']['checkpoints'] for row in rows]
    for index, (control, preserve) in enumerate(zip(first, second, strict=True)):
        plain, mitigated = control['state'], preserve['state']
        if comparison_world(plain, index >= 2) != comparison_world(mitigated, index >= 2):
            raise ProtocolError(f"Original paired mitigation worlds mismatch at {control['id']}")
        if index >= 2:
            funds = [state['ecology']['treasuries'][GAIANS] for state in (plain, mitigated)]
            if funds != [{'credits': 9, 'facility_maintenance': 6}, {'credits': 7, 'facility_maintenance': 8}]:
                raise ProtocolError('Original Preserve maintenance and settled treasury differ from the bounded pair')
