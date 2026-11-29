"""Guard the original Global Trade Pact refusal and faction-counted tally."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_supreme_leader_vote_contract as vote
from ui import spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-global-trade-vote.json'
DOCUMENT = SOURCE.parent / 'planetary-global-trade-vote.md'
ALGORITHM = 'ui.planetary_global_trade_vote.v1'
SIZE = council.SIZE
STEPS = ('initial', 'open-commlink', 'open-agenda', 'highlight-trade-pact', 'open-ballot', 'cast-yea', 'close-result')
MODALS = (0, 0, 1, 1, 1, 1, 0)
FIXTURE = {'council_reference': vote.PRIOR_CASE, 'gaian_known_contacts': list(range(2, 8)),
           'gaian_added_technology': 'PlaEcon'}
MOTIONS = ('ELECT PLANETARY GOVERNOR', 'GLOBAL TRADE PACT')
AGENDA_EFFECTS = ('NEW GOVERNOR', 'COMMERCE RATES')
TITLES = ('LADY', 'CHAIRMAN', 'PROVOST', 'CEO', 'COLONEL', 'SISTER', 'BROTHER')
VOTES = ('NAY', 'NAY', 'ABSTAIN', 'NAY', 'NAY', 'NAY')


def election_state(result):
    native = vote.expected_election(result)
    native.update(proposal_code=3, faction_votes=[-1 if result else 0, -2, -2, -3, -2, -2, -2])
    return native


def check_agenda(point, selected):
    native, paint = point['native'], point['paint']
    widgets = dip.registry(native['popup_widgets'], 'protocol-director')
    bounds = widgets['protocol-director']['viewport_bounds']
    if (native['native_list'] != {'count': 2, 'selected': selected}
            or set(widgets) != {'protocol-director', 'agenda-list', 'cancel', 'ok'}
            or not all(row['subtree_visible'] for row in widgets.values())
            or bounds != [150, 255, 905, 555]
            or paint['caption']['text'] != 'PROTOCOL DIRECTOR'
            or set(paint['buttons']) != {'ok', 'cancel'}
            or set(paint['frames']) != {'caption', 'emblem', 'message'}
            or any(not council.inside(frame, bounds) for frame in paint['frames'].values())
            or any(widgets[name]['viewport_bounds'] != row for name, row in paint['buttons'].items())):
        raise ProtocolError('Original trade agenda native or painted controls differ')
    if [row['label'] for row in paint['choices']] != list(MOTIONS):
        raise ProtocolError('Original trade agenda motions differ')
    for index, row in enumerate(paint['choices']):
        if (row['index'] != index or row['highlighted'] != (index == selected)
                or row['effect_fragment'] != AGENDA_EFFECTS[index]
                or not council.inside(row['bounds'], widgets['agenda-list']['viewport_bounds'])
                or not council.inside(row['glyph_bounds'], row['bounds'])
                or not council.inside(row['effect_glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original trade agenda row geometry or highlight differs')


def check_ballot(point, result):
    native, paint = point['native'], point['paint']
    if native['election'] != election_state(result):
        raise ProtocolError('Original trade native votes or disposition differ')
    root = native['council_window']
    if (root['viewport_bounds'] != [122, 160, 934, 555] or not root['subtree_visible']
            or paint['proposal']['text'] != 'PROPOSAL' or paint['motion']['text'] != MOTIONS[1]
            or paint['description']['text'] != 'COMMERCE RATES DOUBLED'):
        raise ProtocolError('Original trade proposal board or text differs')
    votes = native['election']['faction_votes']
    if (paint['tally']['yea']['text'] != f'YEA: {votes.count(-1)}'
            or paint['tally']['nay']['text'] != f'NAY: {votes.count(-2)}'
            or sum(weight for weight, choice in zip(vote.WEIGHTS, votes, strict=True) if choice == -2) != 6):
        raise ProtocolError('Original trade displayed faction tally differs from the measured votes')
    ordinary = {'abstain': 0, 'nay': 1, 'yea': 2}
    choices = {'ok': 0} if result else ordinary
    if (set(native['buttons']) != set(choices) or set(paint['buttons']) != set(choices)
            or native['focused_button'] is not None
            or any(row['parent'] != 'lower-hud' or not row['subtree_visible']
                   or row['viewport_bounds'] != paint['buttons'][name] or row['registry_index'] != choices[name]
                   for name, row in native['buttons'].items())):
        raise ProtocolError('Original trade native vote or result buttons differ')
    if [seat['id'] for seat in paint['seats']] != list(council.LEADERS):
        raise ProtocolError('Original trade faction seats differ')
    for index, (seat, expected) in enumerate(zip(paint['seats'], ('YEA' if result else None, *VOTES), strict=True)):
        mark = seat['choice']
        if ((mark['label'] if mark else None) != expected or seat['weight_glyphs'] is not None
                or seat['title']['text'] != TITLES[index] or seat['surname']['text'] != seat['id'].upper()
                or not council.inside(seat['bounds'], root['viewport_bounds'])
                or any(not council.inside(area, seat['bounds'])
                       for area in (seat['portrait'], seat['emblem'], seat['title']['glyph_bounds'],
                                    seat['surname']['glyph_bounds']))
                or mark is not None and (not council.inside(mark['bounds'], seat['bounds'])
                                         or not council.inside(mark['glyph_bounds'], mark['bounds']))):
            raise ProtocolError('Original trade painted seat vote, weights or geometry differ')
    notice = paint['outcome']
    if result:
        if (notice is None or notice['text'] != 'MEASURE FAILS'
                or not council.inside(notice['glyph_bounds'], notice['frame'])
                or not council.inside(notice['frame'], root['viewport_bounds'])):
            raise ProtocolError('Original trade rejection notice differs')
    elif notice is not None:
        raise ProtocolError('Original trade rejection appears before the human casts')


def validate_output(output, reference, fixture):
    points = output['trace']
    if ((output['space'], output['size']) != (spatial.VIEWPORT_SPACE, SIZE) or fixture != FIXTURE
            or [point['id'] for point in points] != list(STEPS)):
        raise ProtocolError('Original trade vote fixture or route differs')
    map_census = points[0]['map_census']
    if map_census['tile_count'] != 1600 or len(map_census['visible_tile_count_by_player']) != 7:
        raise ProtocolError('Original trade map census omitted a faction or tile')
    for index, (point, modal) in enumerate(zip(points, MODALS, strict=True)):
        expected = deepcopy(reference['baseline'] if index < 4 else reference['ballot_state'])
        expected['research']['player:1']['owned_tech_ids'].append(61)
        expected['diplomacy']['modal'] = modal
        validate_state(point['world'], point['id'])
        if point['world'] != expected or point['map_census'] != map_census:
            raise ProtocolError(f"Original trade vote changed an all-player or map field at {point['id']}")
    for index in (1, 6):
        point = points[index]
        panel = {'commlink_widgets': point['native']['commlink_widgets'], 'commlink_paint': point['paint']['commlink']}
        council.check_contact_paint(panel, council.CONTACTS)
        if point['paint']['map']['commlink_button'] != [908, 533, 1014, 547]:
            raise ProtocolError('Original trade vote Commlink position differs')
    for index in (2, 3):
        check_agenda(points[index], index - 2)
    check_ballot(points[4], False)
    check_ballot(points[5], True)
    close = points[-1]
    if (close['native']['election'] != points[5]['native']['election']
            or close['native']['council_window']['subtree_visible']
            or close['native']['council_window']['viewport_bounds'] != points[5]['native']['council_window']['viewport_bounds']
            or close['native']['focused_widget']['id'] != 'detail-map-control'
            or close['paint'] != points[1]['paint']):
        raise ProtocolError('Original trade result did not retain its tally and restore the Commlink')
