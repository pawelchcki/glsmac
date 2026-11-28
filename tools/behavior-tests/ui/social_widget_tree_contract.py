"""Original Social Engineering registration, paint and pending choice geometry."""

from protocol import ProtocolError
from ui import native_widget_tree as tree, spatial


ALGORITHM = 'ui.social_engineering_widget_tree.v1'
SIZE = [1024, 768]
ROOT = 'social-engineering'
LOWER = 'lower-hud'
STEPS = ('initial', 'open', 'choose-police-state', 'cancel', 'reopen')
OPEN = {'open', 'choose-police-state', 'reopen'}
CHOICES = ('frontier', 'police-state', 'simple', 'survival', 'none')
RATINGS = ('economy', 'effic', 'support', 'morale', 'police', 'growth', 'planet', 'probe', 'industry', 'research')
FOOTER = ('ok', 'reset', 'cancel')
BUTTONS = CHOICES + tuple(f'rating-{name}' for name in RATINGS) + FOOTER
ALLOCATIONS = ('economy', 'psych', 'labs')
ALLOCATION_BUTTONS = tuple(f'{name}-{suffix}' for name in ALLOCATIONS for suffix in ('decrease', 'increase', 'lock'))
BASE_DRAFT = {'models': [0, 0, 0, 0], 'ratings': [0, 2, 0, 0, -1, -1, 0, 1, 0, 0, 0]}
PENDING_DRAFT = {'models': [1, 0, 0, 0], 'ratings': [0, 0, 2, 0, -1, 1, 0, 1, 0, 0, 0]}


def inside(bounds, outer=(0, 0, *SIZE)):
    return (isinstance(bounds, list) and len(bounds) == 4 and all(type(value) is int for value in bounds)
            and outer[0] <= bounds[0] < bounds[2] <= outer[2] and outer[1] <= bounds[1] < bounds[3] <= outer[3])


def check_location(row, parent):
    origin, limits = ((0, 0), [0, 0, *SIZE]) if parent is None else (parent['viewport_bounds'][:2], parent['viewport_bounds'])
    if (not inside(row['viewport_bounds'], limits)
            or row['viewport_bounds'] != tree.viewport_bounds(row['local_bounds'], origin)):
        raise ProtocolError('Original Social Engineering widget bounds disagree with their native parent')


