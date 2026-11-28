"""Native and painted locations in the original Audio/Visual Preferences."""

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE


ALGORITHM = 'ui.audio_visual_locations.v1'
SIZE = [1024, 768]
STEPS = ('initial', 'open', 'toggle-blinks', 'cancel', 'reopen', 'close')
ACTIVE = ('open', 'toggle-blinks', 'reopen')
TABS = ('PREFERENCES', 'ADV. PREFERENCES', 'WARNING PREFERENCES', 'AUTOMATION PREFERENCES',
        'AUDIO/VISUAL PREFERENCES', 'MAP PREFERENCES')
ACTIONS = ('GAMMA CORRECTION', 'RESTORE DEFAULTS', 'OK', 'CANCEL')
VOLUMES = ('MAIN', 'VOICE', 'SFX', 'MUSIC')
CHECKS = ('VOICEOVERS STOP WHEN POPUP CLOSED.', 'SECRET PROJECT MOVIES.', 'INTERLUDES.', 'MONUMENTS.',
          'MAP ANIMATIONS.', 'SLIDING WINDOWS.', 'SLIDING SCROLLBARS.', 'WHOLE UNIT BLINKS.')


def inside(rect, bounds):
    return (isinstance(rect, list) and len(rect) == 4 and all(type(value) is int for value in rect)
            and bounds[0] <= rect[0] < rect[2] <= bounds[2]
            and bounds[1] <= rect[1] < rect[3] <= bounds[3])


def inset(rect):
    left, top, right, bottom = rect
    return [left + 1, top + 1, right - 1, bottom - 1]


def validate_output(output):
    if output['space'] != VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Audio/Visual geometry requires its original screenshot pixel space')
    if [point['action'] for point in output['trace']] != list(STEPS):
        raise ProtocolError('Audio/Visual geometry lacks declared lifecycle checkpoints')
    for point in output['trace']:
        action, panel = point['action'], point['panel']
        if action not in ACTIVE:
            if panel is not None:
                raise ProtocolError('Closed Audio/Visual preferences retained visible controls')
            continue
        window = panel['native_window_bounds']
        controls, sliders, rows = (panel[key] for key in ('buttons', 'sliders', 'checkbox_list'))
        if not inside(window, [0, 0, *SIZE]) or not inside(rows['native_bounds'], window):
            raise ProtocolError('Audio/Visual native bounds are outside the game client')
        if set(controls) != set(TABS + ACTIONS + VOLUMES) or set(sliders) != set(VOLUMES):
            raise ProtocolError('Audio/Visual geometry lacks declared controls')
        if [label for label in TABS if controls[label]['selected']] != ['AUDIO/VISUAL PREFERENCES']:
            raise ProtocolError('Audio/Visual selected tab is missing')
        for label, control in controls.items():
            native_bounds = control['native_bounds']
            if not inside(native_bounds, window):
                raise ProtocolError(f'Audio/Visual native {label} button lies outside the window')
            expected_paint = list(native_bounds)
            if action == 'toggle-blinks' and label == 'MAIN':
                expected_paint[1] += 1
            if control['painted_bounds'] != expected_paint:
                raise ProtocolError(f'Audio/Visual painted {label} button disagrees with its observed placement')
        for label, slider in sliders.items():
            bounds = slider['native_bounds']
            thumb = slider['native_thumb_bounds']
            if not inside(bounds, window) or not inside(thumb, bounds):
                raise ProtocolError(f'Audio/Visual native {label} slider geometry is invalid')
            expected_paint = inset(thumb)
            if action == 'toggle-blinks' and label == 'MAIN':
                expected_paint[1] += 2
            if slider['painted_thumb_bounds'] != expected_paint:
                raise ProtocolError(f'Audio/Visual {label} thumb paint disagrees with its observed placement')
        if [row['label'] for row in rows['rows']] != list(CHECKS):
            raise ProtocolError('Audio/Visual checkbox rows are incomplete')
        for row in rows['rows']:
            if (type(row['checked']) is not bool or not inside(row['label_glyphs'], rows['native_bounds'])
                    or not inside(row['checkbox_paint'], rows['native_bounds'])):
                raise ProtocolError('Audio/Visual checkbox geometry or state is invalid')
        if rows['rows'][-1]['checked'] != (action == 'toggle-blinks'):
            raise ProtocolError('Original pending blink preference did not toggle and cancel as declared')
