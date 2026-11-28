"""Original Council availability, agenda, and uncast Governor ballot evidence."""

from copy import deepcopy
import hashlib

from protocol import ProtocolError, canonical
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip, spatial


ALGORITHM = 'ui.planetary_council_locations.v1'
SIZE = dip.SIZE
CONTACTS = ('yang', 'zakharov', 'morgan', 'santiago', 'miriam', 'lal')
LEADERS = ('deirdre', *CONTACTS)
BLOCKED = ('initial', 'open-commlink', 'open-council', 'acknowledge-notice')
AVAILABLE = ('initial', 'open-commlink', 'open-council', 'open-ballot')
COUNCIL_FIELDS = {'governor': -1, 'pending': 0, 'proposals': [0] * 8, 'votes': [0] * 8}


def stamp(state):
    return hashlib.sha256(canonical(state).encode()).hexdigest()


def ballot_contacts(baseline):
    state = deepcopy(baseline)
    state['diplomacy']['modal'] = 1
    relationships = state['diplomacy']['relationships']
    for source in range(2, 8):
        for target in range(2, 8):
            if source != target:
                values = relationships[f'player:{source}']['status']
                if values[target] != 0:
                    raise ProtocolError('Original Council fixture already has contact between computer factions')
                values[target] = 8
    return state


def inside(bounds, outer=(0, 0, *SIZE)):
    return dip.inside(bounds, outer)


def check_contact_paint(point, expected):
    nodes = dip.registry(point['commlink_widgets'], 'commlink-list')
    paint = point['commlink_paint']
    panel = nodes['commlink-list']['viewport_bounds']
    if (panel != [886, 357, 1024, 513] or not nodes['commlink-list']['subtree_visible']
            or paint['council'] != nodes['council']['viewport_bounds'] or not nodes['council']['subtree_visible']):
        raise ProtocolError('Original Council Commlink native and painted bounds disagree')
    rows = paint['contacts']
    if [row['id'] for row in rows] != list(expected) or any(not inside(row['glyph_bounds'], panel) for row in rows):
        raise ProtocolError('Original Council contact rows differ from the known-contact input')
    if not inside(paint['votes_glyphs'], panel) or not inside(paint['list_frame'], panel):
        raise ProtocolError('Original Council Commlink status paint is outside its panel')


def check_popup(point, available):
    nodes = dip.registry(point['popup_widgets'], 'protocol-director')
    root = nodes['protocol-director']['viewport_bounds']
    paint = point['main_paint']
    controls = {'ok', 'cancel'} if available else {'ok'}
    expected = controls | ({'agenda-list'} if available else set()) | {'protocol-director'}
    if set(nodes) != expected or not all(row['subtree_visible'] for row in nodes.values()):
        raise ProtocolError('Original Council Protocol Director registrations are incomplete')
    if (paint['caption'] != 'PROTOCOL DIRECTOR' or set(paint['buttons']) != controls
            or any(bounds != nodes[name]['viewport_bounds'] for name, bounds in paint['buttons'].items())):
        raise ProtocolError('Original Council Protocol Director controls disagree with paint')
    if set(paint['frames']) != {'caption', 'emblem', 'message'} or not all(
            inside(bounds, root) for bounds in paint['frames'].values()):
        raise ProtocolError('Original Council Protocol Director frames fall outside the native popup')
    if available:
        option, = paint['choices']
        if (paint['reason'] is not None or point['native_list'] != {'count': 1, 'selected': 0}
                or option['id'] != 'elect-planetary-governor' or option['highlighted'] is not True
                or not inside(option['bounds'], nodes['agenda-list']['viewport_bounds'])
                or not inside(option['glyph_bounds'], option['bounds'])):
            raise ProtocolError('Original Council agenda choice or native focus differs')
    elif paint['reason'] != 'all-active-players-need-commlink' or paint['choices'] or point['native_list'] is not None:
        raise ProtocolError('Original Council unavailability reason or choices differ')


def check_ballot(point):
    paint = point['main_paint']
    root = point['council_window']
    vote = point['vote_widget']
    if not root['subtree_visible'] or root['viewport_bounds'] != [122, 160, 934, 555]:
        raise ProtocolError('Original Governor ballot native root is missing')
    if (paint['proposal'] != 'ELECT PLANETARY GOVERNOR' or vote['parent'] != 'lower-hud'
            or not vote['subtree_visible'] or paint['vote'] != vote['viewport_bounds']):
        raise ProtocolError('Original Governor ballot Vote control differs from native placement')
    if not inside(paint['proposal_glyphs']):
        raise ProtocolError('Original Governor ballot proposal label is outside the viewport')
    if [row['id'] for row in paint['seats']] != list(LEADERS) or [row['votes'] for row in paint['seats']] != [1] * 6 + [2]:
        raise ProtocolError('Original Governor ballot failed to capture all seven vote displays')
    if any(not inside(seat['bounds'], root['viewport_bounds']) or not inside(seat['portrait'], seat['bounds'])
           or not inside(seat['vote_glyphs'], seat['bounds']) for seat in paint['seats']):
        raise ProtocolError('Original Governor ballot portrait or vote glyphs exceed their visible seat')


def validate_output(output, declared):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Council geometry requires its declared viewport')
    available = declared['gaian_known_contacts'] == list(range(2, 8))
    steps = AVAILABLE if available else BLOCKED
    if [point['id'] for point in output['trace']] != list(steps):
        raise ProtocolError('Original Council observed route differs from its declared checkpoints')
    baseline = validate_state(output['baseline'], 'initial')
    expected_owners = {f'player:{owner}' for owner in range(1, 8)}
    relationships = baseline['diplomacy']['relationships']
    if set(relationships) != expected_owners or baseline['turn'] != 1:
        raise ProtocolError('Original Council requires all seven factions in the first turn')
    for owner in range(2, 8):
        status = 8 if owner in declared['gaian_known_contacts'] else 0
        if relationships['player:1']['status'][owner] != status or relationships[f'player:{owner}']['status'][1] != status:
            raise ProtocolError('Original Council declared directed contacts differ')
    if available:
        expected_ballot = ballot_contacts(baseline)
        if output['ballot_state'] != expected_ballot:
            raise ProtocolError('Original Governor ballot changed unexpected all-player state or directed relationships')
    elif output['ballot_state'] is not None:
        raise ProtocolError('Original blocked Council cannot have a Governor ballot')
    for point in output['trace']:
        step = point['id']
        state = deepcopy(baseline)
        if step == 'open-council':
            state['diplomacy']['modal'] = 1
        if step == 'open-ballot':
            state = expected_ballot
        if point['state_sha256'] != stamp(state) or point['council_fields'] != COUNCIL_FIELDS:
            raise ProtocolError('Original Council world, directed relations, or ballot globals differ')
        if step == 'open-ballot':
            check_ballot(point)
        else:
            if (point['council_window']['subtree_visible'] or point['vote_widget'] is not None
                    or point['council_window']['viewport_bounds'] != [0, 0, 0, 0]):
                raise ProtocolError('Original Governor ballot appeared outside its selection route')
        if step in ('open-commlink', 'open-council', 'acknowledge-notice'):
            check_contact_paint(point, CONTACTS if available else CONTACTS[:1])
        elif point['commlink_widgets'] or point['commlink_paint'] is not None:
            raise ProtocolError('Original Council checkpoint retains an unexpected Commlink panel')
        if step == 'open-council':
            check_popup(point, available)
        elif point['popup_widgets'] or point['native_list'] is not None:
            raise ProtocolError('Original Protocol Director popup remains outside the observed action')
