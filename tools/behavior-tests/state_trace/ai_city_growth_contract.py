"""Validate the original University growth and worker assignment observation."""

from pathlib import Path
import struct

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-city-growth.json'
UNIVERSITY = 'player:3'
BASE_LOCATION = (12, 8)
RESOURCE_FIELDS = {
    'nutrients_stored': 60,
    'minerals_stored': 64,
    'nutrient_intake': 176,
    'mineral_intake': 180,
    'energy_intake': 184,
    'nutrient_intake_2': 192,
    'mineral_intake_2': 196,
    'energy_intake_2': 200,
    'nutrient_surplus': 208,
    'mineral_surplus': 212,
    'energy_surplus': 216,
    'nutrient_consumption': 240,
    'economy_total': 256,
    'psych_total': 260,
    'labs_total': 264,
}


def decode_base(raw):
    x, y = struct.unpack_from('<hh', raw)
    mask, specialists = struct.unpack_from('<Ii', raw, 120)
    fields = {name: struct.unpack_from('<i', raw, offset)[0] for name, offset in RESOURCE_FIELDS.items()}
    return dict(x=x, y=y, owner=raw[4], population=raw[6], mask=mask, specialists=specialists, **fields)


RESOURCES = ('nutrient', 'mineral', 'energy')
YIELD_CYCLE = ['yield-entry', 'mask-prepare', 'mask-commit', 'yield-return']
EVENT_FIELDS = {
    'yield-entry': {'source'}, 'yield-return': {'source'}, 'mask-prepare': set(), 'mask-commit': set(),
    'growth-entry': set(), 'population-write': set(), 'growth-return': set(),
    'tile-yield': {'resource', 'tile_x', 'tile_y', 'amount'},
}
BASE_FIELDS = set(RESOURCE_FIELDS) | {'x', 'y', 'owner', 'population', 'mask', 'specialists'}
PROJECTION = ('population', 'mask', 'specialists', 'nutrients_stored', 'nutrient_intake', 'mineral_intake',
              'energy_intake', 'nutrient_consumption', 'nutrient_surplus')
EXPECTED_ORDER = (
    YIELD_CYCLE * 2 + ['growth-entry', 'population-write', 'yield-entry', 'mask-prepare']
    + ['tile-yield'] * 3 + ['mask-commit', 'yield-return', 'growth-return'] + YIELD_CYCLE * 2
)


def validate_rows(rows):
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original University city growth event')
        extras = EVENT_FIELDS.get(row['kind'])
        if (extras is None or set(row) != {'kind', 'turn', 'base'} | extras or row['turn'] != 8
                or not isinstance(row['base'], dict) or set(row['base']) != BASE_FIELDS
                or any(type(value) is not int for value in row['base'].values())
                or (row['base']['owner'], row['base']['x'], row['base']['y']) != (3, *BASE_LOCATION)
                or any(type(value) is not int for key, value in row.items() if key not in {'kind', 'source', 'base'})):
            raise ProtocolError('Original University growth event did not match its verified city or native fields')
    if [row['kind'] for row in rows] != EXPECTED_ORDER:
        raise ProtocolError('Original University growth chronology changed or omitted the selected tile accumulation')
    callers = [row['source'] for row in rows if row['kind'] == 'yield-entry']
    expected = ['base-upkeep-before-growth', 'base-compute', 'growth-recalculation', 'base-upkeep-after-growth', 'base-compute']
    if callers != expected or [row['source'] for row in rows if row['kind'] == 'yield-return'] != expected:
        raise ProtocolError('Original University yield recalculation callers did not match their return edges')


def project(base):
    return tuple(base[field] for field in PROJECTION)


def validate_growth(rows, prior, settled):
    initial, final = prior['base'], settled['base']
    growth_entry, pop_store = rows[8:10]
    yield_entry, prepared = rows[10:12]
    tiles = rows[12:15]
    mask_store, yield_return, growth_return = rows[15:18]
    if project(growth_entry['base']) != project(initial) or project(growth_return['base']) != project(final):
        raise ProtocolError('Original University growth did not match its independent settled population and resource state')
    if ((initial['population'], final['population'], initial['mask'], final['mask']) != (1, 2, 3, 7)
            or any(row['base']['specialists'] != 0 for row in rows)
            or (pop_store['base']['population'], pop_store['base']['mask']) != (2, 3)
            or (yield_entry['base']['population'], prepared['base']['mask'], mask_store['base']['mask']) != (2, 3, 7)
            or yield_return['base']['nutrient_intake'] != final['nutrient_intake']):
        raise ProtocolError('Original University growth did not add a worker through the verified mask store')
    if ((final['nutrient_consumption'] - initial['nutrient_consumption'], initial['nutrients_stored'], final['nutrients_stored'])
            != (2, 21, 4) or any(base['nutrient_surplus'] != base['nutrient_intake_2'] - base['nutrient_consumption']
                               for base in (initial, final))):
        raise ProtocolError('Original University growth and settled nutrient accounting diverged')
    old_tiles, new_tiles = prior['worked_tiles'], settled['worked_tiles']
    if ([(row['bit'], row['x'], row['y']) for row in old_tiles] != [(0, 12, 8), (1, 13, 7)]
            or new_tiles[:2] != old_tiles or len(new_tiles) != 3):
        raise ProtocolError('Original University worker masks did not map to the retained tiles')
    tile = new_tiles[2]
    increments = [final[f'{resource}_intake'] - initial[f'{resource}_intake'] for resource in RESOURCES]
    if ((tile['bit'], tile['x'], tile['y']) != (2, 14, 8)
            or [(row['resource'], row['tile_x'], row['tile_y']) for row in tiles] != [(index, 14, 8) for index in range(3)]
            or [row['amount'] for row in tiles] != increments):
        raise ProtocolError('Original University selected tile returns disagreed with the native intake change')
    return dict(tile=tile, **dict(zip(RESOURCES, increments, strict=True)))


def normalize_events(rows, before, after):
    if (before['turn'], after['turn']) != (8, 9):
        raise ProtocolError('Original University city growth endpoints escaped their declared advance')
    validate_rows(rows)
    prior, settled = (state['university_city_work'] for state in (before, after))
    contribution = validate_growth(rows, prior, settled)
    id_before, id_after = [next(base['id'] for base in state['bases'] if base['owner'] == UNIVERSITY)
                           for state in (before, after)]
    if id_before != id_after:
        raise ProtocolError('Original University growth lost its persistent base identity')
    events = []
    for row in rows:
        event = {key: row[key] for key in ('kind', 'turn')}
        event['city'] = {field: value for field, value in row['base'].items() if field not in {'x', 'y', 'owner'}}
        if 'source' in row:
            event['source'] = row['source']
        if 'resource' in row:
            event.update(resource=RESOURCES[row['resource']], tile=[row['tile_x'], row['tile_y']], amount=row['amount'])
        events.append(event)
    return {'owner': UNIVERSITY, 'base': id_before, 'new_worker_contribution': contribution, 'events': events}
