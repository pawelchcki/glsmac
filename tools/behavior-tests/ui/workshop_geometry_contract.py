"""Client-pixel geometry contract for the original Design Workshop."""

from protocol import ProtocolError


ALGORITHM = 'ui.design_workshop_geometry.v1'
VIEWPORT = [1024, 768]
STEPS = ('open', 'select-stock-formers', 'close', 'reopen', 'close-again')
OPEN_STEPS = {'open', 'select-stock-formers', 'reopen'}
CARDS = frozenset(('chassis', 'weapon-slot', 'armor', 'reactor', 'ability-1', 'ability-2'))
BUTTONS = frozenset(('apply', 'retire', 'done', 'rename', 'obsolete', 'upgrade', 'cancel'))
CARD_FRAME_INSET = 3


def valid_rect(rect):
    return (isinstance(rect, list) and len(rect) == 4 and all(type(value) is int for value in rect)
            and 0 <= rect[0] < rect[2] and 0 <= rect[1] < rect[3])


def translate_rect(rect, x, y):
    left, top, right, bottom = rect
    return [left + x, top + y, right + x, bottom + y]


def card_frame(rect):
    left, top, right, bottom = rect
    inset = CARD_FRAME_INSET
    return [left - inset, top - inset, right + inset, bottom + inset]


def validate_output(output):
    if (set(output) != {'viewport', 'space', 'trace'} or output['viewport'] != VIEWPORT
            or output['space'] != 'client-pixels'):
        raise ProtocolError('Invalid original Workshop geometry viewport or coordinate space')
    if [point['action'] for point in output['trace']] != ['initial', *STEPS]:
        raise ProtocolError('Incomplete original Workshop geometry checkpoints')
    for point in output['trace']:
        if set(point) != {'action', 'window', 'controls'}:
            raise ProtocolError('Unexpected original Workshop geometry checkpoint fields')
        window, controls = point['window'], point['controls']
        if point['action'] not in OPEN_STEPS:
            if window is not None or controls != {}:
                raise ProtocolError('Closed Workshop has mounted screen geometry')
            continue
        if set(window) != {'client_bounds', 'local_surface'} or set(controls) != CARDS | BUTTONS:
            raise ProtocolError('Original Workshop is missing declared geometry')
        client, local = window['client_bounds'], window['local_surface']
        if (not valid_rect(client) or not valid_rect(local) or local[:2] != [0, 0]
                or client[2] > VIEWPORT[0] or client[3] > VIEWPORT[1]
                or translate_rect(local, *client[:2]) != client):
            raise ProtocolError('Original Workshop window geometry does not map to client pixels')
        for role, control in controls.items():
            if set(control) != {'local_bounds', 'client_bounds', 'painted_bounds'}:
                raise ProtocolError(f'Invalid original Workshop geometry for {role}')
            local_bounds, client_bounds, painted = (control[key] for key in ('local_bounds', 'client_bounds', 'painted_bounds'))
            if (not all(map(valid_rect, (local_bounds, client_bounds, painted)))
                    or local_bounds[2] > local[2] or local_bounds[3] > local[3]
                    or translate_rect(local_bounds, *client[:2]) != client_bounds
                    or painted[2] > VIEWPORT[0] or painted[3] > VIEWPORT[1]):
                raise ProtocolError(f'Original Workshop {role} lies outside its surface')
            expected = card_frame(client_bounds) if role in CARDS else client_bounds
            if painted != expected:
                raise ProtocolError(f'Native and independently painted Workshop bounds disagree for {role}')
