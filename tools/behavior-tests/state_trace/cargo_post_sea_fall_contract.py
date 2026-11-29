"""Validate the original Scout move and its retained transport word after a sea fall."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import cargo_sea_fall_contract as prior


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/cargo-post-sea-fall.json'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-cargo-sea-fall.json'
DOCUMENT = SOURCE.parent / 'cargo-post-sea-fall-contract.md'
PROFILE = 'cargo-post-sea-fall-v1'
COMMAND = 'KP_Left'
UNIT_HUD_REGIONS = {
    'unit-name': (12, 637, 136, 656),
    'moves': (12, 696, 100, 710),
    'scout-order': (10, 707, 134, 725),
}
UNIT_PRESENT = 2


def physical_world(state):
    result = prior.physical_world(state)
    result.pop('cargo_post_sea_fall_trace', None)
    return result


def check_movement(before, after, lowers):
    start = before['cargo_native']
    destination = prior.CITY if lowers else prior.SHORE
    prior_actors = [prior.RELEASED] if lowers else [prior.SCOUT, dict(prior.SHIP, spent=0)]
    post_actors = [dict(prior.RELEASED, tile=destination, spent=3)] if lowers else prior_actors
    expected = deepcopy(physical_world(before))
    if lowers:
        scout = next(unit for unit in expected['units'] if unit['native_slot'] == 0)
        scout.update(x=destination[0], y=destination[1], movement_spent_thirds=3)
    if ((before['turn'], after['turn']) != (3, 3) or start['actors'] != prior_actors
            or start['selection'] != ([1, 0] if lowers else [0, -1])
            or start['camera'] != [0, *prior.SHORE]
            or after['cargo_native'] != {'actors': post_actors, 'selection': [0, -1], 'camera': start['camera']}
            or physical_world(after) != expected or after['sea_level'] != before['sea_level']):
        raise ProtocolError('Original Scout move changed the guarded link, movement or all-player state')


def check_map(before, after, lowers):
    expected = deepcopy(before['lowland_tiles'])
    coordinates = set()
    if lowers:
        records = expected['records']
        shore, city = records[1], records[3]
        if (shore[1:3], city[1:3], shore[9] & UNIT_PRESENT, city[9] & UNIT_PRESENT) != (prior.SHORE, prior.CITY, 2, 0):
            raise ProtocolError('Original Scout prefix lost its source and destination occupancy')
        shore[9] &= ~UNIT_PRESENT
        city[9] |= UNIT_PRESENT
        coordinates = {tuple(prior.SHORE), tuple(prior.CITY)}
    if (after['lowland_tiles'] != expected or prior.rising.differences(before, after) != coordinates
            or {k: v for k, v in before['terrain'].items() if k not in {'changes_from_entry', 'census_sha256'}}
            != {k: v for k, v in after['terrain'].items() if k not in {'changes_from_entry', 'census_sha256'}}):
        raise ProtocolError('Original Scout command changed terrain beyond its two occupancy bits')


def check_paint(before, after, lowers):
    expected = deepcopy(before['sea_level_presentation'])
    if lowers:
        del expected['elements']['unit-name'], expected['elements']['scout-order']
        expected['empty_unit_glyph_regions'] = {name: list(bounds) for name, bounds in UNIT_HUD_REGIONS.items()}
    if after['sea_level_presentation'] != expected:
        raise ProtocolError('Original post-fall HUD lost the observed empty shore or loaded Scout inspection')


def normalize(points, fixture):
    if ([point['id'] for point in points] != ['selected-shore', 'after-west']
            or fixture['initial_progress'] not in (18, 19) or fixture['command'] != COMMAND
            or fixture['profile'] != PROFILE or fixture['shore_tile'] != prior.SHORE):
        raise ProtocolError('Original post-fall move changed the declared route')
    before, after = [point['state'] for point in points]
    lowers = fixture['initial_progress'] == 19
    check_movement(before, after, lowers)
    check_map(before, after, lowers)
    check_paint(before, after, lowers)
    start, end = [(state['cargo_native']['actors'][0]) for state in (before, after)]
    return {'command': COMMAND, 'moved': start['tile'] != end['tile'], 'scout_start': start['tile'],
            'scout_end': end['tile'], 'movement_spent_thirds': end['spent'] - start['spent'],
            'transport_link_before': start['transport_link'], 'transport_link_after': end['transport_link']}
