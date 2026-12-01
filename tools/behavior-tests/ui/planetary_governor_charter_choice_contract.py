"""Guard the original human Governor's Charter decision and visible policy state."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-governor-charter-choice.json'
DOCUMENT = SOURCE.parent / 'planetary-governor-charter-choice.md'
PREFIX = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-governor-cooldown.json'
ALGORITHM = 'ui.planetary_governor_charter_choice.v1'
STEPS = ('cast', 'acknowledge-result', 'reopen-agenda')
SEATS = ('morgan', 'yang', 'zakharov', 'deirdre', 'santiago', 'miriam', 'lal')
MARKS = {-1: 'YEA', -2: 'NAY', -3: 'ABSTAIN'}
DECISIONS = {'yea': (-1, 1), 'veto': (-2, -1)}
OUTCOMES = {'yea': ('MEASURE PASSES', (0, 255, 0)), 'veto': ('MEASURE FAILS', (255, 0, 0))}
AGENDA_TERMS = {
    'yea': ('REINSTATE U.N. CHARTER', 'ATROCITY PROHIBITIONS RETURN'),
    'veto': ('REPEAL U.N. CHARTER', 'ATROCITY PROHIBITIONS LIFTED'),
}


def expected_election(before, choice):
    player_vote, outcome = DECISIONS[choice]
    expected = deepcopy(before)
    expected['faction_votes'][0] = player_vote
    expected['outcome_code'] = outcome
    return expected


def check_decision(cast, opening, choice):
    paint, native = cast['paint'], cast['native']
    baseline = opening['paint']
    expected = expected_election(opening['election'], choice)
    notice = paint['outcome']
    if (cast['election'] != expected or paint['motion'] != baseline['motion'] or paint['effect'] != baseline['effect']
            or notice['text'] != OUTCOMES[choice][0] or not council.inside(notice['glyph_bounds'], notice['frame'])):
        raise ProtocolError('Original Governor Charter outcome or native vote differs')
    votes = expected['faction_votes']
    if (paint['tally']['yea']['text'] != f'YEA: {votes.count(-1)}'
            or paint['tally']['nay']['text'] != f'NAY: {votes.count(-2)}'):
        raise ProtocolError('Original Governor Charter displayed resolution tally differs')
    if (set(native['buttons']) != {'ok'} or set(paint['buttons']) != {'ok'}
            or native['buttons']['ok']['viewport_bounds'] != paint['buttons']['ok']
            or not native['buttons']['ok']['subtree_visible']):
        raise ProtocolError('Original Governor Charter resolution acknowledgment differs')
    if [seat['id'] for seat in paint['seats']] != list(SEATS):
        raise ProtocolError('Original Governor Charter resolved seat order differs')
    for seat, old in zip(paint['seats'], baseline['seats'], strict=True):
        if ({key: value for key, value in seat.items() if key != 'choice'}
                != {key: value for key, value in old.items() if key != 'choice'}):
            raise ProtocolError('Original Governor Charter resolution seat arrangement differs')
        slot = council.LEADERS.index(seat['id'])
        mark = seat['choice']
        if (mark['text'] != MARKS[votes[slot]] or not council.inside(mark['bounds'], seat['bounds'])
                or not council.inside(mark['glyph_bounds'], mark['bounds'])):
            raise ProtocolError('Original Governor Charter resolution seat vote differs')


def check_reopened_agenda(point, opening_agenda, choice):
    native, paint = point['native'], point['paint']
    nodes = dip.registry(native['popup_widgets'], 'protocol-director')
    expected_label, expected_effect = AGENDA_TERMS[choice]
    if (native['native_list'] != {'count': 3, 'selected': 0}
            or set(nodes) != {'protocol-director', 'cancel', 'ok', 'agenda-list'}
            or not all(row['subtree_visible'] for row in nodes.values())
            or paint['choices'][:2] != opening_agenda['paint']['choices'][:2]
            or paint['buttons'] != opening_agenda['paint']['buttons']
            or paint['caption'] != opening_agenda['paint']['caption']
            or any(nodes[name]['viewport_bounds'] != bounds for name, bounds in paint['buttons'].items())):
        raise ProtocolError('Original Governor Charter reopened agenda controls differ')
    policy = paint['choices'][2]
    if ((policy['label'], policy['effect']) != (expected_label, expected_effect)
            or policy['highlighted'] or policy['bounds'] != opening_agenda['paint']['choices'][2]['bounds']
            or not council.inside(policy['glyph_bounds'], policy['bounds'])
            or not council.inside(policy['effect_glyph_bounds'], policy['bounds'])):
        raise ProtocolError('Original Governor Charter post-decision policy row differs')


def validate_output(output, prefix, choice):
    opening = prefix['trace'][-1]
    trace = output['trace']
    if (choice not in DECISIONS or [point['id'] for point in trace] != list(STEPS)
            or (output['size'], output['space']) != (prefix['size'], prefix['space'])
            or output['opening_sha256'] != council.stamp(prefix) or output['opening_ballot'] != opening
            or output['rules_before_choice'] != 6670):
        raise ProtocolError('Original Governor Charter choice did not use the frozen full prefix')
    initial = opening['election']
    if (initial['governor'], initial['proposal_code'], initial['outcome_code'], initial['faction_votes']) != (
        1, 8, 0, [0, -1, -3, -2, -1, -1, -2]
    ):
        raise ProtocolError('Original Governor Charter choice begins on the wrong native tally')
    cast, returned, agenda = trace
    resolved = expected_election(initial, choice)
    for index, point in enumerate(trace):
        world = point['world']
        validate_state(world, point['id'])
        expected_world = deepcopy(opening['world'])
        expected_world['diplomacy']['modal'] = int(index != 1)
        if (world != expected_world or point['map_census'] != opening['map_census']
                or point['setup_rules_word'] != output['rules_before_choice']):
            raise ProtocolError('Original Governor Charter choice changed an observed faction, map or standard rule')
        if point['election'] != resolved or point['council_window']['subtree_visible'] is not (index == 0):
            raise ProtocolError('Original Governor Charter retained outcome or board visibility differs')
    check_decision(cast, opening, choice)
    if (returned['paint']['mission_year']['label'] != 'MISSION YEAR 2111'
            or returned['paint']['displayed_energy']['value'] != returned['world']['diplomacy']['relationships']['player:1']['energy']
            or not returned['native']['commlink_widgets']):
        raise ProtocolError('Original Governor Charter result did not return to the same-year Commlink')
    check_reopened_agenda(agenda, prefix['trace'][-3], choice)
