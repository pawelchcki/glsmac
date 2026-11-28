"""Location, registration and inherited visibility of the original map GUI subtree."""

from protocol import ProtocolError
from ui import native_widget_tree as native, spatial
from ui import preferences_widget_tree_contract as preferences, workshop_geometry_contract as workshop


ALGORITHM = 'ui.map_widget_tree.v1'
SIZE = [1024, 768]
ROOT = 'map'
KNOWN_WINDOWS = {'preferences': 'preferences-window', 'workshop': 'design-window',
                 'base-operations': 'base-operations-window'}
STEPS = ('initial', 'preferences-open', 'preferences-closed', 'workshop-open', 'workshop-closed',
         'base-operations-open', 'base-operations-closed')
COUNTS = (81, 81, 81, 81, 81, 92, 90)
VISIBLE_COUNTS = (2, 30, 2, 9, 2, 7, 2)
LAYOUT_FIELDS = {'id', 'kind', 'parent', 'local_bounds', 'viewport_bounds'}


def valid_rect(rect):
    return (isinstance(rect, list) and len(rect) == 4 and all(type(value) is int for value in rect)
            and rect[0] <= rect[2] and rect[1] <= rect[3])


def validate_registry(order, layout):
    parents = {None: []}
    for name in order:
        if name not in layout or name in parents:
            raise ProtocolError('Original map registry contains an unknown or repeated entry')
        parent = layout[name]['parent']
        if parent not in parents:
            raise ProtocolError('Original map registry child lacks its current parent')
        parents[parent].append(name)
        parents[name] = []

    def descendants(parent):
        for name in parents[parent]:
            yield name
            yield from descendants(name)

    if order != list(descendants(None)) or parents[None] != [ROOT] or len(parents[ROOT]) != 10:
        raise ProtocolError('Original map registry depth-first order or direct roots changed')
    return parents


def validate_paint(paint, action, layout, visible):
    controls = set()
    label = None
    if action == 'preferences-open':
        controls = {f'preferences/{name}' for name in preferences.BUTTON_LABELS.values()}
    elif action == 'workshop-open':
        controls = {f'workshop/{name}' for name in workshop.BUTTONS}
    else:
        label = 'GAIAN BASE OPERATIONS' if action == 'base-operations-open' else 'TURN COMPLETE'
    if set(paint) != controls | ({'screen-label'} if label else set()):
        raise ProtocolError('Original map screenshot evidence is incomplete')
    for name in controls:
        if name not in visible or paint[name] != layout[name]['viewport_bounds']:
            raise ProtocolError('Original map dialog button paint differs from its registered bounds')
    if label:
        marker = paint['screen-label']
        bounds = marker['bounds']
        if (marker['text'] != label or not valid_rect(bounds) or not (0 <= bounds[0] < bounds[2] <= SIZE[0])
                or not (0 <= bounds[1] < bounds[3] <= SIZE[1])):
            raise ProtocolError('Original map screenshot has the wrong screen label')


def validate_output(output):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original map registry uses an unexpected viewport space')
    if [point['action'] for point in output['trace']] != list(STEPS):
        raise ProtocolError('Original map registry lifecycle is incomplete')
    entries = output['widgets']
    layout = {entry['id']: entry for entry in entries}
    if len(entries) != len(layout) or len(layout) != max(COUNTS):
        raise ProtocolError('Original map widget layout membership is incomplete')
    for name, entry in layout.items():
        parent = entry['parent']
        if set(entry) != LAYOUT_FIELDS or (parent is None and name != ROOT) or (parent is not None and parent not in layout):
            raise ProtocolError('Original map widget layout has an unexpected field or parent')
        origin = layout[parent]['viewport_bounds'][:2] if parent is not None else (0, 0)
        if (not valid_rect(entry['local_bounds']) or not valid_rect(entry['viewport_bounds'])
                or native.viewport_bounds(entry['local_bounds'], origin) != entry['viewport_bounds']):
            raise ProtocolError('Original map widget bounds disagree with native parent translation')
    if layout[ROOT]['viewport_bounds'] != [0, 0, 1024, 555]:
        raise ProtocolError('Original map root rectangle differs from its observed layout')
    for name, kind in KNOWN_WINDOWS.items():
        if layout[name]['parent'] != ROOT or layout[name]['kind'] != kind:
            raise ProtocolError('Original map named dialog is outside the observed map root')

    seen = {}
    initial = set(output['trace'][0]['registry_order'])
    for point, count, visible_count in zip(output['trace'], COUNTS, VISIBLE_COUNTS, strict=True):
        action = point['action']
        active = action.removesuffix('-open') if action.endswith('-open') else None
        if point['modal_state'] != int(active is not None):
            raise ProtocolError('Original map modal state disagrees with the observed action')
        order = point['registry_order']
        parents = validate_registry(order, layout)
        if len(order) != count or not initial.issubset(order) or set(KNOWN_WINDOWS) - set(parents[ROOT]):
            raise ProtocolError('Original map checkpoint registration membership differs')
        seen.update(dict.fromkeys(order))
        local = set(point['locally_visible'])
        if [name for name in order if name in local] != point['locally_visible'] or not local.issubset(order):
            raise ProtocolError('Original map local visibility references an unregistered widget')
        computed = {}
        for name in order:
            computed[name] = name in local and computed.get(layout[name]['parent'], True)
        visible = [name for name, value in computed.items() if value]
        if (point['subtree_visible'] != visible or len(visible) != visible_count
                or set(visible) & KNOWN_WINDOWS.keys() != ({active} if active else set())):
            raise ProtocolError('Original map ancestry or modal visibility disagrees with its checkpoint')
        validate_paint(point['render_checks'], action, layout, visible)
    if list(seen) != list(layout):
        raise ProtocolError('Original map widget layout is outside declared first-observation order')
