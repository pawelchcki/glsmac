"""Original Hive negotiation window, choice, and focus location evidence."""

from protocol import ProtocolError
from ui import native_widget_tree as native, spatial


ALGORITHM = 'ui.hive_diplomacy_locations.v1'
SIZE = [1024, 768]
ROOT = 'diplomacy-popup'
STEPS = ('initial-known-contact', 'commlink-open', 'hive-greeting', 'tech-barter', 'tech-appeal',
         'treaty-offer', 'treaty-refusal-highlight', 'truce-further-business', 'returned-to-map')
CHOICES = {
    'hive-greeting': (),
    'tech-barter': ('decline-exchange', 'accept-exchange', 'consult-datalinks'),
    'tech-appeal': ('decline-request', 'gift-technology', 'request-payment', 'request-exchange', 'consult-datalinks'),
    'treaty-offer': ('accept-treaty', 'refuse-treaty'),
    'treaty-refusal-highlight': ('accept-treaty', 'refuse-treaty'),
    'truce-further-business': ('end-call', 'make-proposal', 'protest-territory'),
}
PANELS = ('header-frame', 'portrait-frame', 'message-frame', 'top-frame-stroke')
HUD = ('datalinks', 'profile', 'hqinfo', 'world-map-control', 'detail-map-control')
DIALOG_COUNTS = (1, 1, 3, 4, 4, 7, 7, 7, 1)
PAIR_STATUS = (8, 8, 8, 8, 8, 0x1000C, 0x1000C, 0x1000C, 0x8801000C)


def inside(inner, outer):
    return (isinstance(inner, list) and len(inner) == 4 and all(type(value) is int for value in inner)
            and outer[0] <= inner[0] < inner[2] <= outer[2] and outer[1] <= inner[1] < inner[3] <= outer[3])


def registry(entries, root):
    rows = {}
    children = {None: []}
    for entry in entries:
        name = entry['id']
        parent = entry['parent']
        if name in rows or parent not in children or (parent is None and name != root):
            raise ProtocolError('Original diplomacy child registration or parent differs')
        parent_row = rows.get(parent)
        index = len(children[parent]) if parent_row else None
        origin = parent_row['viewport_bounds'][:2] if parent_row else (0, 0)
        limits = parent_row['viewport_bounds'] if parent_row else [0, 0, *SIZE]
        if (entry['registry_index'] != index or not inside(entry['viewport_bounds'], limits)
                or native.viewport_bounds(entry['local_bounds'], origin) != entry['viewport_bounds']):
            raise ProtocolError('Original diplomacy native child geometry or registry slot differs')
        visible = entry['local_visible'] and (parent_row is None or parent_row['subtree_visible'])
        if type(entry['local_visible']) is not bool or entry['subtree_visible'] is not visible:
            raise ProtocolError('Original diplomacy native visibility disagrees with its ancestors')
        children[parent].append(name)
        children[name] = []
        rows[name] = entry
    if children[None] != [root] or any(row['child_count'] != len(children[name]) for name, row in rows.items()):
        raise ProtocolError('Original diplomacy native child registry is incomplete')
    return rows


