"""Validate original Sea Escape Pod movement, sea-base creation, and removal."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_pirate_naval_contract as naval, ai_rival_movement_contract as movement


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-pirate-sea-founding.json'
OWNER = 'player:7'
POD = 21
GUNSHIP = 22
ROUTE = ((2, 76), (1, 75), (39, 75), (37, 75))
SLOT = 6
NEW_BASE = 7
FINAL_ORDER = ('unit-action-entry', 'colony-build-entry', 'base-create-entry', 'base-create-return',
               'vehicle-remove-entry', 'vehicle-remove-return', 'colony-build-return', 'unit-action-return')
IDENTITY = {'owner', 'x', 'y'}
VEHICLE = IDENTITY | {'slot', 'prototype_id', 'home_native_slot', 'spent', 'order'}
COMMON = {'kind', 'turn', 'active', 'base_count', 'unit_count'}
EVENT_FIELDS = {'unit-action-entry': VEHICLE, 'unit-action-return': VEHICLE | {'result'},
                'position-write': VEHICLE | {'write'}, 'colony-build-entry': VEHICLE, 'colony-build-return': {'result'},
                'base-create-entry': IDENTITY, 'base-create-return': IDENTITY | {'base_slot'},
                'vehicle-remove-entry': VEHICLE, 'vehicle-remove-return': VEHICLE}


def pick_pod(units):
    matches = [unit for unit in units if (unit['owner'], unit['prototype_id']) == (7, POD)]
    if len(matches) != 1 or matches[0]['runtime_id'] != SLOT:
        raise ProtocolError('Original sea founding fixture lacks one verified Sea Escape Pod')
    return matches[0]


def verify_checkpoints(before, after):
    roster = {f'player:{slot}': faction for slot, faction in naval.FACTIONS.items()}
    for world in (before, after):
        if ({p['id']: p['faction'] for p in world['players']} != roster or set(world['research']) != set(roster)
                or world['map'] != {'width': 40, 'height': 80}
                or [p['id'] for p in world['players'] if p['is_human']] != ['player:1']):
            raise ProtocolError('Original sea founding lost its full declared seven-faction world')
    starts = {(u['native_slot'], u['owner'], u['prototype_id']) for u in before['units']}
    ends = {(u['native_slot'], u['owner'], u['prototype_id']) for u in after['units']}
    if ((before['turn'], after['turn'], len(starts), len(ends)) != (1, 2, 8, 7)
            or starts - ends != {(6, OWNER, POD), (7, OWNER, GUNSHIP)} or ends - starts != {(6, OWNER, GUNSHIP)}):
        raise ProtocolError('Original sea founding lost the exact Pod consumption and Gunship compaction')
    old = {(base['native_slot'], base['id']) for base in before['bases']}
    new = {(base['native_slot'], base['id']) for base in after['bases']}
    if len(old) != 7 or len(new) != 8 or not old <= new or new - old != {(7, 'base:player:7:37:75:0')}:
        raise ProtocolError('Original sea founding changed city identities beyond its one appended base')
    base = next(base for base in after['bases'] if base['native_slot'] == NEW_BASE)
    if (base['owner'], base['x'], base['y'], base['name'], base['population']) != (OWNER, *ROUTE[-1], 'Port Svensgaard', 1):
        raise ProtocolError('Original sea founding did not retain the exact new stable coastal base')
    pod = next(unit for unit in before['units'] if unit['native_slot'] == SLOT)
    if (pod['x'], pod['y'], pod['order_code'], pod['movement_spent_thirds']) != (*ROUTE[0], 0, 0):
        raise ProtocolError('Original sea founding lost its opening port placement')
    return base, naval.ship(after, GUNSHIP)


def validate_rows(rows):
    expected = list(movement.ACTION_ORDER) * 3 + list(FINAL_ORDER)
    if any(type(row) is not dict for row in rows) or [row.get('kind') for row in rows] != expected:
        raise ProtocolError('Original sea founding route or call chronology changed')
    for row in rows:
        extras = EVENT_FIELDS[row['kind']]
        if (set(row) != COMMON | extras or (row['turn'], row['active']) != (1, 7)
                or any(type(value) is not int for key, value in row.items() if key not in ('kind', 'write'))
                or ('owner' in row and row['owner'] != 7)):
            raise ProtocolError('Original sea founding event escaped owned native turn or observed fields')
        if VEHICLE <= extras:
            removed = (row['base_count'], row['unit_count']) == (8, 7)
            expected_prototype = GUNSHIP if removed else POD
            if (row['slot'], row['prototype_id'], row['home_native_slot']) != (SLOT, expected_prototype, -1):
                raise ProtocolError('Original sea founding event confused the removed Pod and compacted Gunship')


def validate_lifecycle(final, gunship):
    entered, building, creating, created, removing, removed, built, returned = final
    if [(row['base_count'], row['unit_count']) for row in final] != [(7, 8)] * 3 + [(8, 8)] * 2 + [(8, 7)] * 3:
        raise ProtocolError('Original sea founding did not create the base before removing its Pod')
    for row in (entered, building, removing):
        if movement.unit_state(row) != (*ROUTE[-1], 0, 9):
            raise ProtocolError('Original colony order did not come from the Pod that reached its sea target')
    if (any((r['x'], r['y']) != ROUTE[-1] for r in (creating, created)) or created['base_slot'] != NEW_BASE
            or (built['result'], returned['result']) != (NEW_BASE, 1)):
        raise ProtocolError('Original sea founding changed its appended result or owned ocean site')
    if (movement.unit_state(removed) != movement.settled_unit_state(gunship)
            or movement.unit_state(returned) != movement.settled_unit_state(gunship)):
        raise ProtocolError('Original sea founding compaction disagreed with the independent Gunship census')


def normalize(rows, before, after, before_tiles, after_tiles):
    base, gunship = verify_checkpoints(before, after)
    validate_rows(rows)
    sailing = rows[:-len(FINAL_ORDER)]
    if any((row['base_count'], row['unit_count']) != (7, 8) for row in sailing):
        raise ProtocolError('Original Sea Escape Pod route changed entity counts before founding')
    stride = len(movement.ACTION_ORDER)
    previous = (*ROUTE[0], 0, 0)
    for index in range(3):
        action = sailing[index * stride:(index + 1) * stride]
        previous = movement.validate_action(action, previous, before['map'])
        expected = (*ROUTE[index + 1], 0 if index == 2 else 24, 3 * (index + 1))
        if previous != expected or action[-1]['result'] != 0:
            raise ProtocolError('Original Sea Escape Pod action missed the observed full shelf route')
    validate_lifecycle(rows[-len(FINAL_ORDER):], gunship)
    route = [after_tiles[xy] for xy in ROUTE]
    for source in (before_tiles, after_tiles):
        if any((source[xy]['altitude'], source[xy]['contour'], source[xy]['region']) != (2, 50, 65) for xy in ROUTE):
            raise ProtocolError('Original Sea Escape Pod route did not stay on one verified ocean shelf region')
    site_before, site_after = before_tiles[ROUTE[-1]], after_tiles[ROUTE[-1]]
    if (site_before['base_present'] or not site_after['base_present'] or site_after['unit_present']
            or site_after['territory_owner'] != 7):
        raise ProtocolError('Original founding tile did not become a settled ocean base')
    return {'owner': OWNER, 'consumed_design': POD, 'consumed_native_slot': SLOT, 'base': base['id'],
            'compacted_unit': {'prototype_id': GUNSHIP, 'previous_slot': 7, 'new_slot': SLOT},
            'shelf_route': route, 'site_before': site_before, 'site_after': site_after, 'events': rows}
