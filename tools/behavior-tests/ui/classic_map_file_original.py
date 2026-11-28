#!/usr/bin/env python3
"""Measure original classic editor map-file dialogs and actual map I/O."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-map-file.json'
STOCK_FILES = ('PLANET.MP', 'PLANETX.MP', 'XPLANET.MP', 'XPLANETX.MP')
FIRST_NAME = 'TRCLOC.MP'
SECOND_NAME = 'TRCLOC2.MP'
SAVE_BG = (245, 245, 245)
SELECT_BG = (48, 150, 250)
WHITE = (255, 255, 255)
BLACK = editor.BLACK
DARK = (13, 23, 36)
LOAD_INK = (71, 144, 161)
SAVE_EDGES = {(106, 106, 106), (166, 166, 166), (227, 227, 227)}


def label(image, ocr, box, text, color):
    return landing.caption(image, ocr, paint, box, text, color, compact=True)


def save_button(image, ocr, identity, top):
    box = (335, top, 418, top + 24)
    return {'bounds': paint.bounds(image, box, SAVE_EDGES),
            'glyph': label(image, ocr, (354, top + 4, 407, top + 20), identity, BLACK)}


def save_files(image, ocr, names):
    entries = []
    for index, name in enumerate(names):
        top = 65 + 17 * index
        glyph = label(image, ocr, (27, top, 102, top + 15), name, BLACK)
        icon = paint.bounds(image, (10, top - 1, 26, top + 16), {(129, 129, 129), (166, 166, 166)})
        entries.append({'name': name, 'icon': icon, 'glyph': glyph})
    return entries


def has_windows_save(image):
    return all(image.getpixel(point) == SAVE_BG for point in ((3, 30), (422, 30), (3, 267), (422, 267)))


def save_dialog(image, ocr, filename, selected, names):
    if not has_windows_save(image):
        raise VisionError('waiting for original classic Windows save dialog body')
    name_box = (103, 211, 209, 227)
    selection = paint.bounds(image, name_box, {SELECT_BG}) if selected else None
    if selection:
        left, top, right, bottom = selection
        filename_label = label(image, ocr, (left - 1, top + 1, right, bottom - 1), filename, WHITE)
        filename_label['bounds'] = paint.bounds(image, selection, {WHITE})
    else:
        filename_label = label(image, ocr, name_box, filename, BLACK)
    tools = []
    for index, (left, right) in enumerate(((282, 308), (312, 338), (342, 370), (375, 397), (398, 422))):
        tool = paint.spatial.measure_bounds(image, (left, 33, right, 56), lambda p: p != SAVE_BG)
        tools.append({'index': index, 'paint': tool})
    controls = {
        'directory': paint.bounds(image, (76, 33, 274, 56), SAVE_EDGES),
        'list': paint.bounds(image, (8, 60, 418, 201), SAVE_EDGES),
        'filename': paint.bounds(image, (97, 207, 323, 231), SAVE_EDGES),
        'filter': paint.bounds(image, (97, 236, 323, 261), SAVE_EDGES),
    }
    return {'frame': paint.bounds(image, (3, 29, 423, 268), {SAVE_BG}), 'controls': controls,
            'labels': {'directory': label(image, ocr, (8, 36, 65, 54), 'SAVE IN:', BLACK),
                       'folder': label(image, ocr, (95, 35, 141, 52), 'MAPS', BLACK),
                       'filename': label(image, ocr, (9, 211, 79, 227), 'FILE NAME:', BLACK),
                       'filter': label(image, ocr, (9, 239, 90, 257), 'FILES OF TYPE:', BLACK),
                       'file-type': label(image, ocr, (102, 239, 180, 257), 'MAP FILES', BLACK)},
            'filename': filename_label, 'selection': selection, 'entries': save_files(image, ocr, names),
            'toolbar': tools, 'save': save_button(image, ocr, 'SAVE', 207),
            'cancel': save_button(image, ocr, 'CANCEL', 236)}


def load_dialog(image, ocr):
    title = label(image, ocr, (477, 160, 552, 180), 'LOAD', LOAD_INK)
    names = ('..', *STOCK_FILES[:2], FIRST_NAME, *STOCK_FILES[2:])
    rows = []
    for index, name in enumerate(names):
        top = 186 + 22 * index
        selected = editor.selection(image, name == FIRST_NAME, name, (646, top + 7))
        ink_color = DARK if selected else editor.BLUE
        region = (382, top + 1, 480, top + 17)
        # The Windows dialog independently reads the stock catalog names. The
        # classic game's small file-list font is ambiguous for the longer ones.
        if name in ('..', 'PLANETX.MP', 'XPLANETX.MP'):
            detail = {'bounds': paint.bounds(image, region, {ink_color})}
        else:
            detail = label(image, ocr, region, name, ink_color)
        icon = paint.bounds(image, (361, top, 380, top + 16), {(183, 204, 198), (116, 144, 144), LOAD_INK})
        bounds = paint.bounds(image, (359, top, 665, top + 17), editor.SELECTED if selected else {DARK})
        rows.append({'name': name, 'bounds': bounds, 'icon': icon, 'label': detail, 'selected': selected})
    return {'frame': paint.bounds(image, (352, 153, 674, 548), {(73, 108, 61)}), 'title': title,
            'entries': rows, 'filename': label(image, ocr, (368, 480, 437, 493), FIRST_NAME, DARK),
            'filename_selection': paint.bounds(image, (363, 478, 447, 495), {(92, 124, 188)}),
            'filename_field': paint.bounds(image, (360, 475, 664, 498), {(92, 124, 188)}),
            'ok': editor.button(image, ocr, (362, 501, 511, 524), (422, 504, 453, 521), 'OK'),
            'cancel': editor.button(image, ocr, (512, 501, 662, 524), (552, 504, 626, 521), 'CANCEL')}


def editor_state(image, ocr, active_unit):
    detail = editor.editor_hud(image, ocr, 0, 'ROUND')
    unit_glyphs = image.crop((7, 633, 132, 726)).getdata()
    stack_glyphs = image.crop((142, 706, 763, 755)).getdata()
    if active_unit:
        detail['unit'] = label(image, ocr, (32, 637, 118, 655), 'SCOUT PATROL', hud.GREEN_TEXT)
    elif hud.GREEN_TEXT in unit_glyphs or (0, 255, 0) in stack_glyphs:
        raise VisionError('waiting for the original map-load unit and stack panes to clear')
    detail['unit_pane'] = hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE)
    detail['stack_pane'] = hud.frame(image, (138, 701, 765, 762), hud.GREEN_OUTLINE)
    detail['mission_year'] = label(image, ocr, (784, 726, 900, 741), 'MISSION YEAR 2101', hud.TEAL_TEXT)
    return detail


def view(image, ocr, vision, expected):
    kind = expected['view']
    if kind == 'save':
        files = (*STOCK_FILES[:2], FIRST_NAME, *STOCK_FILES[2:]) if expected.get('has_saved') else STOCK_FILES
        return {'view': kind, 'dialog': save_dialog(image, ocr, expected['filename'], expected['selected'], files)}
    if kind == 'load':
        return {'view': kind, 'dialog': load_dialog(image, ocr)}
    if has_windows_save(image) or image.getpixel((354, 155)) == (73, 108, 61):
        raise VisionError('waiting for the original map-file dialog to close')
    index = {'root': None, 'warning': None, 'scenario': 6, 'edit-map': 7}[kind]
    result = {'view': kind, 'menu': editor.menu(image, ocr, vision, index, expected.get('active', False))}
    if kind == 'warning':
        result['dialog'] = editor.warning(image, ocr, expected['choice'] == 1)
    if 'active_unit' in expected:
        result['editor'] = editor_state(image, ocr, expected['active_unit'])
    return result


def map_profile(data):
    if not data.startswith(b'TERRANMAP\0\x1a'):
        raise ProtocolError('unexpected original map signature')
    raw = struct.unpack_from('<7I', data, 11)
    version, width, height, _, _, _, tiles = raw
    if width * height != tiles * 2:
        raise ProtocolError('original map width, height and tile count disagree')
    return {'version': version, 'width': width, 'height': height, 'tiles': tiles, 'bytes': len(data)}


def private_maps(driver):
    directory = driver.executable.parent / 'maps'
    return {path.name.upper(): path.read_bytes() for path in directory.iterdir()
            if path.name.upper() in (FIRST_NAME, SECOND_NAME) and path.is_file()}


def capture(driver, ocr, vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    previous, = read_json(editor.LANDING_RECORD)['observations']
    if previous['id'] != config['landing_prefix'] or canonical(prefix) != canonical(previous['output']):
        raise ProtocolError('fresh original map-file case differs from its original classic landing')
    trace = []
    for action in config['actions']:
        if 'type' in action:
            subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '100', action['type']],
                           env=driver.env, check=True, timeout=10)
        else:
            before = trace[-1]['locations'] if trace else None
            left, top, right, bottom = editor.control_bounds(before, action['control'])
            x, y = action['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('original map-file click misses its measured control')
            driver.click(x, y)
        locations = landing.settled(driver, ocr, directory / f"{action['id']}.png",
                                    lambda image: view(image, ocr, vision, action['observe']))
        item = {'action': action, 'locations': locations}
        if 'files' in action:
            raw = private_maps(driver)
            if sorted(raw) != sorted(action['files']):
                raise ProtocolError('actual original map files differ from the declared Save or Cancel outcome')
            item['private_file_profiles'] = {name: map_profile(content) for name, content in raw.items()}
        trace.append(item)
    exports = private_maps(driver)
    for name, content in exports.items():
        (directory / name).write_bytes(content)
    first, second = exports[FIRST_NAME], exports[SECOND_NAME]
    count = map_profile(first)['tiles']
    tile_offsets = range(15 + 0xaa4, 15 + 0xaa4 + 44 * count, 44)
    return {'prefix': prefix, 'trace': trace, 'exact_resave': first == second,
            'same_first_four_tile_bytes': all(first[at:at + 4] == second[at:at + 4] for at in tile_offsets)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic editor map-file case')
    case, = request['cases']
    modules = (classic, editor, editor.classic_menus, hud, landing, menus, menus.glyphs, paint)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-map-file-', dir=args.artifacts))
    print(f'Private original classic map-file captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        vision = menus.glyphs.IngameMenuVision()
        close.callback(vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, vision, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
