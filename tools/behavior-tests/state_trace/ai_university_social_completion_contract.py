"""Validate the original University Social Psych completion and Gaian research presentation."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_university_physics_completion_contract as prior
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-university-social-completion.json'
DOCUMENT = SOURCE.parent / 'ai-university-social-completion-contract.md'
PREFIX_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-ai-university-physics-completion.json'
PREFIX_CASE = 'gaian-original-university-applied-physics-completion'
PROFILE = 'ai-university-social-completion-v1'
FORMERS_NOTICE = "GOVERNOR OF GAIA'S LANDING BUILDS FORMERS."
TECH_NAMES = {**prior.TECH_NAMES, 32: 'Planetary Networks'}
BEFORE, AFTER = [0, 2, 3], [0, 2, 3, 4]
SOCIAL_PSYCH, SUCCESSOR, UNIVERSITY = 4, 32, prior.UNIVERSITY
CITY = prior.CITY
PHASE_PREFIX = ['held', 'prepared', *(f'resolved-{year}' for year in range(2102, 2112))]
ALERTS = ['gaian-breakthrough', 'gaian-research-priorities', 'gaian-biogenetics-monument', 'gaian-monument-gallery']
PRIORITIES = ['EXPLORE: COLONIZATION & POPULATION GROWTH', 'DISCOVER: ADVANCE OF PURE KNOWLEDGE',
              'BUILD: WEALTH AND INFRASTRUCTURE', 'CONQUER: DIRECT MILITARY APPLICATIONS']
RESEARCH = prior.research


def check_locations(state):
    evidence = state['native_entity_locations']
    for domain in ('bases', 'units'):
        expected = {row['id']: [row['x'], row['y']] for row in state[domain]}
        actual = evidence[domain]
        if ({key: value['tile'] for key, value in actual.items()} != expected
                or any(not 0 <= entry['visibility_mask'] <= 255 for entry in actual.values())):
            raise ProtocolError('Original Social Psych lost an all-player entity position or visibility value')
    if any(tile[6] & 2 for tile in state['university_locations'].values()):
        raise ProtocolError('Original Social Psych University positions exceeded their Gaian visibility scope')


def check_map_paint(state, turn):
    expected = {'mission-year': f'MISSION YEAR {2100 + turn}', 'turn-complete': 'TURN COMPLETE',
                'gaia-city': "GAIA'S LANDING"}
    if turn >= 8:
        expected['gaian-unit'] = 'FORMERS'
    if turn == 8:
        expected['gaian-production-notice'] = FORMERS_NOTICE
    paint = state['capital_guard_presentation']
    if ((paint['space'], paint['size']) != (VIEWPORT_SPACE, [1024, 768])
            or {key: val['label'] for key, val in paint['elements'].items()} != expected):
        raise ProtocolError('Original Social Psych campaign lost its measured map, turn or Gaian production UI')


def check_roster(state, turn, units, flags=24):
    roster = prior.prior.guard.bloom.ROSTER
    if (state['turn'] != turn or {row['id'] for row in state['players']} != roster
            or {row['owner'] for row in state['bases']} != roster or {row['owner'] for row in state['units']} != roster
            or set(state['research']) != roster or set(state['ecology']['treasuries']) != roster
            or len(state['bases']) != 7 or len(state['units']) != units or state['terrain']['tile_count'] != 1600):
        raise ProtocolError('Original Social Psych campaign lost an all-player turn projection')
    relation = state['capital_guard_native']['relations']
    if len(relation) != 56 or any(relation[key] != flags for key in ('1:2', '2:1')):
        raise ProtocolError('Original Social Psych campaign changed the declared relationship context')
    check_locations(state)


def check_research_rows(rows):
    shape = prior.completion
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('kind'), str):
            raise ProtocolError('Malformed original Social Psych research event')
        extras = shape.EVENT_FIELDS.get(row['kind'])
        if (extras is None or set(row) != shape.CORE | extras or (row['turn'], row['active']) != (11, 3)
                or not isinstance(row['owned'], list) or any(type(tech) is not int for tech in row['owned'])
                or any(type(value) is not int for key, value in row.items() if key not in {'kind', 'owned'})):
            raise ProtocolError('Malformed original Social Psych research event')
    if [row['kind'] for row in rows] != list(shape.EVENT_FIELDS):
        raise ProtocolError('Original Social Psych research call chronology differed')


def check_research(rows, before, after, names):
    check_research_rows(rows)
    entry, threshold = rows[:2]
    raw_research = prior.completion.research
    if (names != TECH_NAMES or ([entry['x'], entry['y']], entry['contribution'], threshold['required']) != (CITY, 3, 10)
            or raw_research(entry) != before['research'][UNIVERSITY] or raw_research(entry) != RESEARCH(BEFORE, SOCIAL_PSYCH, 9)
            or any(raw_research(row) != RESEARCH(BEFORE, SOCIAL_PSYCH, 12) for row in rows[1:3])):
        raise ProtocolError('Original Social Psych contribution or runtime threshold differs')
    if (any(row['tech'] != SOCIAL_PSYCH for row in rows[3:6]) or rows[6]['result'] != SOCIAL_PSYCH
            or raw_research(rows[3]) != RESEARCH(BEFORE, -1, 12)
            or any(raw_research(row) != RESEARCH(AFTER, -1, 12) for row in rows[4:7])):
        raise ProtocolError('Original Social Psych award disagrees with the verified native ownership write')
    successor = RESEARCH(AFTER, SUCCESSOR, 0)
    if (any(raw_research(row) != RESEARCH(AFTER, -1, 0) for row in rows[7:9])
            or rows[9]['result'] != SUCCESSOR or any(raw_research(row) != successor for row in rows[9:])
            or after['research'][UNIVERSITY] != successor):
        raise ProtocolError('Original Social Psych lost its labs reset or verified Planetary Networks successor')
    base, = [row for row in before['bases'] if row['owner'] == UNIVERSITY and [row['x'], row['y']] == CITY]
    if not any(row['id'] == base['id'] for row in after['bases']):
        raise ProtocolError('Original Social Psych completion lost its native base identity')
    return base['id']


def check_alerts(states, settled):
    expected_controls = [
        {'headline': 'OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!', 'technology': 'BIOGENETICS', 'ok': 'OK'},
        {'caption': 'CONFIRM RESEARCH PRIORITIES', 'ok': 'OK', **{f'priority-{i}': label for i, label in enumerate(PRIORITIES)}},
        {'headline': 'GAIAN SCIENTISTS DISCOVER BIOGENETICS', 'back': 'BACK'},
        {'close': 'CLOSE'},
    ]
    for index, (state, labels) in enumerate(zip(states, expected_controls, strict=True)):
        check_roster(state, 12, 10)
        view = state['gaian_research_presentation']
        if ((view['space'], view['size']) != (VIEWPORT_SPACE, [1024, 768])
                or {key: row['label'] for key, row in view['elements'].items()} != labels):
            raise ProtocolError('Original Social Psych round lost the verified Gaian Biogenetics presentation')
        expected_gaia = RESEARCH([0, 6], -1 if index < 2 else 5, 8)
        if (state['research'][UNIVERSITY] != RESEARCH(AFTER, SUCCESSOR, 0)
                or state['research']['player:1'] != expected_gaia
                or state['capital_guard_native']['camera'] != {'zoom_factor': 0, 'target_tile': [19, 67]}):
            raise ProtocolError('Original Gaian research alert disagrees with the independently read research owners and camera')
    priorities = states[1]['gaian_research_presentation']['elements']
    if ([priorities[f'priority-{i}']['checked'] for i in range(4)] != [True, False, False, False]
            or settled['research']['player:1'] != RESEARCH([0, 6], 5, 0)
            or settled['capital_guard_native']['camera'] != {'zoom_factor': 0, 'target_tile': [19, 71]}):
        raise ProtocolError('Original Gaian priorities or return camera did not reach its observed state')


def normalize(points, fixture, rows, names):
    if ([point['id'] for point in points] != PHASE_PREFIX + ALERTS + ['resolved-2112']
            or (fixture['profile'], fixture['prior_case'], fixture['bilateral_flags'], fixture['target'], fixture['completion_turn'])
            != (PROFILE, PREFIX_CASE, 24, SOCIAL_PSYCH, 12)):
        raise ProtocolError('Original Social Psych route differs from the declared two-faction observation')
    states = {point['id']: point['state'] for point in points}
    for identity in PHASE_PREFIX + ['resolved-2112']:
        state = states[identity]
        turn = 1 if identity in ('held', 'prepared') else int(identity[-2:])
        count = 7 if turn < 5 else 8 if turn < 8 else 9 if turn == 8 else 10
        check_roster(state, turn, count, flags=0 if identity == 'held' else 24)
        if identity != 'prepared':
            check_map_paint(state, turn)
    for turn, labs in zip(range(7, 12), (0, 2, 4, 7, 9), strict=True):
        if states[f'resolved-{2100 + turn}']['research'][UNIVERSITY] != RESEARCH(BEFORE, SOCIAL_PSYCH, labs):
            raise ProtocolError('Original Social Psych did not retain its observed intervening labs progression')
    before, after = states['resolved-2111'], states['resolved-2112']
    check_alerts([states[identity] for identity in ALERTS], after)
    base = check_research(rows, before, after, names)
    return {'base': base, 'base_tile': CITY, 'required_labs': 10, 'remaining_at_entry': 1,
            'base_labs_contribution': 3, 'accumulated_at_threshold': 12, 'labs_above_requirement_at_threshold': 2,
            'events': prior.semantic_events(rows, names)}
