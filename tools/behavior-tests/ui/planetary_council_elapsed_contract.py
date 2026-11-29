"""Guard a real elapsed non-election Council interval in the original game."""

from pathlib import Path
import re

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import planetary_council_cooldown_contract as recall
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-council-elapsed.json'
DOCUMENT = SOURCE.parent / 'planetary-council-elapsed.md'
INCOMING_RECORD = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-incoming-governor.json'
ALGORITHM = 'ui.planetary_council_elapsed.v1'
SIZE = trade.SIZE
YEARS = tuple(range(2103, 2122))
OWNERS = [f'player:{owner}' for owner in range(1, 8)]
BOUNDARY = ('2120-commlink', '2120-agenda', '2120-selected', '2120-notice', '2120-acknowledged',
            '2121-commlink', '2121-agenda', '2121-selected', '2121-ballot')
DISMISSALS = {
    2105: ('research-priorities',),
    2112: ('biogenetics', 'research-priorities', 'biogenetics-chronicle', 'biogenetics-memorial'),
    2119: ('doctrine-mobility', 'unit-design-offer'),
}
SEAT_TITLES = dict(zip(council.LEADERS, trade.TITLES, strict=True))
BALLOT_CHOICES = (None, 'NAY', 'NAY', 'NAY', 'NAY', 'NAY', 'YEA')
VIEWPORT = [0, 0, *SIZE]


def check_calendar(journal, election):
    if [entry['year'] for entry in journal] != list(YEARS):
        raise ProtocolError('Original Council calendar skipped an ordinary turn')
    for row in journal:
        year = row['year']
        if (row['turn'] != year - 2100 or row['paint']['mission_year']['label'] != f'MISSION YEAR {year}'
                or row['election'] != election or re.fullmatch(r'[a-f0-9]{64}', row['state_sha256']) is None
                or not council.inside(row['turn_button'], VIEWPORT)
                or row['map_census']['tile_count'] != 1600
                or len(row['map_census']['visible_tile_count_by_player']) != 7
                or [actor['owner'] for actor in row['actors']] != OWNERS
                or row['paint']['displayed_energy']['value'] != row['actors'][0]['energy']):
            raise ProtocolError(f'Original settled Council calendar evidence differs at MY{year}')
        if ([entry['id'] for entry in row['prompts']] != list(DISMISSALS.get(year, ()))
                or any(not council.inside(prompt['paint']['control']['bounds'], VIEWPORT) for prompt in row['prompts'])):
            raise ProtocolError(f'Original elapsed prompt dismissals differ at MY{year}')


def check_ballot(point, original_election):
    native, paint, root = point['native'], point['paint'], point['council_window']
    expected = dict(original_election, proposal_code=3, candidate_slot=1, outcome_code=0, previous_governor=7,
                    faction_votes=[0, -2, -2, -1, -2, -2, -2])
    if (point['election'] != expected or not root['subtree_visible']
            or paint['motion']['text'] != 'GLOBAL TRADE PACT' or paint['effect']['text'] != 'COMMERCE RATES DOUBLED'
            or paint['tally']['yea']['text'] != 'YEA: 1' or paint['tally']['nay']['text'] != 'NAY: 5'):
        raise ProtocolError('Original Council did not reach the uncast at-threshold Trade ballot')
    if (set(native['buttons']) != {'yea', 'nay', 'abstain'} or set(native['buttons']) != set(paint['buttons'])
            or any(button['viewport_bounds'] != paint['buttons'][name] or not button['subtree_visible']
                   for name, button in native['buttons'].items())):
        raise ProtocolError('Original elapsed Council native or painted vote buttons differ')
    order = ('deirdre', 'yang', 'zakharov', 'lal', 'santiago', 'miriam', 'morgan')
    if [seat['id'] for seat in paint['seats']] != list(order):
        raise ProtocolError('Original elapsed Council governor-centered seat order differs')
    for seat, choice in zip(paint['seats'], BALLOT_CHOICES, strict=True):
        mark = seat['choice']
        if ((mark['label'] if mark else None) != choice
                or not council.inside(seat['bounds'], root['viewport_bounds'])
                or any(not council.inside(element, seat['bounds']) for element in (seat['portrait'], seat['emblem'],
                                                                                 seat['title']['glyph_bounds'],
                                                                                 seat['surname']['glyph_bounds']))
                or mark is not None and not council.inside(mark['bounds'], seat['bounds'])):
            raise ProtocolError('Original elapsed Council painted faction vote or seat geometry differs')


def validate_output(output, prior):
    original_election = prior['trace'][-1]['native']['election']
    if ((output['size'], output['space']) != (prior['size'], prior['space'])
            or output['incoming_sha256'] != council.stamp(prior)):
        raise ProtocolError('Original elapsed Council opening or viewport differs')
    check_calendar(output['calendar'], original_election)
    points = output['boundary']
    if [point['id'] for point in points] != list(BOUNDARY):
        raise ProtocolError('Original Council elapsed boundary checkpoints differ')
    for index, point in enumerate(points):
        world = point['world']
        year = 2120 if index < 5 else 2121
        validate_state(world, point['id'])
        if (world['turn'] != year - 2100 or world['players'] != prior['trace'][-1]['world']['players']
                or point['map_census'] != output['calendar'][year - YEARS[0]]['map_census']
                or world['diplomacy']['session']):
            raise ProtocolError(f"Original elapsed Council changed the measured world at {point['id']}")
        if index < 8 and (point['election'] != original_election or point['council_window']['subtree_visible']):
            raise ProtocolError(f"Original prior election tally was replaced too early at {point['id']}")
    for index in (1, 2, 6, 7):
        trade.check_agenda(points[index], int(index in (2, 7)))
    notice = points[3]
    recall.check_notice({'native': notice['native'], 'paint': notice['paint']})
    if points[4]['paint'] != points[0]['paint'] or points[4]['world'] != points[0]['world']:
        raise ProtocolError('Original elapsed Council blocked retry did not restore the same-year Commlink')
    check_ballot(points[-1], original_election)
