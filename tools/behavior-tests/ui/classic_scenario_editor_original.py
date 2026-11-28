#!/usr/bin/env python3
"""Measure the original classic Scenario Editor and map brush controls."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_menu_modes_original as classic_menus
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-scenario-editor.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
NORMAL = {(28, 80, 99), (103, 91, 181)}
SELECTED = {(104, 140, 196), (120, 164, 212)}
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
OUTLINE = (49, 78, 44)
EDITOR_GREEN = (116, 156, 56)
EDITOR_GOLD = ((184, 192, 96), (212, 208, 116))
BRUSHES = ('SINGLE SQUARE', 'CROSS', *(f'RADIUS {radius}' for radius in range(1, 9)))


def label(image, ocr, box, expected, color=BLUE):
    return landing.caption(image, ocr, paint, box, expected, color)


def button(image, ocr, face, ink, expected):
    return {'bounds': paint.bounds(image, face, NORMAL),
            'glyph': label(image, ocr, ink, expected, BLACK)}


def selection(image, expected, control, point):
    selected = image.getpixel(point) in SELECTED
    if selected != expected:
        raise VisionError(f'waiting for the original {control} selection')
    return selected


def warning(image, ocr, affirmative):
    choices = {}
    for index, (name, y) in enumerate((('NO', 340), ('YES', 362))):
        selected = selection(image, index == int(affirmative), name, (715, y + 10))
        region = (214, y + 2, 245, y + 18)
        if name == 'YES':
            # This short original font is consistently ambiguous in OCR. The
            # declared ordinal is corroborated by the subsequent editor state.
            ink = {'bounds': paint.bounds(image, region, {BLACK})}
        else:
            ink = label(image, ocr, region, name, BLACK)
        choices[name.lower()] = {'bounds': paint.bounds(image, (211, y, 810, y + 20),
                                                       SELECTED if selected else NORMAL),
                                 'glyph': ink, 'selected': selected}
    return {'title': label(image, ocr, (410, 259, 614, 281), 'SCENARIO EDITOR'),
            'frame': paint.bounds(image, (203, 255, 820, 385), {OUTLINE}),
            'prompt': [label(image, ocr, (209, 289, 812, 310),
                             'USE OF THE SCENARIO EDITOR IS CONSIDERED CHEATING AND WILL BE PERMANENTLY MARKED ON'),
                       label(image, ocr, (209, 310, 814, 332), 'YOUR GAME SCORE. ACTIVATE EDITOR?')],
            'choices': choices, 'ok': button(image, ocr, (211, 391, 810, 413), (490, 395, 531, 410), 'OK')}


def brush_popup(image, ocr, index):
    choices = {}
    for ordinal, name in enumerate(BRUSHES):
        y = 273 + 22 * ordinal
        selected = selection(image, ordinal == index, name, (710, y + 8))
        choices[name] = {'bounds': paint.bounds(image, (182, y, 840, y + 21),
                                               SELECTED if selected else NORMAL),
                         'glyph': label(image, ocr, (184, y + 2, 301, y + 19), name, BLACK),
                         'selected': selected}
    return {'title': label(image, ocr, (410, 240, 615, 261), 'SELECT BRUSH STYLE'),
            'frame': paint.bounds(image, (169, 234, 854, 538), {OUTLINE}),
            'choices': choices,
            'ok': button(image, ocr, (182, 506, 509, 529), (329, 509, 360, 526), 'OK'),
            'cancel': button(image, ocr, (513, 506, 840, 529), (636, 509, 720, 526), 'CANCEL')}


def cell_grid(image, left, top, width, height, columns, rows, colors):
    grid = []
    for row in range(rows):
        for column in range(columns):
            x, y = left + column * width, top + row * height
            region = (x, y, x + width, y + height)
            grid.append({'column': column, 'row': row, 'paint': paint.bounds(image, region, colors)})
    return grid


def editor_hud(image, ocr, brush, topology):
    digit = (611, 616, 628, 625)
    value = paint.text(image, digit, EDITOR_GREEN, ocr)
    # The small original zero is read as a capital O in isolation.
    if value.replace('O', '0') != str(brush):
        raise VisionError('waiting for the original editor brush value')
    rain_box = (595, 637, 718, 648)
    rain_pixels = list(image.crop(rain_box).getdata())
    rain_ink = max(EDITOR_GOLD, key=rain_pixels.count)
    status = {
        'file-label': label(image, ocr, (554, 592, 577, 604), 'FILE:', EDITOR_GREEN),
        'file-value-glyphs': paint.bounds(image, (577, 592, 718, 605), set(EDITOR_GOLD)),
        'edit-tool': label(image, ocr, (554, 605, 718, 615), 'EDITING: ELEVATIONS', EDITOR_GREEN),
        'brush-label': label(image, ocr, (554, 616, 612, 625), 'BRUSH SIZE:', EDITOR_GREEN),
        'brush-value': {'value': brush, 'bounds': paint.bounds(image, digit, {EDITOR_GREEN})},
        'world': label(image, ocr, (554, 626, 718, 637), f'MAP SIZE: 40X80 {topology}', EDITOR_GREEN),
        'rainfall-label': label(image, ocr, (554, 637, 596, 648), 'RAINFALL:', EDITOR_GREEN),
        'rainfall-value': label(image, ocr, rain_box, 'MOIST', rain_ink),
        'play-mode-glyphs': paint.bounds(image, (554, 648, 718, 661), set(EDITOR_GOLD)),
    }
    side = {key: paint.bounds(image, (732, y, 756, y + height), SELECTED if key == 'terrain' else NORMAL)
            for key, y, height in (('map', 584, 24), ('terrain', 610, 41), ('information', 650, 27))}
    return {'panel': paint.bounds(image, (259, 574, 764, 687), {OUTLINE}),
            'tools': cell_grid(image, 269, 583, 44, 19, 5, 5,
                               {(17, 50, 79), (53, 61, 115), *SELECTED}),
            'swatches': cell_grid(image, 497, 593, 25, 25, 2, 3,
                                  {(136, 12, 12), (32, 8, 6), (224, 44, 20)}),
            'status': status, 'side_buttons': side}


def menu(image, ocr, vision, index, active):
    observed = classic_menus.menu_projection(image, vision, index)
    child = observed['child']
    if child is None:
        return observed
    first = child['rows'][0]
    if index == 6:
        row = child['rows'][1]
        expected = 'OMNISCIENT VIEW'
    else:
        row = first
        expected = 'SAVE MAP'
    if row['label'] != expected or (row['tone'] == 'light') != active:
        raise VisionError('waiting for original Scenario Editor menu availability')
    if active:
        name, shortcut = ('ACTIVATE SCENARIO EDITOR', 'CTRL+K') if index == 6 else ('CHANGE BRUSH SIZE', '7')
        target, = [item for item in child['rows'] if item.get('label') == name]
        if not target['right_glyph_bounds']:
            raise VisionError('waiting for the enabled original editor shortcut')
        target['measured_shortcut'] = label(image, ocr, target['right_glyph_bounds'], shortcut, (176, 212, 235))
    return observed


def read_frame(image, ocr, menu_vision, expected):
    view = expected['view']
    observed = {'view': view}
    if view == 'map':
        if menus.observe(image, menu_vision)['headers']:
            raise VisionError('waiting for the original gameplay menu to close')
        return {**observed, 'hud': landing.read_map(image, ocr, paint, hud)}
    if view in ('root', 'scenario', 'edit-map'):
        index = {'root': None, 'scenario': 6, 'edit-map': 7}[view]
        observed['menu'] = menu(image, ocr, menu_vision, index, expected.get('active', False))
    else:
        observed['menu'] = menu(image, ocr, menu_vision, None, expected.get('active', False))
        if view == 'warning':
            observed['dialog'] = warning(image, ocr, expected['choice'] == 1)
        elif view == 'brush':
            observed['dialog'] = brush_popup(image, ocr, expected['choice'])
        else:
            observed['dialog'] = {
                'title': label(image, ocr, (414, 259, 610, 282), 'SCENARIO EDITOR'),
                'frame': paint.bounds(image, (261, 255, 762, 318), {OUTLINE}),
                'prompt': label(image, ocr, (268, 287, 455, 313), f"MAP SET TO {expected['shape']}."),
                'ok': button(image, ocr, (269, 320, 753, 344), (490, 325, 531, 340), 'OK'),
            }
    if 'brush' in expected and view != 'edit-map':
        observed['editor'] = editor_hud(image, ocr, expected['brush'], expected['topology'])
    if expected.get('notice'):
        observed['notice'] = label(image, ocr, (426, 522, 607, 542), expected['notice'], (232, 212, 140))
    return observed


def control_bounds(previous, control):
    if control == 'menu':
        return (0, 521, 130, 555)
    role, name = control.split(':', 1)
    if role == 'header':
        rows = previous['menu']['headers']
    elif role == 'command':
        rows = previous['menu']['child']['rows']
    elif role == 'choice':
        return previous['dialog']['choices'][name]['bounds']
    else:
        return previous['dialog'][name]['bounds']
    row, = [item for item in rows if item.get('label') == name]
    return row['bounds']


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh original Scenario Editor run differs from the accepted classic landing')
    trace = []
    for option in config['actions']:
        if 'key' in option:
            driver.key(option['key'])
        else:
            previous = trace[-1]['locations'] if trace else None
            left, top, right, bottom = control_bounds(previous, option['control'])
            x, y = option['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('classic Scenario Editor click misses the measured control')
            driver.click(x, y)
        read = lambda image: read_frame(image, ocr, menu_vision, option['observe'])
        locations = landing.settled(driver, ocr, directory / f"{option['id']}.png", read)
        trace.append({'action': option, 'locations': locations})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic Scenario Editor case')
    case, = request['cases']
    modules = (classic, classic_menus, hud, landing, menus, menus.glyphs, paint)
    files = (Path(__file__), CASES, LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-editor-', dir=args.artifacts))
    print(f'Private original classic Scenario Editor captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        menu_vision = menus.glyphs.IngameMenuVision()
        close.callback(menu_vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, menu_vision, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
