"""Validate the Hive take-over and University restart in the original."""

from collections import Counter
from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ai-base-capture.json'
TILES = ((1, 3), (11, 7), (12, 8), (14, 8), (32, 62))
ROSTER = {f'player:{slot}' for slot in range(1, 8)}
LABELS = ['held', 'prepared', 'capture-entry', 'university-restart', 'capture-return', 'year-2102', 'year-2103']
TARGET = [12, 8]
HIVE, UNIVERSITY = 'player:2', 'player:3'


def city_at_target(state):
    cities = [city for city in state['bases'] if [city['x'], city['y']] == TARGET]
    if len(cities) != 1 or cities[0]['native_slot'] != 2:
        raise ProtocolError('Original capture lost the target city identity and original table slot')
    return cities[0]


def original_scout(state, owner):
    units = [u for u in state['units'] if u['owner'] == owner and u['prototype_id'] == 2]
    if len(units) != 1:
        raise ProtocolError('Original capture lost its single independently bound faction Scout')
    return units[0]


def expected_stage(held, prepared, fixture):
    modified = deepcopy(held)
    for owner, key in ((HIVE, 'invader_tile'), (UNIVERSITY, 'defender_tile')):
        scout = original_scout(modified, owner)
        scout['x'], scout['y'] = fixture[key]
    city = city_at_target(modified)
    city['population'] = fixture['target_population']
    city['jobs']['workers'] += 1
    context = modified['capture_context']
    for row in context['relations']:
        if row[:2] in ([2, 3], [3, 2]):
            row[2] |= fixture['added_relationship_flags']
    sites = {(tile['x'], tile['y']): tile for tile in context['tiles']}
    for origin in ((1, 3), (12, 8)):
        sites[origin]['items'] &= ~2
    for destination, owner in (((11, 7), 2), ((14, 8), 3)):
        sites[destination]['items'] |= 2
        sites[destination]['occupant'] = owner
    for visible in ((11, 7), (12, 8)):
        sites[visible]['visible_mask'] |= 4
    if modified != prepared:
        raise ProtocolError('Original take-over fixture changed outside the declared placements, survival size or knowledge')


def economics_for(state, city):
    context = state['capture_context']
    target = {'x': city['x'], 'y': city['y'], 'owner': int(city['owner'].split(':')[1]),
              'population': city['population'], 'project': city['project']['id'],
              'nutrients': city['resources']['nutrients'], 'minerals': city['resources']['minerals'],
              'facility_ids': context['installed_facilities'][city['id']], **context['city_fields'][str(city['native_slot'])]}
    return {'city': target,
            'treasury': [context['treasuries'][f'player:{owner}']['credits'] for owner in range(1, 8)],
            'relations': [[flags for slot, _, flags in context['relations'] if slot == owner] for owner in range(1, 8)]}


def check_notice(notice):
    if (notice['space'], notice['size']) != (VIEWPORT_SPACE, [1024, 768]):
        raise ProtocolError('Original eradication notice did not use its verified viewport')
    elements = notice['elements']
    if (set(elements) != {'caption', 'report-line-1', 'report-line-2', 'ok', 'illustration'}
            or [elements[key]['label'] for key in ('caption', 'report-line-1', 'report-line-2', 'ok')] != [
                'SECURITY CHIEF', 'THE HIVE HAS ERADICATED THE UNIVERSITY! PROVOST ZAKHAROV AND HIS',
                'STAFF HAVE ESCAPED IN A COLONY POD.', 'OK']):
        raise ProtocolError('Original University restart did not match the read-back dialog and control')
    for element in elements.values():
        x1, y1, x2, y2 = element['bounds']
        if not (0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768):
            raise ProtocolError('Original University restart element lies outside the observed window')
    x1, y1, x2, y2 = elements['ok']['bounds']
    if not (x1 <= 510 < x2 and y1 <= 431 < y2):
        raise ProtocolError('Original restart confirmation input missed the measured OK control')