def validate_output(output):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Social Engineering requires its declared viewport')
    points = output['trace']
    if [point['action'] for point in points] != list(STEPS):
        raise ProtocolError('Original Social Engineering widget lifecycle is incomplete')
    original_layout = None
    for point in points:
        action = point['action']
        opened = action in OPEN
        pending = action == 'choose-police-state'
        root, *buttons = point['widgets']
        lower = point['allocation_owner']
        if (root['id'], root['kind'], root['child_count'], root['parent']) != (ROOT, 'social-window', len(buttons), None):
            raise ProtocolError('Original Social Engineering root membership differs')
        if (lower['id'], lower['kind'], lower['parent'], lower['viewport_bounds']) != (LOWER, 'main-interface', None, [0, 511, 1024, 768]):
            raise ProtocolError('Original Social Engineering allocation owner differs')
        if type(point['map_registry_index']) is not int or not 0 <= point['map_registry_index'] < 10:
            raise ProtocolError('Original Social Engineering map registration slot is invalid')
        if root['viewport_bounds'] != [111, 201, 944, 555]:
            raise ProtocolError('Original Social Engineering root rectangle differs')
        check_location(root, None)
        check_location(lower, None)
        if root['local_visible'] is not opened or root['subtree_visible'] is not opened:
            raise ProtocolError('Original Social Engineering native root visibility differs')
        allocation = point['allocation_widgets']
        bound_allocation = set(ALLOCATION_BUTTONS) if opened else {f'{name}-lock' for name in ALLOCATIONS}
        if (len(buttons) != (len(BUTTONS) if opened else 0) or len(allocation) != len(bound_allocation)
                or (opened and {row['id'] for row in buttons} != set(BUTTONS))
                or {row['id'] for row in allocation} != bound_allocation):
            raise ProtocolError('Original Social Engineering registered controls are incomplete')
        if lower['child_count'] != (98 if opened else 92) or point['allocation_owner_entry_count'] != (103 if opened else 97):
            raise ProtocolError('Original lower HUD registry count differs during Social Engineering')
        slots = [row['registry_index'] for row in allocation]
        if slots != sorted(set(slots)) or any(not 0 <= slot < lower['child_count'] for slot in slots):
            raise ProtocolError('Original Social Engineering allocation registry slots disagree with their owner')
        by_id = {row['id']: row for row in allocation}
        for row in allocation:
            check_location(row, lower)
            kind = 'check-button' if row['id'].endswith('-lock') else 'flat-button'
            if (row['parent'] != LOWER or row['kind'] != kind or row['child_count']
                    or row['local_visible'] is not opened or row['subtree_visible'] is not opened):
                raise ProtocolError('Original Social Engineering allocation registry or visibility differs')
        if point['allocation_locks'] != dict.fromkeys(ALLOCATIONS, False):
            raise ProtocolError('Original Social Engineering allocation lock state differs')
        paint = point['paint']
        if not opened:
            if paint is not None or point['draft'] is not None or point['selected_policies']:
                raise ProtocolError('Original closed Social Engineering retained visible controls or draft')
            continue
        if point['draft'] != (PENDING_DRAFT if pending else BASE_DRAFT):
            raise ProtocolError('Original Social Engineering pending draft differs from the observed route')
        if point['selected_policies'] != [('police-state' if pending else 'frontier'), 'simple', 'survival', 'none']:
            raise ProtocolError('Original Social Engineering native selected policies differ')
        if set(paint['buttons']) != set(BUTTONS) or set(paint['allocation']) != set(ALLOCATIONS):
            raise ProtocolError('Original Social Engineering painted controls are incomplete')
        for index, row in enumerate(buttons):
            identity = row['id']
            check_location(row, root)
            if (row['parent'], row['kind'], row['registry_index'], row['child_count']) != (ROOT, 'flat-button', index, 0):
                raise ProtocolError('Original Social Engineering control registry order or parent differs')
            if row['local_visible'] is not True or row['subtree_visible'] is not True:
                raise ProtocolError('Original Social Engineering registered control visibility differs')
            observed = paint['buttons'][identity]
            label = identity.removeprefix('rating-').replace('-', ' ').upper()
            if observed['bounds'] != row['viewport_bounds'] or observed['label'] != label:
                raise ProtocolError('Original Social Engineering button paint differs from native geometry')
            if identity in CHOICES and observed['highlighted'] is not (identity in point['selected_policies']):
                raise ProtocolError('Original Social Engineering painted selection differs from native selection')
        for name, percentage in zip(ALLOCATIONS, (50, 0, 50), strict=True):
            view = paint['allocation'][name]
            if view['caption']['text'] != f'{name.upper()} {percentage}%' or not inside(view['caption']['bounds']):
                raise ProtocolError('Original Social Engineering allocation paint has an unexpected percentage')
            for suffix in ('decrease', 'increase', 'lock'):
                entry = by_id[f'{name}-{suffix}']
                if view[suffix] != entry['viewport_bounds']:
                    raise ProtocolError('Original Social Engineering allocation paint differs from native bounds')
            if (not inside(view['bar_track']) or (view['bar_fill'] is None) != (percentage == 0)
                    or (view['bar_fill'] is not None and not inside(view['bar_fill'], view['bar_track']))):
                raise ProtocolError('Original Social Engineering allocation track/fill paint is invalid')
        if paint['caption']['text'] != 'SOCIAL ENGINEERING' or not inside(paint['caption']['bounds']):
            raise ProtocolError('Original Social Engineering lower HUD caption differs')
        layout = {row['id']: row['viewport_bounds'] for row in (*buttons, *allocation)}
        if original_layout is None:
            original_layout = layout
        elif layout != original_layout:
            raise ProtocolError('Original Social Engineering widget rectangles moved during the preview route')
    opened, pending, reopened = points[1], points[2], points[4]
    restored = ('widgets', 'paint', 'draft', 'allocation_widgets', 'allocation_locks', 'selected_policies')
    if pending['widgets'][1]['id'] != 'police-state' or any(opened[field] != reopened[field] for field in restored):
        raise ProtocolError('Original Social Engineering choice reorder or reopen restoration differs')
