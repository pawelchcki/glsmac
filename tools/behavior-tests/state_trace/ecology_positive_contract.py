"""Validate an original awarded advance and positive final Eco Damage."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ecology_compute_contract as compute
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ecology-positive.json'
BASELINE = SOURCE.parent / 'observations/smacx-gog-2.0-ecology-compute.json'
PROFILE = 'ecology-positive-v1'
GAIANS, CITY = compute.GAIANS, compute.CITY
TECHNOLOGY, TECH_ID = 'ADVANCED SUBATOMIC THEORY', 12
POINTS = ['stock-city', 'tech-focused', 'breakthrough', 'grant-confirmed', 'editor-closed',
          'prepared', 'settled-2102', 'city-positive-eco-damage']


def check_grant(states):
    if len(states) != 5:
        raise ProtocolError('Original positive Eco Damage route lost the grant checkpoints')
    original = states[0]['research']
    original_ranks = states[0]['technology_context']['research_ranking']
    for state, (active, marked, ranking, techs) in zip(states, [
            (False, False, 0, [6]), (True, True, 0, [6]), (True, True, 2, [6, 12]),
            (True, True, 4, [6, 12]), (False, True, 4, [6, 12])], strict=True):
        ranks = {**original_ranks, GAIANS: ranking}
        expected = {**original, GAIANS: {**original[GAIANS], 'owned_tech_ids': techs}}
        observed = state['technology_context']
        if (set(ranks) != compute.bloom.ROSTER or state['research'] != expected
                or observed != {'editor_active': active, 'editor_use_marked': marked, 'research_ranking': ranks}):
            raise ProtocolError('Original technology grant failed its actual ownership and native ranking chronology')


def zero_reference(baseline):
    if baseline['repeat'] != 2 or baseline['reference']['profile'] != compute.PROFILE:
        raise ProtocolError('Original positive Eco Damage lacks the repeated zero-damage reference')
    observed = [row for row in baseline['observations'] if row['id'] == 'gaian-original-eco-calculation-control']
    if len(observed) != 1:
        raise ProtocolError('Original positive Eco Damage lacks the matched unmodified research reference')
    checkpoints = observed[0]['output']['checkpoints']
    return [point['state'] for point in checkpoints]


def comparable(state):
    return {key: value for key, value in state.items()
            if key not in {'ecology_presentation', 'ecology_computation_trace', 'positive_ecology_trace', 'technology_context'}}


def check_world(states, reference):
    control = [reference[0]] * 5 + reference[1:]
    for index, (state, zero) in enumerate(zip(states, control, strict=True)):
        expected = deepcopy(comparable(zero))
        if index >= 2:
            expected['research'][GAIANS]['owned_tech_ids'].append(TECH_ID)
        if index >= 6:
            expected['ecology']['cities'][CITY]['damage'] = 1
            expected['ecology']['faction_counters'][GAIANS]['ecology_accumulator'] = 1
        if (comparable(state) != expected
                or {player['id'] for player in state['players']} != compute.bloom.ROSTER):
            raise ProtocolError(f'Original positive Eco Damage world differs outside the verified grant/effect at {POINTS[index]}')
        context = state['technology_context']
        if index >= 4 and (context['editor_active'] or not context['editor_use_marked']
                           or context['research_ranking'][GAIANS] != 4):
            raise ProtocolError('Original ordinary upkeep did not keep the observed technology with the editor closed')


def check_events(events, reference):
    expected = deepcopy(reference[-1]['ecology_computation_trace']['events'])
    for row in expected:
        row['tech_ranking'] = 4
        if row['kind'] in {'minerals-return', 'ecology-entry', 'ecology-return'}:
            row['damage'] = 1
    expected[-1]['ecology_accumulator'] = 1
    if events != expected:
        raise ProtocolError('Original positive Eco Damage call sequence lost its matched computation or final accumulation')


def check_paint(states):
    displays = [states[index]['ecology_presentation'] for index in (1, 2, 3, 7)]
    if any((display['space'], display['size']) != (VIEWPORT_SPACE, [1024, 768]) for display in displays):
        raise ProtocolError('Original positive Eco Damage did not retain viewport-pixel coordinates')
    focused, notice, confirmed, city = [p['elements'] for p in displays]
    if ([row['status']['label'] for row in (focused, confirmed)] != ['DISTANT', 'DISCOVERED']
            or any((row['selected-technology']['label'], row['selected-row']['selected']) != (TECHNOLOGY, True)
                   for row in (focused, confirmed))
            or notice['technology']['label'] != TECHNOLOGY or notice['ok']['label'] != 'OK'
            or [city[key]['label'] for key in ('city-name', 'damage-caption', 'damage-value',
                                               'minerals-intake-and-consumption')]
            != ["GAIA'S LANDING", 'ECO-DAMAGE:', '1', '037 - 000']):
        raise ProtocolError('Original presentation does not confirm the awarded technology and positive Eco Damage')


def normalize(points, fixture, events, baseline):
    if (fixture['grant'] != {'source': 'original-scenario-editor', 'technology_id': TECH_ID, 'technology_name': TECHNOLOGY}
            or fixture['centauri_preserve_installed'] or fixture['population'] != 6
            or fixture['farm_bits'] != compute.FARM_BITS or fixture['common_facilities'] != compute.COMMON_FACILITIES):
        raise ProtocolError('Original positive Eco Damage inputs did not preserve the tested worked-city fixture')
    if ([point['id'] for point in points] != POINTS
            or [point['state']['turn'] for point in points] != [1] * 6 + [2, 2]):
        raise ProtocolError('Original positive Eco Damage lost a checkpoint or its one ordinary turn')
    states = [point['state'] for point in points]
    check_grant(states[:5])
    check_world(states, zero_reference(baseline))
    check_events(events, zero_reference(baseline))
    check_paint(states)
    return {'city': CITY, 'technology_id': TECH_ID, 'baseline_adapter_sha256': baseline['reference']['adapter_sha256'],
            'settled_damage': 1, 'accumulator_after_response': 1, 'events': events}