def normalize(points, fixture, events):
    if ([point['id'] for point in points] != LABELS
            or [point['state']['turn'] for point in points] != [1, 1, 1, 1, 1, 2, 3]):
        raise ProtocolError('Original capture did not retain its declared native and rendered phase order')
    held, prepared, entering, notice, returned, year_two, year_three = [point['state'] for point in points]
    expected_stage(held, prepared, fixture)
    for state in (held, prepared, entering, notice, returned, year_two, year_three):
        context = state['capture_context']
        if ({p['id'] for p in state['players']} != ROSTER or not all(p['alive'] for p in state['players'])
                or context['rules_bits'] & 1
                or set(state['research']) != ROSTER or set(context['treasuries']) != ROSTER
                or set(context['installed_facilities']) != {base['id'] for base in state['bases']}
                or [row[:2] for row in context['relations']] != [[o, p] for o in range(1, 8) for p in range(8)]):
            raise ProtocolError('Original capture checkpoint missed a faction, facility, treasury or directed relationship record')
    target_states = [city_at_target(state) for state in (prepared, entering, notice, returned, year_two, year_three)]
    if ([city['owner'] for city in target_states] != [UNIVERSITY, UNIVERSITY, HIVE, HIVE, HIVE, HIVE]
            or [city['population'] for city in target_states[:4]] != [2, 2, 1, 1]):
        raise ProtocolError('Original target city ownership or immediate population transition changed')
    check_notice(notice['restart_dialog'])
    notice_world = {key: value for key, value in notice.items() if key != 'restart_dialog'}
    return_world = {key: value for key, value in returned.items() if key != 'capture_event'}
    if notice_world != return_world:
        raise ProtocolError('Original restart acknowledgement changed an observed world field inside the transfer')
    replacement = [unit for unit in notice['units'] if unit['owner'] == UNIVERSITY]
    if (Counter(unit['prototype_id'] for unit in replacement) != Counter([0, 0, 1, 2])
            or any((unit['x'], unit['y']) != (32, 62) for unit in replacement)
            or any(city['owner'] == UNIVERSITY for city in notice['bases'])):
        raise ProtocolError('Original University notice no longer matches the immediate restart force and locations')
    order = [('enemy-turn', 1, 2), ('capture-entry', 1, 2), ('capture-return', 1, 2)]
    order.extend(('enemy-turn', 1, faction) for faction in range(3, 8))
    order.extend(('enemy-turn', 2, faction) for faction in (0, *range(2, 8)))
    order.append(('enemy-turn', 3, 0))
    if [(row['kind'], row['turn'], row['active']) for row in events] != order:
        raise ProtocolError('Original base capture sequence changed across its two ordinary rival rounds')
    pair = [event for event in events if event['kind'] in ('capture-entry', 'capture-return')]
    if ([event['kind'] for event in pair] != ['capture-entry', 'capture-return']
            or [events[point['capture_event']['event_index']] for point in (entering, returned)] != pair
            or any((row['turn'], row['active'], row['slot'], row['owner'], row['option']) != (1, 2, 2, 2, 0) for row in pair)):
        raise ProtocolError('Original city capture missed its ordinary Hive entry or paired native return')
    for row, state, city in zip(pair, (entering, returned), (target_states[1], target_states[3]), strict=True):
        expected = economics_for(state, city)
        scout = original_scout(state, HIVE)
        if (any(row[key] != value for key, value in expected.items())
                or (row['unit_count'], row['base_count'], row['alive_mask']) != (len(state['units']), len(state['bases']), 255)
                or [row['actor']['owner'], row['actor']['x'], row['actor']['y'], row['actor']['damage'], row['actor']['prototype_id']]
                != [2, *TARGET, scout['damage'], scout['prototype_id']]):
            raise ProtocolError('Original city transfer event differed from its independently sampled forces, treasury or city')
    if ([(row['city']['facility_ids'], row['city']['assimilation_turns'], row['city']['minerals'], row['treasury'][1])
         for row in pair] != [([1, 8], 0, 5, 9), ([8], 50, 0, 29)]):
        raise ProtocolError('Original base capture facility, assimilation, mineral or treasury transition changed')
    return {'target_tile': TARGET, 'prior_owner': UNIVERSITY, 'capturing_owner': HIVE,
            'capture_events': events}
