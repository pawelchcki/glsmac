"""Validate a measured change from nutrient to mineral Crawler upkeep."""

from copy import deepcopy
from pathlib import Path

from compare import read_json
from protocol import ProtocolError
from state_trace import ai_rival_mine_contract as original_mine
from state_trace import ai_supply_crawler_contract as prior


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-crawler-minerals.json'
DOCUMENT = SOURCE.parent / 'ai-crawler-minerals-contract.md'
PROFILE = 'ai-crawler-minerals-v1'
MINE = original_mine.MINE
TARGET = prior.PATH[-1]
MINERAL_SELECTOR = 1
RESOURCE_INPUT = {'turn': 3, 'tile': TARGET, 'before_items': 0x20108402, 'after_items': 0x00128412}
CHECKPOINTS = {'held': 1, 'prepared': 1, 'year-2': 2, 'year-3': 3, 'resource-prepared': 3, 'year-4': 4, 'year-5': 5}


def check_input(fixture):
    reference = [case['input']['fixture'] for case in read_json(prior.CASES)['cases']
                 if case['input']['fixture']['initial_home_slot'] == prior.BASE]
    expected, = reference
    if fixture != dict(expected, kind='original-home-crawler-on-declared-mineral-mine',
                       profile=PROFILE, resource_input=RESOURCE_INPUT):
        raise ProtocolError('Original mineral Crawler case lost its frozen source, home slot or terrain input')


def check_fixture(arrived, prepared):
    expected = deepcopy(arrived)
    tile = expected['terrain']['route_tiles'][-1]
    if tile[1:3] != TARGET or tile[9] != RESOURCE_INPUT['before_items']:
        raise ProtocolError('Original mineral Crawler fixture did not start at the verified nutrient tile')
    tile[9] = RESOURCE_INPUT['after_items']
    if prepared != expected:
        raise ProtocolError('Original mineral Crawler fixture changed unrelated terrain, units or resources')


def base_account(state):
    year = state['turn']
    data = state['hive_resources']
    city = state['bases'][prior.BASE]
    fields = ('mineral_intake', 'mineral_intake_2', 'mineral_surplus', 'minerals_stored',
              'nutrient_intake', 'nutrient_intake_2', 'nutrient_surplus', 'nutrients_stored')
    seen = tuple(data[key] for key in fields)
    last = 3 if year == 5 else 0
    if (seen != (3, 3 + last, 3 + last, 5 + (year - 1) * 3 + last, 5, 5, 3, (year - 1) * 3)
            or (data['x'], data['y'], data['owner'], data['mask'], data['population']) != (1, 3, 2, 3, 1)
            or (city['native_slot'], city['owner'], city['resources']['minerals'], city['resources']['nutrients'])
                != (prior.BASE, 'player:2', data['minerals_stored'], data['nutrients_stored'])):
        raise ProtocolError('Original mineral Crawler receiving base disagrees with the measured mineral and nutrient account')
    return dict(zip(fields, seen, strict=True))


def check_mine_world(state, year):
    units, bases = state['units'], state['bases']
    if ({row['id'] for row in state['players']} != prior.ROSTER or set(state['research']) != prior.ROSTER
            or {unit['owner'] for unit in units} != prior.ROSTER or {city['owner'] for city in bases} != prior.ROSTER
            or set(state['diplomacy']['relationships']) != prior.ROSTER or len(units) != 8 or len(bases) != 7
            or state['turn'] != year or state['design'] != prior.DESIGN or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original mineral Crawler lost its stock design or the seven-faction world')
    crawler = units[prior.CRAWLER]
    if ((crawler['native_slot'], crawler['owner'], crawler['prototype_id'], [crawler['x'], crawler['y']],
         crawler['order_code'], crawler['damage'], crawler['movement_spent_thirds'], crawler['home_native_slot'], crawler['home_base'])
        != (prior.CRAWLER, 'player:2', 5, TARGET, 3, 0, 3, prior.BASE, prior.HIVE_HOME)
        or state['crawler_order'] != {'order_words': TARGET, 'adjacent_order_bytes': [0, 0], 'work': 0}):
        raise ProtocolError('Original mineral Crawler changed its native position, convoy order or home')
    tiles = state['terrain']['route_tiles']
    if ([row[1:3] for row in tiles] != prior.PATH
            or (tiles[-1][3] >> 5, tiles[-1][4], tiles[-1][7], tiles[-1][8], tiles[-1][9])
                != (3, 64, 2, 2, RESOURCE_INPUT['after_items'])):
        raise ProtocolError('Original mineral Crawler moved away from its original land mine or resource')
    prior.check_presentation(state)


def selector_trace(events):
    original_shape = deepcopy(events)
    samples = []
    for index, row in enumerate(original_shape):
        if 'actor' in row:
            samples.append((index, row['actor'].pop('convoy_selector')))
    prior.check_events(original_shape, prior.BASE)
    first = next((i for i, value in samples if value == MINERAL_SELECTOR), None)
    if (first not in (38, 39, 40)
            or any(value != (MINERAL_SELECTOR if index >= first else 0) for index, value in samples)):
        raise ProtocolError('Original mineral Crawler did not select the verified mineral resource during the convoy action')
    return first


def normalize(points, fixture, events, mine):
    check_input(fixture)
    if [row['id'] for row in points] != list(CHECKPOINTS) or mine != MINE:
        raise ProtocolError('Original mineral Crawler route missed its checkpoints or native Mine definition')
    states = {row['id']: row['state'] for row in points}
    prior.check_fixture(states['held'], states['prepared'], prior.BASE)
    check_fixture(states['year-3'], states['resource-prepared'])
    resources = {}
    for name, state in states.items():
        year = CHECKPOINTS[name]
        if name in ('held', 'prepared', 'year-2', 'year-3'):
            prior.check_world(state, name, -1 if name == 'held' else prior.BASE)
        elif year >= 4:
            check_mine_world(state, year)
        if state['convoy_resource'] != {'selector': MINERAL_SELECTOR if year >= 4 else 0}:
            raise ProtocolError('Original mineral Crawler settled with a different native resource selector')
        resources[name] = base_account(state)
    first = selector_trace(events)
    return {'crawler_slot': prior.CRAWLER, 'home_slot': prior.BASE, 'resource_site': TARGET,
            'mine': mine, 'order_write_index': 39, 'first_mineral_selector_sample': first,
            'mineral_selector': MINERAL_SELECTOR, 'hive_resources': resources, 'events': events}
