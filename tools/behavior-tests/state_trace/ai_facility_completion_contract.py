"""Validate the declared input, original facility installation, and next project."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_facility_production_contract as previous


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-facility-completion.json'
ENERGY = 'energy_credits'
INTAKE_FIELDS = ('nutrient_intake', 'mineral_intake', 'energy_intake')
PROJECTS = {-3: 'recycling-tanks', 0: 'colony-pod'}
EVENT_ORDER = ('production-entry', 'facility-cost-check', 'facility-mineral-debit', 'facility-install',
               *previous.QUEUES, 'production-return')
EXTRAS = {**previous.EXTRAS, 'facility-cost-check': {'required_minerals'}, 'facility-install': {'mask'}}
ROSTER = {f'player:{slot}' for slot in range(1, 8)}


def settled_facility(state):
    city = previous.university_city(state)
    facility = state['university_facility']
    if (facility['id'], facility['name'], facility['base']) != (previous.TANKS, PROJECTS[-3], city['id']):
        raise ProtocolError('Original installation lost its native facility or base identity')
    return city['project']['id'], city['resources']['minerals'], facility['facility_bits_0_7'], facility['installed']


def validate_endpoints(checkpoints):
    expected = ('first-city', 'year-2113', 'held-before-mineral-input', 'after-mineral-input', 'year-2114')
    if tuple(point['id'] for point in checkpoints) != expected:
        raise ProtocolError('Original facility completion missed its declared checkpoint order')
    _, natural, held, staged, settled = (point['state'] for point in checkpoints)
    if (natural['turn'], held['turn'], staged['turn'], settled['turn']) != (13, 13, 13, 14):
        raise ProtocolError('Original facility completion escaped its declared turn')
    if any({player['id'] for player in state['players']} != ROSTER or set(state[ENERGY]) != ROSTER
           for state in (natural, held, staged, settled)):
        raise ProtocolError('Original facility completion lost an observed player')
    if [settled_facility(state) for state in (natural, held, staged, settled)] != [
            (-3, 1, 2, False), (-3, 1, 2, False), (-3, 35, 2, False), (0, 2, 10, True)]:
        raise ProtocolError('Original facility status or mineral stock differed from the independently settled city')
    expected_stage = deepcopy(held)
    previous.university_city(expected_stage)['resources']['minerals'] = 35
    if expected_stage != staged:
        raise ProtocolError('Original facility mineral input changed another observed field')
    return staged, settled


def validate_events(rows, staged, settled):
    if (any(type(row) is not dict for row in rows) or tuple(row.get('kind') for row in rows) != EVENT_ORDER):
        raise ProtocolError('Original facility installation chronology changed')
    for row in rows:
        fields = previous.FIELDS | set(INTAKE_FIELDS) | EXTRAS.get(row['kind'], set())
        if (set(row) != fields | {'kind'} or any(type(row[field]) is not int for field in fields)
                or (row['turn'], row['owner'], row['x'], row['y']) != (13, 3, *previous.LOCATION)):
            raise ProtocolError('Original facility installation event escaped its verified native fields')
    entry, checked, debited, installed, select, chosen, forwarded, queued, returned = rows
    if (checked['required_minerals'] != 36 or checked['minerals'] != entry['minerals'] + entry['mineral_surplus']
            or not entry['minerals'] < checked['required_minerals'] <= checked['minerals']
            or debited['minerals'] != checked['minerals'] - checked['required_minerals']
            or [row['minerals'] for row in rows] != [35, 38, *([2] * 7)]):
        raise ProtocolError('Original facility debit did not use the observed threshold and income')
    if (installed['mask'] != previous.TANKS_MASK or installed['facility_bits_0_7'] != debited['facility_bits_0_7'] | installed['mask']
            or [row['facility_bits_0_7'] for row in rows] != [2, 2, 2, *([10] * 6)]):
        raise ProtocolError('Original facility installation missed the observed Recycling Tanks bit transition')
    if ([row['project_id'] for row in rows] != [-3] * 7 + [0, 0] or (chosen['selected'], forwarded['selected']) != (0, 0)
            or returned['result'] != 0):
        raise ProtocolError('Original facility completion missed the original next project or queue change')
    if {row[ENERGY] for row in rows} != {staged[ENERGY][previous.UNIVERSITY]}:
        raise ProtocolError('Original facility production changed the University treasury inside the traced call')
    prior_intake = tuple(staged['university_intake'][resource] for resource in ('nutrients', 'minerals', 'energy'))
    final_intake = tuple(settled['university_intake'][resource] for resource in ('nutrients', 'minerals', 'energy'))
    intakes = [tuple(row[field] for field in INTAKE_FIELDS) for row in rows]
    if (prior_intake, final_intake) != ((5, 3, 2), (6, 4, 3)) or intakes != [prior_intake] * 5 + [final_intake] * 4:
        raise ProtocolError('Original facility intake did not match the independent settled measurements')


def normalize_events(rows, checkpoints):
    staged, settled = validate_endpoints(checkpoints)
    validate_events(rows, staged, settled)
    events = []
    for row in rows:
        fields = {'owner', 'x', 'y', 'project_id', 'selected'}
        event = {key: value for key, value in row.items() if key not in fields}
        event['project'] = {'id': row['project_id'], 'name': PROJECTS[row['project_id']]}
        if 'selected' in row:
            event['selected'] = {'id': row['selected'], 'name': PROJECTS[row['selected']]}
        events.append(event)
    return {'owner': previous.UNIVERSITY, 'base': previous.university_city(staged)['id'], 'facility_id': previous.TANKS,
            'facility_location': list(previous.LOCATION), 'events': events}
