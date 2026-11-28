"""Stable bounds and paint metadata for the original Workshop's nested controls."""

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE


ALGORITHM = 'ui.workshop_nested_locations.v1'
SIZE = [1024, 768]
STEPS = ('initial', 'open', 'open-weapon-picker', 'choose-hand-weapons', 'close')
PANELS = (0, 1, 2, 1, 0)
PRESETS = (
    ('GARRISON', 'AIR ASSAULT'), ('INFANTRY', 'AIR DEFENSE'), ('ARTILLERY', 'CHOPPER'),
    ('TANK', 'MISSILE'), ('SCOUT', 'BUSTER'), ('NAVAL', 'PARADROP'), ('TRANSPORT', 'AMPHIBIOUS'),
)


def inside(bounds, limits):
    return (isinstance(bounds, list) and len(bounds) == 4 and all(type(value) is int for value in bounds)
            and limits[0] <= bounds[0] < bounds[2] <= limits[2]
            and limits[1] <= bounds[1] < bounds[3] <= limits[3])


def validate_group(elements, rows, columns, measurement):
    if [(element['row'], element['column']) for element in elements] != [
        (row, column) for row in range(rows) for column in range(columns)
    ]:
        raise ProtocolError('Incomplete or reordered Workshop location grid')
    viewport = [0, 0, *SIZE]
    for element in elements:
        if element['measurement'] != measurement or not inside(element['bounds'], viewport):
            raise ProtocolError('Invalid painted Workshop bounds')
        glyph = element['glyph_bounds']
        if glyph is None:
            if element['glyph_measurement'] is not None:
                raise ProtocolError('Workshop label measurement without painted glyphs')
        elif element['glyph_measurement'] != 'glyph-pixels' or not inside(glyph, element['bounds']):
            raise ProtocolError('Invalid painted Workshop glyph extent')


def validate_output(output):
    if output['space'] != VIEWPORT_SPACE or output['size'] != SIZE:
        raise ProtocolError('Unexpected original Workshop screenshot coordinates')
    points = output['trace']
    if [(point['action'], point['modal_state']) for point in points] != list(zip(STEPS, PANELS, strict=True)):
        raise ProtocolError('Incomplete original nested Workshop location trace')
    for point in points:
        modal = point['modal_state']
        roster, presets, picker = (point[key] for key in ('roster', 'presets', 'weapon_picker'))
        if not modal:
            if roster or presets or picker:
                raise ProtocolError('Closed Workshop retained painted locations')
            continue
        validate_group(roster, 1, 10, 'painted-frame')
        validate_group(presets, 7, 2, 'painted-control')
        if [element['label'] for element in presets] != [label for row in PRESETS for label in row]:
            raise ProtocolError('Original Workshop presets differ from their observed labels')
        if modal == 2:
            validate_group(picker, 4, 5, 'visible-painted-frame')
            if not any(cell['glyph_bounds'] for cell in picker):
                raise ProtocolError('Weapon picker lacks painted labels')
        elif picker:
            raise ProtocolError('Weapon picker rectangles are active outside its modal')
