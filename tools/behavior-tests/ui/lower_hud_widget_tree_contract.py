"""Original lower HUD widget registration and World Map–Detail Map geometry."""

from protocol import ProtocolError
from ui import native_widget_tree as native, spatial


ALGORITHM = 'ui.lower_hud_widget_tree.v1'
SIZE = [1024, 768]
ROOT = 'lower-hud'
STEPS = ('initial-world-map', 'show-detail-map', 'show-world-map')
SURFACES = ('world-map', 'detail-map', 'world-map')
BOUND_CONTROLS = {'message-control', 'information-control', 'menu', 'commlink',
                  'world-map-control', 'detail-map-control'}
LAYOUT_FIELDS = {'id', 'kind', 'parent', 'local_bounds', 'viewport_bounds'}


def valid_rect(rect):
    return (isinstance(rect, list) and len(rect) == 4 and all(type(value) is int for value in rect)
            and rect[0] < rect[2] and rect[1] < rect[3])


def contains(outer, inner):
    return (valid_rect(inner) and outer[0] <= inner[0] and inner[2] <= outer[2]
            and outer[1] <= inner[1] and inner[3] <= outer[3])


def registry(order, layout):
    if len(order) != len(layout) or set(order) != set(layout):
        raise ProtocolError('Original lower HUD registry membership changed')
    children = {None: []}
    for name in order:
        parent = layout[name]['parent']
        if parent not in children:
            raise ProtocolError('Original lower HUD registrant precedes its parent')
        children[parent].append(name)
        children[name] = []

    def descend(parent):
        for child in children[parent]:
            yield child
            yield from descend(child)

    if order != list(descend(None)) or children[None] != [ROOT] or len(children[ROOT]) != 92:
        raise ProtocolError('Original lower HUD depth-first registry or direct child count changed')
    return children[ROOT]


def validate_paint(point, surface, layout):
    controls = point['painted_controls']
    if set(controls) != BOUND_CONTROLS or any(rect != layout[name]['viewport_bounds'] for name, rect in controls.items()):
        raise ProtocolError('Original lower HUD rendered button differs from its registered bounds')
    observed = point['surface_paint']
    native_bounds = layout[surface]['viewport_bounds']
    if observed['id'] != surface or not contains(native_bounds, observed['bounds']):
        raise ProtocolError('Original lower HUD map paint is outside its active registered surface')
    if surface == 'detail-map':
        if observed['measurement'] != 'grid-line-pixels' or observed['bounds'] != native_bounds:
            raise ProtocolError('Original Detail Map grid paint disagrees with its native bounds')
    elif observed['measurement'] != 'viewport-frame-pixels' or observed['bounds'] == native_bounds:
        raise ProtocolError('Original World Map viewport frame is not inside its native surface')
    status = point['turn_complete_paint']
    if status['text'] != 'TURN COMPLETE' or not contains(layout[ROOT]['viewport_bounds'], status['bounds']):
        raise ProtocolError('Original lower HUD Turn Complete paint is outside the lower HUD')


def validate_output(output):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original lower HUD uses an unexpected viewport space')
    points = output['trace']
    if [point['action'] for point in points] != list(STEPS):
        raise ProtocolError('Original lower HUD map display lifecycle is incomplete')
    entries = output['widgets']
    layout = {entry['id']: entry for entry in entries}
    if len(entries) != 97 or len(layout) != 97 or list(layout) != points[0]['registry_order']:
        raise ProtocolError('Original lower HUD has an incomplete registered layout')
    for name, entry in layout.items():
        parent = entry['parent']
        if set(entry) != LAYOUT_FIELDS or (parent is None and name != ROOT) or (parent is not None and parent not in layout):
            raise ProtocolError('Original lower HUD layout has an unknown field or parent')
        origin = layout[parent]['viewport_bounds'][:2] if parent is not None else (0, 0)
        if (not valid_rect(entry['local_bounds']) or not valid_rect(entry['viewport_bounds'])
                or native.viewport_bounds(entry['local_bounds'], origin) != entry['viewport_bounds']):
            raise ProtocolError('Original lower HUD bounds disagree with parent-relative translation')
    if layout[ROOT]['viewport_bounds'] != [0, 511, 1024, 768]:
        raise ProtocolError('Original lower HUD root is outside its observed bounds')
    window_bounds = [layout[name]['viewport_bounds'] for name in ('world-map', 'detail-map')]
    if window_bounds != [[780, 599, 1019, 718]] * 2:
        raise ProtocolError('Original lower HUD map views no longer share observed bounds')

    for point, surface in zip(points, SURFACES, strict=True):
        order = point['registry_order']
        direct = registry(order, layout)
        if direct[0] != surface or not (BOUND_CONTROLS | {'world-map', 'detail-map'}).issubset(direct):
            raise ProtocolError('Original lower HUD active map surface differs from native registration')
        local = set(point['locally_visible'])
        if not local.issubset(order) or point['locally_visible'] != [name for name in order if name in local]:
            raise ProtocolError('Original lower HUD local visibility contains invalid registrations')
        visible = {}
        for name in order:
            visible[name] = name in local and visible.get(layout[name]['parent'], True)
        shown = [name for name in order if visible[name]]
        if point['subtree_visible'] != shown or set(shown) != BOUND_CONTROLS | {ROOT, surface}:
            raise ProtocolError('Original lower HUD native visibility disagrees with its active map view')
        if any(not contains([0, 0, *SIZE], layout[name]['viewport_bounds']) for name in shown):
            raise ProtocolError('Original lower HUD visible native rectangle exceeds the viewport')
        validate_paint(point, surface, layout)
