"""Original Preferences native widget registration and geometry contract."""

from protocol import ProtocolError
from ui import audio_visual_locations_contract as audio, native_widget_tree as native
from ui.spatial import VIEWPORT_SPACE


ALGORITHM = 'ui.preferences_widget_tree.v1'
SIZE = audio.SIZE
STEPS = ('initial', 'open', 'close', 'reopen', 'close-again')
OPEN = {'open', 'reopen'}
ROOT = 'preferences'
TABS = ('basic-tab', 'advanced-tab', 'warning-tab', 'automation-tab', 'audio-visual-tab', 'map-tab')
TAB_LABELS = dict(zip(audio.TABS, TABS))
ACTION_LABELS = dict(zip(audio.ACTIONS, ('gamma-correction', 'restore-defaults', 'ok', 'cancel')))
VOLUME_LABELS = {label: f'{label.lower()}-toggle' for label in audio.VOLUMES}
BUTTON_LABELS = TAB_LABELS | ACTION_LABELS | VOLUME_LABELS
CHECKBOX_LISTS = ('basic-checkbox-list', 'advanced-checkbox-list', 'automation-checkbox-list',
                  'audio-visual-checkbox-list', 'warning-checkbox-list', 'warning-continuation-checkbox-list',
                  'map-checkbox-list')
SLIDERS = tuple(f'{label.lower()}-slider' for label in audio.VOLUMES)
ARROWS = tuple(f'{slider}-{arrow}' for slider in SLIDERS for arrow in ('left', 'right'))
ROLES = ({ROOT: 'preferences-window'} | dict.fromkeys(CHECKBOX_LISTS, 'checkbox-list')
         | dict.fromkeys(SLIDERS, 'volume-scroll') | dict.fromkeys((*BUTTON_LABELS.values(), 'more', *ARROWS),
                                                                  'flat-button'))
ENTRY_KEYS = {'id', 'kind', 'parent', 'registry_index', 'child_count', 'local_visible', 'subtree_visible',
              'local_bounds', 'viewport_bounds'}


def validate_registry(entries):
    if len(entries) != len(ROLES) or {entry['id'] for entry in entries} != set(ROLES):
        raise ProtocolError('Original Preferences subtree is missing registered controls')
    grouped = {None: []}
    available = {}
    for entry in entries:
        name = entry['id']
        if set(entry) != ENTRY_KEYS or entry['kind'] != ROLES[name]:
            raise ProtocolError('Unknown original Preferences widget field or class')
        parent_id = entry['parent']
        if parent_id in available:
            parent = available[parent_id]
            if entry['registry_index'] != len(grouped[parent_id]) or type(entry['registry_index']) is not int:
                raise ProtocolError('Original Preferences child registry indices are discontinuous')
        elif name == ROOT and parent_id is None and entry['registry_index'] is None:
            parent = None
        else:
            raise ProtocolError('Original Preferences tree parent is outside the traversed registry')
        origin = parent['viewport_bounds'][:2] if parent is not None else (0, 0)
        bounds = parent['viewport_bounds'] if parent is not None else [0, 0, *SIZE]
        expected = native.viewport_bounds(entry['local_bounds'], origin)
        if not audio.inside(entry['viewport_bounds'], bounds) or entry['viewport_bounds'] != expected:
            raise ProtocolError('Original Preferences widget bounds disagree with parent translation')
        if (type(entry['local_visible']) is not bool or type(entry['subtree_visible']) is not bool
                or entry['subtree_visible'] != (entry['local_visible'] and (parent is None or parent['subtree_visible']))):
            raise ProtocolError('Original Preferences subtree visibility disagrees with its ancestors')
        grouped[parent_id].append(name)
        grouped[name] = []
        available[name] = entry

    if len(grouped[ROOT]) != 26:
        raise ProtocolError('Original Preferences direct child count changed')
    for name, entry in available.items():
        children = grouped[name]
        if type(entry['child_count']) is not int or entry['child_count'] != len(children):
            raise ProtocolError('Original Preferences declared child count disagrees with its registry')
        if name in SLIDERS and set(children) != {f'{name}-left', f'{name}-right'}:
            raise ProtocolError('Original Preferences scroll is missing its registered arrows')

    def registry_order(parent):
        for child in grouped[parent]:
            yield child
            yield from registry_order(child)

    if list(registry_order(None)) != list(available):
        raise ProtocolError('Original Preferences native registry traversal order changed')
    return available


def validate_output(output):
    if output['space'] != VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Preferences tree requires its declared viewport space')
    points = output['trace']
    if [point['action'] for point in points] != list(STEPS):
        raise ProtocolError('Original Preferences subtree lifecycle is incomplete')
    for point in points:
        is_open = point['action'] in OPEN
        entries = validate_registry(point['widgets'])
        if point['modal_state'] != int(is_open) or entries[ROOT]['subtree_visible'] != is_open:
            raise ProtocolError('Original Preferences modal and subtree lifecycle disagree')
        expected_checks = set(BUTTON_LABELS.values()) if is_open else set()
        if set(point['painted_button_bounds']) != expected_checks:
            raise ProtocolError('Original Preferences viewport cross-checks are incomplete')
        for name, painted in point['painted_button_bounds'].items():
            if painted != entries[name]['viewport_bounds'] or not entries[name]['subtree_visible']:
                raise ProtocolError('Original Preferences painted button disagrees with native placement')
        if is_open and [name for name in CHECKBOX_LISTS if entries[name]['subtree_visible']] != ['audio-visual-checkbox-list']:
            raise ProtocolError('Original Preferences active native list differs from the Audio/Visual tab')
    if points[1]['widgets'] != points[3]['widgets'] or points[2]['widgets'] != points[4]['widgets']:
        raise ProtocolError('Original Preferences repeated lifecycle changed its native registry')
