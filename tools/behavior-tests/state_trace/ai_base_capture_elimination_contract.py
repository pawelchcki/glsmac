"""Validate the paired original base capture outcome with faction restart disabled."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_base_capture_contract as base
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ai-base-capture-elimination.json'
BASELINE = SOURCE.with_name('observations') / 'smacx-gog-2.0-ai-base-capture.json'
RULE_ROW = 5
TOGGLE_CLICK = (362, 437)
OK_CLICK = (679, 738)
NOTICE_OK_CLICK = (510, 431)
LABELS = ['held', 'prepared', 'capture-entry', 'university-eliminated', 'capture-return', 'year-2102', 'year-2103']


def contains(bounds, click):
    x1, y1, x2, y2 = bounds
    return x1 <= click[0] < x2 and y1 <= click[1] < y2


def validate_rule(projection):
    before, after = projection['before'], projection['after']
    rows = before['checked_rows']
    if len(rows) != 18 or rows[RULE_ROW] is not False or after['checked_rows'] != [*rows[:RULE_ROW], True, *rows[RULE_ROW + 1:]]:
        raise ProtocolError('Original rule panel changed another checkbox or failed to enable Do or Die')
    for checked, panel in enumerate((before, after)):
        row = panel['do-or-die']
        if ((panel['space'], panel['size'], panel['title']) != (VIEWPORT_SPACE, [1024, 768], 'CUSTOMIZE GAME RULES')
                or row['checked'] is not bool(checked) or not row['label'].startswith('DO OR DIE:')
                or not contains(row['checkbox_bounds'], TOGGLE_CLICK)
                or panel['ok']['label'] != 'OK' or not contains(panel['ok']['bounds'], OK_CLICK)):
            raise ProtocolError('Original Do or Die confirmation missed its measured setup controls')


def baseline_points(record):
    recorded = record['observations']
    if record['repeat'] != 2 or len(recorded) != 1 or recorded[0]['id'] != 'gaian-citizen-hive-captures-university-base':
        raise ProtocolError('Original elimination requires the frozen repeat-backed restart control')
    points = recorded[0]['output']['checkpoints']
    if [row['id'] for row in points] != base.LABELS:
        raise ProtocolError('Original restart control checkpoint order changed')
    return points


def baseline_world(record):
    return [row['state'] for row in baseline_points(record)]


def game_world(state):
    return {key: value for key, value in state.items()
            if key not in ('rule_editor', 'restart_dialog', 'elimination_dialog', 'capture_event', 'capture_trace', 'elimination_trace')}


def check_paired_worlds(points, baseline):
    snapshots = baseline_world(baseline)
    for index, (point, control) in enumerate(zip(points, snapshots, strict=True)):
        state = point['state']
        expected = deepcopy(game_world(control))
        context = expected['capture_context']
        context['rules_bits'] |= 1
        if index >= 3:
            university = next(player for player in expected['players'] if player['id'] == base.UNIVERSITY)
            university['alive'] = False
            expected['units'] = [unit for unit in expected['units'] if unit['owner'] != base.UNIVERSITY]
            context['tiles'][-1] = snapshots[0]['capture_context']['tiles'][-1]
        if index >= 5:
            expected['research'][base.UNIVERSITY] = snapshots[0]['research'][base.UNIVERSITY]
            prior = {tuple(row[:2]): row[2] for row in snapshots[4]['capture_context']['relations']}
            for row in context['relations']:
                if row[:2] in ([2, 3], [3, 2], [3, 4], [4, 3]):
                    row[2] = prior[tuple(row[:2])]
        if index == 6:
            expected['research']['player:5']['target_id'] = 4
            expected['research']['player:7']['target_id'] = 6
        if game_world(state) != expected:
            raise ProtocolError(f"Original Do or Die world differed beyond the observed restart comparison at {point['id']}")
        if {p['id'] for p in state['players']} != base.ROSTER or len(state['capture_context']['relations']) != 56:
            raise ProtocolError('Original no-restart world lost a faction slot or a directed relationship')


def check_notice(notice, baseline_notice):
    if (notice['space'], notice['size']) != (VIEWPORT_SPACE, [1024, 768]):
        raise ProtocolError('Original permanent elimination notice used a different viewport')
    elements = notice['elements']
    if set(elements) != set(baseline_notice['elements']) or [elements[key]['label'] for key in ('report-line-1', 'report-line-2')] != [
        'THE HIVE HAS ERADICATED THE UNIVERSITY! PROVOST ZAKHAROV HAS', 'BEEN CAPTURED AND INTERROGATED.',
    ]:
        raise ProtocolError('Original permanent elimination message did not identify the captured leader')
    for key in ('caption', 'illustration', 'ok'):
        if elements[key] != baseline_notice['elements'][key]:
            raise ProtocolError('Original permanent elimination frame or control disagreed with the paired layout')
    for key in ('report-line-1', 'report-line-2'):
        bounds = elements[key]['bounds']
        if not (0 <= bounds[0] < bounds[2] <= 1024 and 0 <= bounds[1] < bounds[3] <= 768
                and bounds != baseline_notice['elements'][key]['bounds']):
            raise ProtocolError('Original permanent elimination glyph extent is not independently established')


def check_events(points, events, baseline):
    control = baseline_world(baseline)[-1]['capture_trace']['capture_events']
    expected = control[:2] + [dict(control[2], unit_count=6, alive_mask=247)]
    expected.extend(dict(row, unit_count=6) for row in control[3:] if row['faction'] != 3)
    if events != expected:
        raise ProtocolError('Original Do or Die native outcome changed its capture bracket or skipped enemy turns')
    for point, event in ((points[2], events[1]), (points[4], events[2])):
        state = point['state']
        if (events[state['capture_event']['event_index']] != event
                or any(event[key] != value for key, value in base.economics_for(state, base.city_at_target(state)).items())):
            raise ProtocolError('Original Do or Die capture edge disagreed with its native city and economy snapshot')


def normalize(points, fixture, events, baseline):
    if ([point['id'] for point in points] != LABELS
            or [point['state']['turn'] for point in points] != [1, 1, 1, 1, 1, 2, 3]):
        raise ProtocolError('Original Do or Die route missed a declared calendar or elimination phase')
    if fixture['startup_rule'] != {'label': 'Do or Die', 'enabled': True, 'toggle': list(TOGGLE_CLICK), 'confirm': list(OK_CLICK)}:
        raise ProtocolError('Original Do or Die trace requires the declared setup rule inputs')
    validate_rule(points[0]['state']['rule_editor'])
    base.expected_stage(game_world(points[0]['state']), points[1]['state'], fixture)
    check_paired_worlds(points, baseline)
    check_notice(points[3]['state']['elimination_dialog'], baseline_world(baseline)[3]['restart_dialog'])
    if game_world(points[3]['state']) != game_world(points[4]['state']):
        raise ProtocolError('Original elimination acknowledgment changed the observed world during transfer return')
    check_events(points, events, baseline)
    return {'baseline_adapter_sha256': baseline['reference']['adapter_sha256'], 'eliminated_slot': 3,
            'target_tile': base.TARGET, 'capture_events': events}
