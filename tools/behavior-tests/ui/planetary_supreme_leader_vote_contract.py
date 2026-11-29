"""Guard the original affirmative Supreme Leader vote and failure result."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-supreme-leader-vote.json'
DOCUMENT = SOURCE.parent / 'planetary-supreme-leader-vote.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-council-locations.json'
PRIOR_CASE = 'original-council-all-gaian-contacts-agenda'
ALGORITHM = 'ui.planetary_supreme_leader_vote.v1'
SIZE = council.SIZE
STEPS = ('initial', 'open-commlink', 'open-agenda', 'highlight-supreme-leader', 'open-ballot', 'cast-yea', 'close-result')
MODALS = (0, 0, 1, 1, 1, 1, 0)
CONTACTS = list(range(2, 8))
TECH_ID = 41
WEIGHTS = [1, 1, 1, 1, 1, 1, 2]
MOTIONS = ('ELECT PLANETARY GOVERNOR', 'UNITE BEHIND ME AS SUPREME LEADER')
FAILURE = 'MEASURE FAILS (3/4 NEEDED)'
FIXTURE = {'council_reference': PRIOR_CASE, 'gaian_known_contacts': CONTACTS, 'gaian_added_technology': 'MindMac'}


def expected_election(result):
    return {'governor': -1, 'proposal_code': 1, 'candidate_slot': 1, 'outcome_code': -1 if result else 0,
            'previous_governor': -1, 'faction_votes': [-1 if result else 0] + [-2] * 6, 'vote_weights': WEIGHTS,
            'pending': 0, 'proposal_slots': [0] * 8, 'vote_slots': [0] * 8}


def check_motion(point, selected):
    paint, native = point['paint'], point['native']
    nodes = dip.registry(native['popup_widgets'], 'protocol-director')
    root = nodes['protocol-director']['viewport_bounds']
    if (root != [150, 255, 905, 555] or set(nodes) != {'protocol-director', 'agenda-list', 'ok', 'cancel'}
            or not all(row['subtree_visible'] for row in nodes.values())
            or paint['caption'] != 'PROTOCOL DIRECTOR' or native['native_list'] != {'count': 2, 'selected': selected}
            or [row['label'] for row in paint['choices']] != list(MOTIONS)
            or set(paint['buttons']) != {'ok', 'cancel'}
            or any(nodes[name]['viewport_bounds'] != bounds for name, bounds in paint['buttons'].items())
            or set(paint['frames']) != {'caption', 'emblem', 'message'}
            or any(not council.inside(bounds, root) for bounds in paint['frames'].values())):
        raise ProtocolError('Original Supreme Leader agenda native and painted controls differ')
    list_bounds = nodes['agenda-list']['viewport_bounds']
    for index, row in enumerate(paint['choices']):
        if (row['index'] != index or row['highlighted'] is not (index == selected)
                or not council.inside(row['bounds'], list_bounds) or not council.inside(row['glyph_bounds'], row['bounds'])):
            raise ProtocolError('Original Supreme Leader agenda choice geometry or focus differs')


def check_board(point, result):
    paint, native = point['paint'], point['native']
    root = native['council_window']
    if native['election'] != expected_election(result):
        raise ProtocolError('Original Supreme Leader native vote or outcome differs')
    if (not root['subtree_visible'] or root['viewport_bounds'] != [122, 160, 934, 555]
            or paint['proposal']['text'] != 'PROPOSAL' or paint['motion']['text'] != MOTIONS[1]
            or paint['candidate']['text'] != 'VICTORY: DEIRDRE'
            or paint['tally']['yea']['text'] != f'YEA: {int(result)}' or paint['tally']['nay']['text'] != 'NAY: 7'):
        raise ProtocolError('Original Supreme Leader board or rendered vote tally differs')
    registry_order = {'ok': 0} if result else {'abstain': 0, 'nay': 1, 'yea': 2}
    controls = set(registry_order)
    if (set(native['buttons']) != controls or set(paint['buttons']) != controls
            or native['focused_button'] is not None
            or any(row['parent'] != 'lower-hud' or not row['subtree_visible']
                   or row['registry_index'] != registry_order[name]
                   or row['viewport_bounds'] != paint['buttons'][name] for name, row in native['buttons'].items())):
        raise ProtocolError('Original Supreme Leader vote or acknowledgment controls differ')
    if [seat['id'] for seat in paint['seats']] != list(council.LEADERS):
        raise ProtocolError('Original Supreme Leader board has missing or reordered faction seats')
    for index, seat in enumerate(paint['seats']):
        choice = seat['choice']
        expected = ('YEA' if result else None) if index == 0 else 'NAY'
        if ((choice['label'] if choice else None) != expected or seat['weight'] != WEIGHTS[index]
                or seat['surname']['text'] != seat['id'].upper()
                or not council.inside(seat['bounds'], root['viewport_bounds'])
                or any(not council.inside(bounds, seat['bounds']) for bounds in (
                    seat['portrait'], seat['emblem'], seat['surname']['glyph_bounds'], seat['weight_glyphs']))
                or choice is not None and not council.inside(choice['bounds'], seat['bounds'])):
            raise ProtocolError('Original Supreme Leader faction seat or painted vote differs')
    outcome = paint['outcome']
    if result:
        if (outcome is None or outcome['text'] != FAILURE
                or not council.inside(outcome['glyph_bounds'], outcome['frame'])
                or not council.inside(outcome['frame'], root['viewport_bounds'])):
            raise ProtocolError('Original Supreme Leader rendered failure notice differs')
    elif outcome is not None:
        raise ProtocolError('Original Supreme Leader premature outcome notice')


def validate_output(output, prior, fixture):
    points = output['trace']
    if ((output['space'], output['size']) != (spatial.VIEWPORT_SPACE, SIZE) or fixture != FIXTURE
            or [point['id'] for point in points] != list(STEPS)):
        raise ProtocolError('Original Supreme Leader fixture, viewport or checkpoints differ')
    for index, (point, modal) in enumerate(zip(points, MODALS, strict=True)):
        expected = deepcopy(prior['baseline'] if index < 4 else prior['ballot_state'])
        expected['research']['player:1']['owned_tech_ids'].append(TECH_ID)
        expected['diplomacy']['modal'] = modal
        validate_state(point['world'], point['id'])
        if point['world'] != expected:
            raise ProtocolError(f"Original Supreme Leader unexpected all-player change at {point['id']}")
    if points[0]['native']['commlink_widgets'] or points[0]['native']['native_focus'] != 'commlink':
        raise ProtocolError('Original Supreme Leader initial map focus differs')
    for index in (1, 6):
        point = points[index]
        contacts = {'commlink_widgets': point['native']['commlink_widgets'], 'commlink_paint': point['paint']['commlink']}
        council.check_contact_paint(contacts, council.CONTACTS)
        if point['paint']['map']['commlink_button'] != [908, 533, 1014, 547]:
            raise ProtocolError('Original Supreme Leader Commlink placement differs')
    for index in (2, 3):
        check_motion(points[index], index - 2)
    for index in (4, 5):
        check_board(points[index], index == 5)
    end = points[6]['native']
    if (end['election'] != points[5]['native']['election'] or end['council_window']['subtree_visible']
            or end['council_window']['viewport_bounds'] != points[5]['native']['council_window']['viewport_bounds']
            or end['focused_widget']['id'] != 'detail-map-control'):
        raise ProtocolError('Original Supreme Leader result failed to close while retaining the tally')
