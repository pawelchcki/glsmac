"""Check the original Hunter-Seeker assignment, Probe relocation and resolved turn."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_probe_guard_contract as guard


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-hive-probe-hunter-seeker.json'
DOCUMENT = SOURCE.parent / 'ai-hive-probe-hunter-seeker-contract.md'
GUARDED_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-hive-probe-guard.json'
GUARDED_SHA256 = 'e31e2169f9ba223f0d1136965ca3471b2fa729ad00faeba2b615d50a1bb5df44'
PROFILE = 'ai-hive-probe-hunter-seeker-v1'
PROJECT_INDEX = 15
CALLOUT = 'CHAIRMAN YANG OF THE HIVE'
TILES = guard.prior.TILES
PHASES = ('stock-opening', 'editor-warning', 'editor-consent', 'editor-enabled', 'editor-city', 'edit-project-menu',
          'project-picker', 'hunter-seeker-focused', 'location-picker', 'gaia-focused', 'project-installed',
          'protected-held', 'probe-prepared', 'incoming-call', 'close-channel-focused', 'settled')
CALL = ('incoming-call', 'close-channel-focused')
MODAL = ('editor-warning', 'editor-consent', 'edit-project-menu', 'project-picker', 'hunter-seeker-focused',
         'location-picker', 'gaia-focused', *CALL)
COMPLETED = {'project_index': PROJECT_INDEX, 'base_slot': 0, 'owner': 'player:1', 'tile': TILES['gaia']}
WORLD_FIELDS = ('turn', 'map', 'players', 'bases', 'units', 'research', 'sight', 'probe_native')
ROSTER = guard.prior.ROSTER


def check_picker(data, count, chosen, expected, first, left, right):
    rows = data['rows']
    if (len(rows) != count or rows[chosen]['label'] != expected
            or [r['index'] for r in rows if r['selected']] != [chosen]
            or [r['bounds'] for r in rows] != [[left, first + 19 * n, right, first + 19 * n + 16] for n in range(count)]
            or data['ok']['label'] != 'OK' or data['cancel']['label'] != 'CANCEL'
            or data['ok']['bounds'][0] != left or data['cancel']['bounds'][2] != right):
        raise ProtocolError('Original project / location picker rows, focus or buttons differ')


def check_presentation(seen):
    verify = (
        ('project-picker', 12, 0, 'THE HUMAN GENOME PROJECT', 270, 201, 801),
        ('hunter-seeker-focused', 12, 11, 'THE HUNTER-SEEKER ALGORITHM', 270, 201, 801),
        ('location-picker', 9, 0, 'RESET TO UNBUILT', 298, 136, 886),
        ('gaia-focused', 9, 2, "GAIA'S LANDING", 298, 136, 886),
    )
    for phase, *shape in verify:
        check_picker(seen[phase]['presentation'], *shape)
    for index, phase in enumerate(CALL):
        paint = seen[phase]['presentation']
        rows = {row['id']: row for row in paint['elements']}
        if ((paint['channel'], paint['selected'], rows['message']['label']) != (10, index, CALLOUT)
                or [rows[f'row-{row}']['bounds'] for row in range(3)] !=
                    [[183, 414, 838, 434], [183, 436, 838, 456], [183, 458, 838, 478]]
                or not rows[f'row-{index}']['selected'] or rows['ok']['bounds'] != [183, 488, 838, 508]):
            raise ProtocolError('Original Hunter-Seeker turn did not expose the observed incoming channel geometry')


def check_events(events):
    if len(events) != 16:
        raise ProtocolError('Original Hunter-Seeker turn lost the two exact movements')
    for event in events:
        if (event['kind'] != 'tracked-slot-coordinate-write'
                or (event['turn'], event['active'], event['unit_count'], event['centauri_ecology_owner_mask']) != (1, 2, 8, 2)
                or (event['actor']['slot'], event['actor']['owner'], event['actor']['prototype_id']) != (2, 2, 6)):
            raise ProtocolError('Original protected route entered Probe, ownership or removal path instead of only coordinate writes')
    destinations = [[row['actor']['x'], row['actor']['y']] for row in events
                    if row['actor']['x'] >= 0 and row['actor']['y'] >= 0]
    if destinations != [[18, 68], [17, 67]]:
        raise ProtocolError('Original Hunter-Seeker turn did not take the exact two Probe tiles')
    return destinations


def frozen_scope(state):
    return {key: value for key, value in state.items() if key not in (
        'scout_visibility_comparison', 'guarded_probe_comparison', 'projects', 'editor', 'hunter_seeker_boundary',
    )}


def normalize(points, fixture, events, baseline):
    if ([item['id'] for item in points] != list(PHASES)
            or [item['id'] for item in baseline] != list(guard.prior.PHASES)
            or fixture['tiles'] != TILES or fixture['project'] != COMPLETED):
        raise ProtocolError('Original protected Probe lost its declared editor or matched original turn route')
    seen = {row['id']: row['state'] for row in points}
    initial = seen['stock-opening']
    initial_index = PHASES.index('project-installed')
    for index, phase in enumerate(PHASES):
        state = seen[phase]
        native = state['diplomacy']
        expected_project = [] if index < initial_index else [COMPLETED]
        if (state['projects'] != {'slot_count': 64, 'installed': expected_project}
                or state['editor'] != {'active': 3 <= index <= initial_index, 'used': index >= 3}):
            raise ProtocolError('Original Hunter-Seeker project is not independently assigned to the expected base slot')
        if ({entry['id'] for entry in state['players']} != ROSTER or
                {entry['owner'] for entry in state['units']} != ROSTER or
                {entry['owner'] for entry in state['bases']} != ROSTER or
                len(state['units']) != 8 or len(state['bases']) != 7 or
                set(state['research']) != ROSTER or set(native['relationships']) != ROSTER or
                state['sight']['tile_count'] != 1600):
            raise ProtocolError('Original Hunter-Seeker projection lost a faction, actor, city or terrain record')
        if (state['probe_native']['centauri_ecology_owner_mask'] != 2
                or state['research']['player:1']['owned_tech_ids'] != [6]
                or state['research']['player:2']['owned_tech_ids'] != [43]
                or state['probe_native']['team']['morale'] != 1
                or state['probe_native']['active_faction'] != (2 if phase in CALL else 1)):
            raise ProtocolError('Original protected route changed technology or the surviving Probe during the observed turn')
        if index <= initial_index:
            diplomacy = dict(initial['diplomacy'], modal=int(phase in MODAL))
            if any(state[key] != initial[key] for key in WORLD_FIELDS) or native != diplomacy:
                raise ProtocolError('Original Scenario Editor changed another faction or field during project assignment')
    for phase, unprotected in zip(('protected-held', 'probe-prepared'), baseline[:2], strict=True):
        if frozen_scope(seen[phase]) != frozen_scope(unprotected['state']):
            raise ProtocolError('Original protected Probe changed the frozen Scout or other inputs before ending the turn')
    check_presentation(seen)
    call, focus, settled = (seen[phase] for phase in (*CALL, 'settled'))
    if {key: value for key, value in call.items() if key != 'presentation'} != {
            key: value for key, value in focus.items() if key != 'presentation'}:
        raise ProtocolError('Original closing focus changed native diplomacy or terrain before confirmation')
    for state, tile, spent in ((call, [18, 68], 3), (settled, [17, 67], 6)):
        actor = guard.prior.team(state)
        target_scout = next(row for row in state['units'] if row['native_slot'] == 0)
        if (guard.prior.physical_actor(actor) != [2, 'player:2', 6, tile, 0, 0, spent]
                or guard.prior.physical_actor(target_scout) != [0, 'player:1', 2, TILES['gaia'], 2, 0, 0]
                or state['probe_native']['team']['visibility_mask'] != 2):
            raise ProtocolError('Original protected route changed the observed surviving Probe or held Scout')
    relations_after = [settled['diplomacy']['relationships'][f'player:{a}']['status'][b]
                       for a, b in ((1, 2), (2, 1))]
    if (call['turn'], settled['turn'], settled['diplomacy']['modal'], settled['diplomacy']['session'], relations_after) != (
        1, 2, 0, 0, [0xC8000018, 0xC8000018],
    ):
        raise ProtocolError('Original declined incoming channel did not resolve to its recorded MY2102 return')
    destinations = check_events(events)
    return {'project': COMPLETED, 'probe_native_slot': 2, 'destinations': destinations,
            'centauri_ecology_owner_masks': [2, 2], 'observed_probe_entries': 0, 'observed_team_removals': 0,
            'observed_technology_writes': 0, 'incoming_channel': 10, 'closed_at_turn': 2,
            'comparison_base_attack_present_without_project': True, 'events': events}