def check_dialog(point, stage, rows):
    paint = point['paint']
    dialog = rows['dialog-0']
    if not dialog['subtree_visible'] or dialog['viewport_bounds'] != rows[ROOT]['viewport_bounds']:
        raise ProtocolError('Original diplomacy active dialog differs from its visible popup')
    expected_visible = {ROOT, 'dialog-0', 'dialog-0/ok'}
    expected_choices = CHOICES[stage]
    if expected_choices:
        expected_visible.add('dialog-0/choice-list')
    if {name for name, row in rows.items() if row['subtree_visible']} != expected_visible:
        raise ProtocolError('Original diplomacy hidden and active dialog widgets disagree')
    if set(paint['frames']) != set(PANELS) or any(not inside(rect, dialog['viewport_bounds']) for rect in paint['frames'].values()):
        raise ProtocolError('Original diplomacy painted dialog frames lie outside their native popup')
    if paint['ok'] != rows['dialog-0/ok']['viewport_bounds']:
        raise ProtocolError('Original diplomacy painted OK differs from its registered bounds')
    if set(paint['hud_controls']) != set(HUD) or set(point['hud_controls']) != set(HUD):
        raise ProtocolError('Original diplomacy lower HUD controls are incomplete')
    if paint['hud_controls'] != point['hud_controls']:
        raise ProtocolError('Original diplomacy lower HUD buttons differ from their native rectangles')
    choices = paint['choices']
    if [row['id'] for row in choices] != list(expected_choices):
        raise ProtocolError('Original diplomacy painted choice stack is incomplete')
    selected = (1 if stage == 'treaty-refusal-highlight' else 0) if choices else None
    if point['selected_row'] != selected or point['native_list'] != ({'count': len(choices), 'selected': selected} if choices else None):
        raise ProtocolError('Original diplomacy native and painted list selections differ')
    for index, row in enumerate(choices):
        bounds = row['bounds']
        if (row['index'] != index or not inside(bounds, rows['dialog-0/choice-list']['viewport_bounds'])
                or not inside(row['glyph_bounds'], bounds) or row['highlighted'] is not (index == selected)):
            raise ProtocolError('Original diplomacy painted choice position or highlight differs')
    if (paint['status'] is not None) != (stage == 'truce-further-business'):
        raise ProtocolError('Original diplomacy painted relationship label differs')
    if paint['status'] is not None and (paint['status']['text'] != 'TRUCE' or not inside(paint['status']['bounds'], [0, 0, *SIZE])):
        raise ProtocolError('Original diplomacy Truce label bounds are invalid')


def validate_output(output):
    if output['space'] != spatial.VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Original Hive geometry requires its declared viewport')
    points = output['trace']
    if [point['id'] for point in points] != list(STEPS):
        raise ProtocolError('Original Hive geometry route is incomplete')
    for point, count, pair in zip(points, DIALOG_COUNTS, PAIR_STATUS, strict=True):
        stage = point['id']
        opened = stage in CHOICES
        if point['session'] != int(opened) or point['pair_status'] != [pair, pair]:
            raise ProtocolError('Original Hive dialog or contact outcome differs')
        digest = point['state_sha256']
        if len(digest) != 64 or set(digest) - set('0123456789abcdef'):
            raise ProtocolError('Original Hive world guard has an invalid digest')
        rows = registry(point['popup_widgets'], ROOT)
        if (len(rows) != count or rows[ROOT]['viewport_bounds'] != [178, 105, 878, 555]
                or rows[ROOT]['subtree_visible'] is not opened):
            raise ProtocolError('Original Hive popup registry lifecycle differs')
        focus = point['focused_widget']
        expected_focus = 'profile' if opened else 'world-map' if stage == 'commlink-open' else 'commlink'
        if focus['id'] != expected_focus or focus['parent'] != 'lower-hud' or not inside(focus['viewport_bounds'], [0, 0, *SIZE]):
            raise ProtocolError('Original Hive native focused widget differs')
        if opened:
            if point['commlink_widgets'] or point['hud_controls']['profile'] != focus['viewport_bounds']:
                raise ProtocolError('Original Hive popup focus or Commlink visibility differs')
            check_dialog(point, stage, rows)
        else:
            paint = point['paint']
            if point['native_list'] is not None or point['selected_row'] is not None or point['hud_controls']:
                raise ProtocolError('Original closed Hive popup retained visible choices')
            if paint['commlink_button'] != point['native_commlink_button']:
                raise ProtocolError('Original Commlink button paint differs from native rectangle')
            if stage == 'commlink-open':
                contacts = registry(point['commlink_widgets'], 'commlink-list')
                if set(contacts) != {'commlink-list', 'council'} or not all(row['subtree_visible'] for row in contacts.values()):
                    raise ProtocolError('Original Commlink visible child registry differs')
                panel = contacts['commlink-list']['viewport_bounds']
                if (paint['council'] != contacts['council']['viewport_bounds']
                        or not all(inside(paint[field], panel) for field in ('contact_glyphs', 'list_frame', 'votes_glyphs'))):
                    raise ProtocolError('Original Commlink rendered controls differ from their native container')
            elif point['commlink_widgets'] or set(paint) != {'commlink_button'}:
                raise ProtocolError('Original closed Commlink retained a visible contact list')
