"""Guard original Hive Scout withdrawal and its native tile transitions."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_cancel_pact_contract as cancel


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-pact-withdrawal.json'
DOCUMENT = SOURCE.parent / 'ai-hive-pact-withdrawal-contract.md'
CANCELLATION_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-cancel-pact.json'
UNEXPOSED_CASE = 'gaian-original-hive-pact-dissolve'
PROFILE = 'ai-hive-pact-withdrawal-v1'
HIVE_SLOT = 1
SUBJECT = 'unit:player:2:scout-patrol:1:3:0'
PLACEMENTS = {'origin': [1, 3], 'exposed': [18, 66]}
PHASES = [cancel.COMMON[0], 'exposed-scout-fixture', *cancel.COMMON[1:], *cancel.BRANCHES['dissolve']]
VEHICLE_PRESENT = 2


def projection(state):
    excluded = {'units', 'withdrawal_locations', 'pact_withdrawal'}
    return {key: value for key, value in cancel.projection(state).items() if key not in excluded}


def shared_knowledge(state):
    return {field: value for field, value in state['map_knowledge'].items() if field != 'other_tile_fields_sha256'}


def check_initial(state, unexposed):
    locations = state['withdrawal_locations']
    units = locations['units']
    if (state['turn'] != 1 or len(units) != 7 or len(state['bases']) != 7
            or [unit['slot'] for unit in units] != list(range(7))
            or {unit['owner_slot'] for unit in units} != set(range(1, 8))
            or {unit['id'] for unit in units} != {unit['id'] for unit in state['units']}
            or any(unit['visibility_mask'] != 0 for unit in units)
            or set(state['diplomacy']['relationships']) != cancel.prefix.bloom.ROSTER
            or {row['id'] for row in state['players']} != cancel.prefix.bloom.ROSTER):
        raise ProtocolError('Original Pact withdrawal lost the all-player starting unit or base census')
    hive = units[HIVE_SLOT]
    if (hive['id'], hive['owner_slot'], hive['prototype_id'], hive['position']) != (SUBJECT, 2, 2, PLACEMENTS['origin']):
        raise ProtocolError('Original Pact withdrawal has the wrong original Hive Scout slot')
    if (state['map_knowledge'] != unexposed['map_knowledge'] or projection(state) != projection(unexposed)
            or state['units'] != unexposed['units']):
        raise ProtocolError('Original Pact withdrawal altered the unexposed initial world')

    origin, target = [locations['tiles'][role] for role in ('origin', 'exposed')]
    if ((origin['x'], origin['y'], origin['address_offset_bytes']) != (1, 3, 2640)
            or (target['x'], target['y'], target['address_offset_bytes']) != (18, 66, 58476)
            or (origin['territory_owner_slot'], target['territory_owner_slot']) != (2, 1)
            or (origin['items'], target['items']) != (1052675, 4096)
            or (origin['visibility_mask'], target['visibility_mask']) != (6, 6)
            or (origin['occupant_slot'], target['occupant_slot']) != (2, 0)
            or locations['other_tile_count'] != 1598
            or locations['units'][HIVE_SLOT]['position'] != PLACEMENTS['origin']):
        raise ProtocolError('Original Pact withdrawal fixture starts outside the verified capital and vacant Gaian tile')


def expected_placement(initial, staged, vacated):
    expected = deepcopy(initial['withdrawal_locations'])
    units = deepcopy(initial['units'])
    origin, exposed = [expected['tiles'][role] for role in ('origin', 'exposed')]
    if staged:
        expected['units'][HIVE_SLOT]['position'] = PLACEMENTS['exposed']
        unit, = [row for row in units if row['id'] == SUBJECT]
        unit['x'], unit['y'] = PLACEMENTS['exposed']
        origin['items'] &= ~VEHICLE_PRESENT
        exposed['items'] |= VEHICLE_PRESENT
    if staged or vacated:
        exposed['occupant_slot'] = 2
    return units, expected


def normalize(points, fixture, unexposed):
    if (fixture['profile'] != PROFILE or fixture['contact_words'] != [8, 8] or fixture['placements'] != PLACEMENTS
            or [point['id'] for point in points] != PHASES or fixture['answer'] != 'dissolve'):
        raise ProtocolError('Original Pact withdrawal has an undeclared fixture or checkpoint sequence')
    initial = points[0]['state']
    check_initial(initial, unexposed['pact-further-business'])
    withdrawn = PHASES.index('operations-notice')
    digests = {}
    for index, point in enumerate(points):
        phase, state = point['id'], point['state']
        source_phase = 'pact-further-business' if phase == 'exposed-scout-fixture' else phase
        original = unexposed[source_phase]
        cancel.check_presentation(source_phase, state)
        if (state['diplomacy'] != original['diplomacy'] or state['pact_presentation'] != original['pact_presentation']
                or shared_knowledge(state) != shared_knowledge(initial) or projection(state) != projection(initial)
                or projection(state) != projection(original)):
            raise ProtocolError(f'Original Pact withdrawal changed unrelated diplomacy, visibility or world at {phase}')
        units, locations = expected_placement(initial, staged=0 < index < withdrawn, vacated=index >= withdrawn)
        if state['units'] != units or state['withdrawal_locations'] != locations:
            raise ProtocolError(f'Original Pact withdrawal unit or tile movement differed at {phase}')
        group = 'initial' if index == 0 else 'staged' if index < withdrawn else 'withdrawn'
        digest = state['map_knowledge']['other_tile_fields_sha256']
        if digests.setdefault(group, digest) != digest:
            raise ProtocolError(f'Original Pact withdrawal observed an unsettled full tile census at {phase}')

    if len(set(digests.values())) != 3:
        raise ProtocolError('Original Pact withdrawal map census did not reflect its remaining occupant nibble')
    return {'native_slot': HIVE_SLOT, 'position_before': PLACEMENTS['origin'],
            'declared_exposure': PLACEMENTS['exposed'], 'position_after': PLACEMENTS['origin'],
            'first_relocated_at': 'operations-notice', 'vacated_occupant_slot': 2,
            'vacated_vehicle_present_flag': False, 'scout_visibility_mask': 0}
