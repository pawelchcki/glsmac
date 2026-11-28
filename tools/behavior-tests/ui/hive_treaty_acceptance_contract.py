"""Original Hive treaty acceptance, negotiation geometry and all-player state."""

import hashlib

from protocol import ProtocolError, canonical
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as hive, spatial


ALGORITHM = 'ui.hive_treaty_acceptance.v1'
SIZE = hive.SIZE
PREFIX = hive.STEPS[:6]
STEPS = ('treaty-acknowledgment', 'commerce-notice', 'treaty-further-business', 'returned-to-map')
STATUS = (0x100020E, 0x100020E, 0x100020E, 0x8900020E)
POPUP_COUNTS = (6, 4, 7, 1)
PAIR_FIELDS = (('player:1', 2), ('player:2', 1))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def relationships_after(reference, status):
    relationships = {name: dict(row) for name, row in reference.items()}
    for name, target in PAIR_FIELDS:
        row = relationships[name]
        row['status'] = row['status'].copy()
        row['status'][target] = status
    gaian = relationships['player:1']
    gaian['last_spoke'] = gaian['last_spoke'].copy()
    gaian['last_spoke'][2] = 1
    return relationships


def validate_dialog(point, geometry, rows):
    name = point['id']
    controls = point['paint']
    if (not rows['dialog-0']['subtree_visible']
            or rows['dialog-0']['viewport_bounds'] != rows[hive.ROOT]['viewport_bounds']
            or set(controls['frames']) != set(hive.PANELS)
            or any(not hive.inside(bounds, rows[hive.ROOT]['viewport_bounds']) for bounds in controls['frames'].values())):
        raise ProtocolError('Original accepted Hive dialogue paint is outside the visible native popup')
    if controls['ok'] != rows['dialog-0/ok']['viewport_bounds'] or controls['hud_controls'] != geometry['hud_controls']:
        raise ProtocolError('Original accepted Hive button paint disagrees with its native rectangle')
    status = controls['status']
    if status['text'] != 'TREATY' or not hive.inside(status['bounds'], [0, 0, *SIZE]):
        raise ProtocolError('Original accepted Hive Treaty status label differs')
    choices = controls['choices']
    expected = hive.CHOICES['truce-further-business'] if name == 'treaty-further-business' else ()
    if [row['id'] for row in choices] != list(expected):
        raise ProtocolError('Original accepted Hive choice paint differs from the observed next list')
    expected_count = len(choices)
    list_state = {'count': expected_count, 'selected': 0} if expected_count else None
    if geometry['native_list'] != list_state:
        raise ProtocolError('Original accepted Hive native choice selection differs')
    visible = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if expected_count:
        visible.add('dialog-0/choice-list')
    if visible != {identity for identity, row in rows.items() if row['subtree_visible']}:
        raise ProtocolError('Original accepted Hive dialog has unexpected visible native registrations')
    for index, choice in enumerate(choices):
        if (choice['index'] != index or choice['highlighted'] is not (index == 0)
                or not hive.inside(choice['bounds'], rows['dialog-0/choice-list']['viewport_bounds'])
                or not hive.inside(choice['glyph_bounds'], choice['bounds'])):
            raise ProtocolError('Original accepted Hive choice geometry or focus differs')


def validate_output(output, reference_states, reference_geometry):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original accepted Hive geometry requires the declared viewport')
    prefix = output['shared_prefix']
    expected = [{'id': name, 'state_sha256': digest(reference_states[name]),
                 'geometry_sha256': digest(reference_geometry[name])} for name in PREFIX]
    if prefix != expected or output['offer'] != reference_geometry[PREFIX[-1]]:
        raise ProtocolError('Original accepted Hive shared prefix differs from the refusal recording')
    if [point['id'] for point in output['trace']] != list(STEPS):
        raise ProtocolError('Original accepted Hive route stops before the declared return to map')
    before = reference_states[PREFIX[-1]]
    world = {key: value for key, value in before.items() if key not in {'diplomacy', 'diplomacy_ui'}}
    for point, status, count in zip(output['trace'], STATUS, POPUP_COUNTS, strict=True):
        name = point['id']
        state = validate_state(point['state'], name)
        if {key: value for key, value in state.items() if key not in {'diplomacy', 'diplomacy_ui'}} != world:
            raise ProtocolError('Original Hive treaty acceptance changed the all-player world')
        closed = name == 'returned-to-map'
        diplomacy = state['diplomacy']
        active = (diplomacy['session'], diplomacy['modal'], diplomacy['peer_slot'])
        if (closed and active[:2] != (0, 0)) or (not closed and active != (1, 1, 2)):
            raise ProtocolError('Original accepted Hive modal lifecycle differs')
        if diplomacy['relationships'] != relationships_after(before['diplomacy']['relationships'], status):
            raise ProtocolError('Original accepted Hive changes include an unexpected directed relationship field')
        geometry = point['native_geometry']
        rows = hive.registry(geometry['popup_widgets'], hive.ROOT)
        focus = geometry['focused_widget']
        expected_focus = {'returned-to-map': 'commlink', 'commerce-notice': 'world-map-control'}.get(name, 'profile')
        if (len(rows) != count or rows[hive.ROOT]['subtree_visible'] is closed
                or rows[hive.ROOT]['viewport_bounds'] != reference_geometry[PREFIX[-1]]['popup_widgets'][0]['viewport_bounds']
                or focus['id'] != expected_focus or focus['parent'] != 'lower-hud'):
            raise ProtocolError('Original accepted Hive focus or popup visibility differs')
        if closed:
            if (geometry['native_list'] is not None or geometry['commlink_widgets']
                    or point['paint'] != {'commlink_button': geometry['native_commlink_button']}):
                raise ProtocolError('Original accepted Hive popup did not return to the original map control')
        elif name == 'commerce-notice':
            paint = point['paint']
            if (geometry['native_list'] is not None or paint['choices']
                    or {identity for identity, row in rows.items() if row['subtree_visible']} != {hive.ROOT}
                    or any(not hive.inside(paint[field], rows[hive.ROOT]['viewport_bounds'])
                           for field in ('message_frame', 'ok'))
                    or paint['ok'][1] < paint['message_frame'][3]
                    or paint['status']['text'] != 'TREATY'):
                raise ProtocolError('Original accepted Hive Commerce overlay differs')
        else:
            validate_dialog(point, geometry, rows)
