"""Original Design Workshop native widget registration and geometry contract."""

from protocol import ProtocolError
from ui import native_widget_tree as native, spatial, workshop_geometry_contract as geometry


ALGORITHM = 'ui.design_workshop_widget_tree.v1'
SIZE = geometry.VIEWPORT
STEPS = ('initial', 'open', 'close', 'reopen', 'close-again')
OPEN = {'open', 'reopen'}
ROOT = 'workshop'
CHILDREN = ('rename', 'done', 'cancel', 'upgrade', 'obsolete', 'workshop/child-5', 'retire',
            'workshop/child-7', 'apply')
FIELDS = {'id', 'kind', 'parent', 'registry_index', 'child_count', 'local_visible', 'subtree_visible',
          'local_bounds', 'viewport_bounds'}


def validate_output(output):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Workshop widget tree requires its declared viewport')
    points = output['trace']
    if [point['action'] for point in points] != list(STEPS):
        raise ProtocolError('Original Workshop widget lifecycle is incomplete')
    first_geometry = None
    for point in points:
        entries = point['widgets']
        if [entry['id'] for entry in entries] != [ROOT, *CHILDREN]:
            raise ProtocolError('Original Workshop child registry order or membership changed')
        is_open = point['action'] in OPEN
        if point['modal_state'] != int(is_open):
            raise ProtocolError('Original Workshop modal lifecycle changed')
        root_bounds = entries[0]['viewport_bounds']
        if not geometry.valid_rect(root_bounds) or root_bounds[2] > SIZE[0] or root_bounds[3] > SIZE[1]:
            raise ProtocolError('Original Workshop root bounds are outside the viewport')
        cross_checks = point['painted_button_bounds']
        if set(cross_checks) != (geometry.BUTTONS if is_open else set()):
            raise ProtocolError('Original Workshop painted cross-checks are incomplete')
        for index, entry in enumerate(entries):
            if set(entry) != FIELDS:
                raise ProtocolError('Unexpected original Workshop widget fields')
            origin = (0, 0) if index == 0 else root_bounds[:2]
            bounds = entry['local_bounds']
            if not geometry.valid_rect(bounds) or native.viewport_bounds(bounds, origin) != entry['viewport_bounds']:
                raise ProtocolError('Original Workshop viewport translation differs from its native rectangle')
            kind, parent, slot, children = (('design-window', None, None, len(CHILDREN)) if index == 0
                                            else ('flat-button', ROOT, index - 1, 0))
            if (entry['kind'], entry['parent'], entry['registry_index'], entry['child_count']) != (kind, parent, slot, children):
                raise ProtocolError('Original Workshop parent or native child slot changed')
            name = entry['id']
            visible = is_open and (name == ROOT or name in geometry.BUTTONS)
            if entry['local_visible'] is not visible or entry['subtree_visible'] is not visible:
                raise ProtocolError('Original Workshop widget visibility disagrees with its checkpoint')
            if name in cross_checks and cross_checks[name] != entry['viewport_bounds']:
                raise ProtocolError('Original Workshop painted button differs from translated native bounds')
        current_geometry = [{key: value for key, value in entry.items()
                             if key not in {'local_visible', 'subtree_visible'}} for entry in entries]
        if first_geometry is None:
            first_geometry = current_geometry
        elif first_geometry != current_geometry:
            raise ProtocolError('Original Workshop changed native widget geometry through open and close')
