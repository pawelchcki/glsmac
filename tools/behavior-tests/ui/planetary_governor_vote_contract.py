"""Original Governor vote, tally, and completed outcome evidence."""

from copy import deepcopy

from protocol import ProtocolError
from ui import planetary_council_locations_contract as council, spatial


ALGORITHM = 'ui.planetary_governor_vote.v1'
SIZE = council.SIZE
STEPS = ('open-vote', 'select-deirdre', 'cast-vote', 'close-result')
CANDIDATES = ('abstain', *council.LEADERS)
RESULT_SEATS = ('deirdre', 'yang', 'zakharov', 'lal', 'santiago', 'miriam', 'morgan')
VOTES_BEFORE = [0, 2, 3, 4, 5, 6, 7]
VOTES_AFTER = [1, 2, 3, 4, 5, 6, 7]
WEIGHTS = [1, 1, 1, 1, 1, 1, 2]


def election_state(result):
    return {'governor': 7 if result else -1, 'proposal_code': 0, 'candidate_slot': 7 if result else 1,
            'outcome_code': 1 if result else 0, 'previous_governor': -1,
            'faction_votes': VOTES_AFTER if result else VOTES_BEFORE, 'vote_weights': WEIGHTS,
            'pending': 0, 'proposal_slots': [0] * 8, 'vote_slots': [0] * 8}


def check_picker(paint, selected):
    if paint['caption'] != 'ELIGIBLE CANDIDATES' or set(paint['frames']) != {'caption', 'emblem', 'message'}:
        raise ProtocolError('Original Governor candidate picker frames are incomplete')
    entries = paint['choices']
    if [row['id'] for row in entries] != list(CANDIDATES) or set(paint['buttons']) != {'ok', 'cancel'}:
        raise ProtocolError('Original Governor candidate picker choices or actions are incomplete')
    if any(not council.inside(bounds) for bounds in [*paint['frames'].values(), *paint['buttons'].values()]):
        raise ProtocolError('Original Governor candidate picker frame or action is outside the viewport')
    for index, row in enumerate(entries):
        if (row['index'] != index or row['highlighted'] is not (index == selected)
                or not council.inside(row['bounds']) or not council.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original Governor ballot choice position or selection differs')


def validate_output(output, reference):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Governor vote requires its declared viewport')
    expected_prefix = [{'id': row['id'], 'sha256': council.stamp(row)} for row in reference['trace']]
    if output['shared_prefix'] != expected_prefix or output['ballot'] != reference['trace'][-1]:
        raise ProtocolError('Original Governor vote shared Council prefix differs')
    if output['ballot_election'] != election_state(False):
        raise ProtocolError('Original Governor vote starting native ballot differs')
    points = output['trace']
    if [point['id'] for point in points] != list(STEPS):
        raise ProtocolError('Original Governor election does not reach the declared result and map')
    expected_world = reference['ballot_state']
    for index, (point, modal) in enumerate(zip(points, (2, 2, 1, 0), strict=True)):
        state = dict(expected_world, diplomacy=dict(expected_world['diplomacy'], modal=modal))
        if point['state_sha256'] != council.stamp(state) or point['election'] != election_state(index >= 2):
            raise ProtocolError('Original Governor vote changes the tally or unexpected all-player state')
        root = point['council_window']
        if (root['viewport_bounds'] != output['ballot']['council_window']['viewport_bounds']
                or root['child_count'] or root['subtree_visible'] is not (index < 3)):
            raise ProtocolError('Original Governor vote retained native window geometry differs')
        if index < 3 and point['returned_commlink'] is not None:
            raise ProtocolError('Original Governor ballot exposed the map Commlink prematurely')
        if index < 2:
            check_picker(point['paint'], index)
            if point['result_button'] is not None:
                raise ProtocolError('Original Governor result action appeared before a vote')
        elif index == 2:
            paint = point['paint']
            if paint['outcome']['text'] != 'LAL ELECTED' or not council.inside(paint['outcome']['glyph_bounds'], paint['outcome']['frame']):
                raise ProtocolError('Original Governor rendered election outcome differs')
            if (point['result_button']['parent'] != 'lower-hud' or not point['result_button']['subtree_visible']
                    or point['result_button']['viewport_bounds'] != paint['ok']):
                raise ProtocolError('Original Governor result OK paint differs from its native widget')
            if [seat['id'] for seat in paint['seats']] != list(RESULT_SEATS) or any(
                    not council.inside(seat['bounds'], root['viewport_bounds']) for seat in paint['seats']):
                raise ProtocolError('Original Governor result seat locations are incomplete')
        else:
            if output['returned_state'] != state or point['result_button'] is not None or point['paint'] != {
                    'commlink_button': [908, 533, 1014, 547]}:
                raise ProtocolError('Original Governor result did not close to the observed map state')
            contacts = point['returned_commlink']
            council.check_contact_paint(contacts, council.CONTACTS)
            if contacts['focused_widget'] != {'id': 'detail-map-control', 'parent': 'lower-hud',
                                               'viewport_bounds': [960, 725, 1014, 757]}:
                raise ProtocolError('Original Governor result map focus differs')
    initial, selected = (point['paint']['choices'] for point in points[:2])
    without_highlight = lambda row: {key: value for key, value in row.items() if key != 'highlighted'}
    if [without_highlight(row) for row in initial] != [without_highlight(row) for row in selected]:
        raise ProtocolError('Original Governor choices changed geometry when focus moved')
