"""Validate original Hive Probe action and technology acquisition evidence."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-probe-theft.json'
DOCUMENT = SOURCE.parent / 'ai-hive-probe-theft-contract.md'
PROFILE = 'ai-hive-probe-theft-v1'
TURN = [890, 584]
OK = [511, 432]
TILES = {'hive_home': [1, 3], 'probe_adjacent': [19, 69], 'gaia': [19, 67], 'gaian_scout': [21, 67]}
PHASES = ('held', 'prepared', 'download-notice', 'settled')
ROSTER = {f'player:{slot}' for slot in range(1, 8)}
TECH = 6


def team(state):
    rows = [unit for unit in state['units'] if (unit['owner'], unit['prototype_id']) == ('player:2', 6)]
    if len(rows) != 1:
        raise ProtocolError('Original Hive Probe lost its original actor')
    return rows[0]


def relations(state):
    return state['diplomacy']['relationships']


def physical_actor(actor):
    return [actor['native_slot'], actor['owner'], actor['prototype_id'], [actor['x'], actor['y']],
            actor['order_code'], actor['damage'], actor['movement_spent_thirds']]


def check_paint(state, phase):
    paint = state['presentation']
    if (paint['space'], paint['size']) != (spatial.VIEWPORT_SPACE, [1024, 768]):
        raise ProtocolError('Original Hive Probe presentation lost its declared viewport')
    if phase == 'download-notice':
        if (paint['view'] != 'download-notice'
                or [row['label'] for row in paint['text']] != [
                    'OPERATIONS DIRECTOR', 'THE HIVE PROBE TEAM HAS DOWNLOADED OUR FILES ON CENTAURI', 'ECOLOGY!',
                ]
                or [row['bounds'] for row in paint['text']] != [
                    [428, 266, 592, 276], [388, 293, 794, 308], [389, 313, 448, 328],
                ]
                or paint['ok']['label'] != 'OK' or paint['ok']['bounds'] != [182, 422, 840, 442]
                or paint['ok']['glyph_bounds'] != [501, 426, 520, 438]):
            raise ProtocolError('Original Hive Probe download notice or acknowledgment bounds differ')
        return
    locations = {'mission-year': [789, 729, 889, 738], 'turn-complete': [839, 579, 957, 589],
                 'gaia-city': [488, 331, 569, 342]}
    measured = paint['elements']
    if (paint['view'] != 'map' or {name: item['bounds'] for name, item in measured.items()} != locations
            or measured['mission-year']['label'] != f"MISSION YEAR {2100 + state['turn']}"
            or measured['turn-complete']['label'] != 'TURN COMPLETE'
            or measured['gaia-city']['label'] != "GAIA'S LANDING"):
        raise ProtocolError('Original Hive Probe map context or turn control differs')


def check_fixture(held, ready, fixture):
    if (fixture['tiles'] != TILES or fixture['hive_source_bonus'] != {'faction': 'HIVE', 'prototype_id': 6}
            or fixture['directed_vendetta_words'] != [24, 24] or fixture['local_hive_sight_tiles'] != ['probe_adjacent', 'gaia']):
        raise ProtocolError('Original Hive Probe fixture declarations differ from the measured scenario')
    actor, target = team(held), team(ready)
    expected_units = deepcopy(held['units'])
    expected_team = next(unit for unit in expected_units if unit['native_slot'] == actor['native_slot'])
    expected_team.update(x=target['x'], y=target['y'])
    if ready['units'] != expected_units or any(held[key] != ready[key] for key in ('bases', 'players', 'research', 'map', 'turn')):
        raise ProtocolError('Original Hive Probe fixture altered a second actor, city or faction')
    expected_relations = deepcopy(relations(held))
    for a, b in (('player:1', 2), ('player:2', 1)):
        if expected_relations[a]['status'][b] != 0:
            raise ProtocolError('Original Hive Probe fixture already knew the opposing faction')
        expected_relations[a]['status'][b] = 24
    if relations(ready) != expected_relations:
        raise ProtocolError('Original Hive Probe fixture changed an unrelated relationship')
    before = held['sight']
    after = ready['sight']
    sites = deepcopy(before['anchors'])
    sites['probe_adjacent'][8] = 2
    sites['probe_adjacent'][9] |= 2
    for label in fixture['local_hive_sight_tiles']:
        if sites[label][6] != 2:
            raise ProtocolError('Original Hive Probe fixture has unexpected prior local visibility')
        sites[label][6] = 6
    cities = deepcopy(before['base_visibility'])
    gaia = next(city for city in cities if city['owner'] == 'player:1')
    if gaia['mask'] != 2:
        raise ProtocolError('Original Hive Probe fixture has unexpected prior city visibility')
    gaia['mask'] = 6
    visible = before['visible_tile_count_by_player'].copy()
    visible[1] += 2
    if (after['anchors'] != sites or after['base_visibility'] != cities
            or before['outside_anchors_sha256'] != after['outside_anchors_sha256']
            or after['visible_tile_count_by_player'] != visible
            or before['traded_maps_masks_by_player'] != after['traded_maps_masks_by_player']):
        raise ProtocolError('Original Hive Probe fixture changed terrain or knowledge outside its declared local inputs')


def check_events(events):
    entries = [(index, event) for index, event in enumerate(events) if event['kind'] == 'probe-entry']
    if ([(event['base_slot'], event['target_vehicle_slot'], event['call_flag']) for _, event in entries] != [
            (-1, 0, 0), (0, -1, 1)]
            or any(event['actor'] != {'slot': 2, 'owner': 2, 'x': 19, 'y': 69, 'prototype_id': 6, 'mission_id': 0}
                   for _, event in entries)):
        raise ProtocolError('Original Hive Probe did not enter both observed calls with the exact actor and targets')
    ownership = [(index, event) for index, event in enumerate(events) if event['kind'] == 'centauri-ecology-ownership-write']
    if len(ownership) != 1 or ownership[0][0] <= entries[-1][0] or ownership[0][1]['centauri_ecology_owner_mask'] != 6:
        raise ProtocolError('Original Hive Probe technology ownership write is missing or misordered')
    if any(event['kind'] not in ('probe-entry', 'centauri-ecology-ownership-write', 'tracked-slot-coordinate-write')
           or (event['turn'], event['active'], event['unit_count']) != (1, 2, 8) for event in events):
        raise ProtocolError('Original Hive Probe event escaped its actor, owner or ordinary opponent turn')
    live_tile_writes = [event for event in events if event['kind'] == 'tracked-slot-coordinate-write'
                        and event['actor']['x'] >= 0 and event['actor']['y'] >= 0]
    if ([(event['actor']['x'], event['actor']['y']) for event in live_tile_writes] != [(19, 69), (1, 3)]
            or any((row['actor']['slot'], row['actor']['owner'], row['actor']['prototype_id']) != (2, 2, 6)
                   for row in live_tile_writes)):
        raise ProtocolError('Original Hive Probe return tile or retained actor slot differs')
    return [index for index, _ in entries], ownership[0][0]


def normalize(points, fixture, events):
    if [point['id'] for point in points] != list(PHASES):
        raise ProtocolError('Original Hive Probe captures miss the ordinary turn and acknowledgment route')
    held, ready, notice, settled = (row['state'] for row in points)
    check_fixture(held, ready, fixture)
    expected_positions = [TILES['hive_home'], TILES['probe_adjacent'], TILES['probe_adjacent'], TILES['hive_home']]
    for index, (phase, point, tile) in enumerate(zip(PHASES, points, expected_positions, strict=True)):
        state = point['state']
        owner_mask = state['probe_native']['centauri_ecology_owner_mask']
        scout = next(actor for actor in state['units'] if actor['native_slot'] == 0)
        base0 = next(base for base in state['bases'] if base['native_slot'] == 0)
        active = state['probe_native']['active_faction']
        if (len(state['units']) != 8 or len(state['bases']) != 7 or state['sight']['tile_count'] != 1600
                or {player['id'] for player in state['players']} != ROSTER
                or {unit['owner'] for unit in state['units']} != ROSTER
                or {base['owner'] for base in state['bases']} != ROSTER
                or set(state['research']) != ROSTER or set(relations(state)) != ROSTER
                or (state['turn'], state['diplomacy']['modal']) != (2 if index == 3 else 1, int(index == 2))
                or active != (2 if index == 2 else 1) or owner_mask != (6 if index == 3 else 2)
                or owner_mask != sum(1 << int(owner.split(':')[1]) for owner, labs in state['research'].items()
                                     if TECH in labs['owned_tech_ids'])
                or physical_actor(team(state)) != [2, 'player:2', 6, tile, 24 if index == 2 else 0, 0, 6 if index == 3 else 0]
                or (scout['owner'], [scout['x'], scout['y']], scout['damage']) != ('player:1', TILES['gaian_scout'], 0)
                or (base0['owner'], [base0['x'], base0['y']]) != ('player:1', TILES['gaia'])):
            raise ProtocolError('Original Hive Probe lost all-player coverage, actor identity or the observed technology transition')
        check_paint(state, phase)
    if ([state['research']['player:2']['owned_tech_ids'] for state in (ready, notice, settled)] != [[43], [43], [6, 43]]
            or [state['probe_native']['team']['morale'] for state in (held, ready, notice, settled)] != [1, 1, 1, 2]
            or notice['research'] != ready['research'] or relations(notice) != relations(ready)
            or [relations(state)['player:2']['energy'] for state in (held, ready, notice, settled)] != [10] * 4):
        raise ProtocolError('Original Hive Probe ownership or treasury differs around the download notice')
    entries, grant = check_events(events)
    return {'actor_native_slot': 2, 'owner': 'player:2', 'target_base_slot': 0, 'target_base_owner': 'player:1',
            'target_base_tile': TILES['gaia'], 'team_before_turn': TILES['probe_adjacent'],
            'team_at_return': TILES['hive_home'], 'technology_id': TECH,
            'ownership_mask_before_notice_ok': 2, 'ownership_mask_after': 6,
            'probe_entry_indexes': entries, 'ownership_write_index': grant, 'events': events}
