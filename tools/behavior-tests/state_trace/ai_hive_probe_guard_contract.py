"""Check the original Scout-held target against the frozen moved-Scout observation."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_probe_theft_contract as prior


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-probe-guard.json'
DOCUMENT = SOURCE.parent / 'ai-hive-probe-guard-contract.md'
UNGUARDED_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-probe-theft.json'
UNGUARDED_SHA256 = 'd7aba5657419ae998bb5d74d3b51cb4529d1f23bb26149555af27c4a1aafe3cc'
PROFILE = 'ai-hive-probe-guard-v1'
EXTRA_SIGHT = [23, 67]
MOVED_SCOUT_ITEM_BITS = 0x100002


def check_census(guarded, moved):
    sight = guarded['sight']
    reference = moved['sight']
    expected = deepcopy(reference['anchors'])
    expected['gaia'][9] |= 2
    expected['gaian_scout'][8] = 0
    expected['gaian_scout'][9] &= ~MOVED_SCOUT_ITEM_BITS
    visibility = reference['visible_tile_count_by_player'].copy()
    visibility[0] -= 1
    reveal = guarded['scout_visibility_comparison']
    if (list(reveal['guarded_extra_sight_cell'][1:3]) != EXTRA_SIGHT or reveal['guarded_extra_sight_cell'][6] != 0
            or reveal['moved_extra_sight_mask'] != 2 or reveal['normalized_grid_matches_moved_reference'] is not True
            or sight['anchors'] != expected or sight['visible_tile_count_by_player'] != visibility
            or any(sight[key] != reference[key] for key in ('tile_count', 'half_width', 'tile_stride_bytes',
                                                           'base_visibility', 'traded_maps_masks_by_player'))):
        raise ProtocolError('Original defended/undefended pair changed unspecified terrain or visibility')


def scoped_state(state):
    return {key: value for key, value in state.items()
            if key not in ('sight', 'scout_visibility_comparison', 'guarded_probe_comparison', 'ai_probe_theft')}


def normalize(points, fixture, events, reference):
    if ([point['id'] for point in points] != list(prior.PHASES)
            or [point['id'] for point in reference] != list(prior.PHASES)
            or (fixture['hive_source_bonus'], fixture['directed_vendetta_words'], fixture['local_hive_sight_tiles'],
                fixture['tiles'], fixture['held_gaian_scout_slot']) != (
                    {'faction': 'HIVE', 'prototype_id': 6}, [24, 24], ['probe_adjacent', 'gaia'], prior.TILES, 0)):
        raise ProtocolError('Original guarded Probe route changed the declared matched fixture')
    for current, paired in zip(points, reference, strict=True):
        phase = current['id']
        state, unguarded = current['state'], paired['state']
        expect = deepcopy(scoped_state(unguarded))
        scout = next(actor for actor in expect['units'] if actor['native_slot'] == fixture['held_gaian_scout_slot'])
        scout.update(x=19, y=67, order_code=2, movement_spent_thirds=0)
        if phase == 'download-notice':
            hive_scout = next(actor for actor in expect['units'] if actor['native_slot'] == 1)
            hive_scout['order_code'] = 0
        if scoped_state(state) != expect:
            raise ProtocolError(f'Original guarded Probe {phase} changed a non-matching actor, UI, research or diplomacy field')
        check_census(state, unguarded)
    last = reference[-1]['state']['ai_probe_theft']
    unguarded_events = last['events']
    absent = unguarded_events[0]
    if (events != unguarded_events[1:] or absent['kind'] != 'probe-entry'
            or (absent['target_vehicle_slot'], absent['base_slot'], absent['call_flag']) != (0, -1, 0)):
        raise ProtocolError('Original guarded route differs beyond the absent initial Scout-target entry')
    base_call = last['probe_entry_indexes'][1] - 1
    ownership = last['ownership_write_index'] - 1
    return {
        'held_gaian_scout_slot': fixture['held_gaian_scout_slot'],
        'gaian_scout_tile': prior.TILES['gaia'],
        'absent_unguarded_scout_targeted_entry': absent,
        'capital_call_index': base_call,
        'ownership_write_index': ownership,
        'technology_id': last['technology_id'],
        'ownership_mask_before_acknowledgment': 2,
        'ownership_mask_after_acknowledgment': 6,
        'probe_final_tile': prior.TILES['hive_home'],
        'events': events,
    }
