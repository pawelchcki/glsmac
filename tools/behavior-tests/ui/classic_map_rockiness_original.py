#!/usr/bin/env python3
"""Trace the classic original editor's single-tile rockiness change."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from compare import read_json, write_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_map_file_original as map_file
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import live_map_cost_context_original as map_input
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-map-rockiness.json'
SOURCE = 'TRCLOC.MP'
PAINTED = 'TRCLOC2.MP'
POINT = (527, 296)
TILE_DATA = 15 + 0xaa4
TILE_SIZE = 44
ACTIVE = 'EDITING: ROCKINESS'


def before_map_picker(image, ocr):
    title = map_file.label(image, ocr, (477, 160, 552, 180), 'LOAD', map_file.LOAD_INK)
    target_top = 252
    row = (359, target_top, 665, target_top + 17)
    source = map_file.label(image, ocr, (382, target_top + 1, 480, target_top + 17), SOURCE, editor.BLUE)
    default = map_file.label(image, ocr, (382, 209, 480, 225), 'PLANET.MP', map_file.DARK)
    return {'title': title, 'target': {'bounds': paint.bounds(image, row, {map_file.DARK}),
                                      'glyph': source},
            'initial_focus': {'glyph': default, 'bounds': paint.bounds(image, (359, 208, 665, 225),
                                                                       editor.SELECTED)}}


def tool_panel(image, ocr):
    return {'tool': editor.label(image, ocr, (554, 605, 718, 615), ACTIVE, editor.EDITOR_GREEN),
            'brush': editor.label(image, ocr, (554, 616, 612, 625), 'BRUSH SIZE:', editor.EDITOR_GREEN),
            'brush_value': editor.label(image, ocr, (611, 616, 628, 625), 'O', editor.EDITOR_GREEN),
            'tools': editor.cell_grid(image, 269, 583, 44, 19, 5, 5,
                                      {(17, 50, 79), (53, 61, 115), *editor.SELECTED})}


def selected_tile(image, ocr, expected):
    box = (175, 679, 241, 695)
    token = paint.text(image, box, hud.GREEN_TEXT, ocr, compact=True)
    row = re.fullmatch(r'\(([0-9]+),([0-9]+)\)', token)
    if not row:
        raise VisionError('original selected editor tile has incomplete coordinates')
    x, y = map(int, row.groups())
    if not (0 <= x < 80 and 0 <= y < 80 and x % 2 == y % 2):
        raise VisionError('original selected tile is outside the loaded map')
    height_box = (143, 616, 239, 637)
    height = paint.text(image, height_box, hud.GREEN_TEXT, ocr, compact=True)
    if not re.fullmatch(r'ELEV:[0-9]+M', height):
        raise VisionError('original selected editor tile lacks a displayed elevation')
    return {'coordinates': [x, y], 'coordinate_bounds': paint.bounds(image, box, {hud.GREEN_TEXT}),
            'conditions': editor.label(image, ocr, (144, 636, 235, 651), expected, hud.GREEN_TEXT),
            'elevation': {'label': height, 'bounds': paint.bounds(image, height_box, {hud.GREEN_TEXT})},
            'pane': hud.frame(image, (138, 568, 242, 701), hud.GREEN_OUTLINE),
            'tool_panel': tool_panel(image, ocr)}


def view(image, ocr, menu_vision, spec):
    name = spec['view']
    result = {'view': name}
    if name == 'load-list':
        return {**result, 'dialog': before_map_picker(image, ocr)}
    if name == 'load-selected':
        return {**result, 'dialog': map_file.load_dialog(image, ocr)}
    if name == 'save':
        filenames = tuple(sorted((*map_file.STOCK_FILES, *spec['files'])))
        name = spec['name']
        if name == 'TRCLOC2' and spec['selected']:
            # The shared Windows reader's extra left column is white for this
            # shorter basename. The measured selection isolates its real ink.
            dialog = map_file.save_dialog(image, ocr, 'ITRCLOC2', True, filenames)
            dialog['filename'] = map_file.label(image, ocr, dialog['selection'], name, map_file.WHITE)
        else:
            dialog = map_file.save_dialog(image, ocr, name, spec['selected'], filenames)
        return {**result, 'dialog': dialog}
    if name == 'tile':
        if editor.menus.observe(image, menu_vision)['headers']:
            raise VisionError('waiting for the original editor menu to close on the tile')
        return {**result, 'tile': selected_tile(image, ocr, spec['conditions'])}
    if name in ('editor-empty', 'editor-with-unit'):
        return {**result, 'menu': editor.menu(image, ocr, menu_vision, None, True),
                'hud': map_file.editor_state(image, ocr, name == 'editor-with-unit')}
    if map_file.has_windows_save(image) or image.getpixel((354, 155)) == (73, 108, 61):
        raise VisionError('waiting for the original editor file dialog to close')
    index = {'root': None, 'warning': None, 'scenario': 6, 'edit-map': 7, 'rockiness': None}[name]
    result['menu'] = editor.menu(image, ocr, menu_vision, index, spec.get('active', False))
    if name == 'warning':
        result['dialog'] = editor.warning(image, ocr, spec['choice'] == 1)
    if name == 'rockiness':
        result['tool'] = tool_panel(image, ocr)
    return result


def bounds(previous, control):
    if control == 'map-tile':
        # The original direct pick lives in the map viewport above the HUD.
        return (280, 80, 780, 500)
    if control == 'load-source':
        return previous['dialog']['target']['bounds']
    return editor.control_bounds(previous, control)


def changes(initial, current):
    profile = map_file.map_profile(initial)
    if profile != map_file.map_profile(current):
        raise ProtocolError('original editor changed the authored dimensions or file profile')
    side = profile['width'] // 2
    count = profile['tiles']
    output = []
    for index in range(count):
        at = TILE_DATA + index * TILE_SIZE + 5
        old, new = initial[at] >> 6, current[at] >> 6
        if old != new:
            y, column = divmod(index, side)
            output.append({'tile': [2 * column + y % 2, y], 'before': old, 'after': new})
    return output


def capture(driver, ocr, menu_vision, directory, config, initial):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(editor.LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh original terrain paint differs from the prior original opening')
    maps = driver.executable.parent / 'maps'
    trace, absolute = [], []
    target = None
    displayed_height = None
    for action in config['actions']:
        if 'type' in action:
            subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '100', action['type']],
                           env=driver.env, check=True, timeout=10)
        else:
            previous = trace[-1]['locations'] if trace else None
            left, top, right, bottom = bounds(previous, action['control'])
            x, y = action['click']
            if action['control'] == 'map-tile' and (x, y) != POINT:
                raise ProtocolError('classic rockiness route changed its declared viewport pointer')
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('classic map editor input misses the measured control')
            driver.click(x, y)
        data = landing.settled(driver, ocr, directory / f"{action['id']}.png",
                               lambda image: view(image, ocr, menu_vision, action['observe']))
        item = {'action': action, 'locations': data}
        if 'tile' in data:
            tile = dict(data['tile'])
            coordinates = tile.pop('coordinates')
            elevation = tile.pop('elevation')
            if target is None:
                target, displayed_height = coordinates, elevation['label']
            if coordinates != target or elevation['label'] != displayed_height:
                raise ProtocolError('classic editor changed the selected tile or its original elevation')
            absolute.append({'id': action['id'], 'coordinates': coordinates, 'bounds': tile.pop('coordinate_bounds'),
                             'elevation': elevation})
            tile['position'] = 'selected-map-tile'
            tile['elevation'] = 'same-displayed-elevation'
            item['locations'] = {**data, 'tile': tile}
        if 'export' in action:
            path, = [path for path in maps.iterdir() if path.name.upper() == action['export']]
            raw = path.read_bytes()
            (directory / action['export']).write_bytes(raw)
            diff = changes(initial, raw)
            expected = [{'tile': target, 'before': 0, 'after': 1}] if action['export'] == PAINTED else []
            if diff != expected:
                raise ProtocolError('classic original export disagrees with the measured selected tile rockiness')
            item['rockiness'] = {'map': map_file.map_profile(raw), 'changed_tiles': len(diff),
                                 'changed_selection': [{**row, 'tile': 'selected-map-tile'} for row in diff]}
        trace.append(item)
    write_json(directory / 'absolute-tile-coordinates.json', absolute)
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic rockiness paint case')
    case, = request['cases']
    modules = (classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs, hud,
               landing, map_file, map_input, paint)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    initial = map_input.arid_map(80, 80)
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-map-rockiness-', dir=args.artifacts))
    print(f'Private original classic map rockiness captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        vision = editor.menus.glyphs.IngameMenuVision()
        close.callback(vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        (driver.executable.parent / 'maps' / SOURCE).write_bytes(initial)
        (directory / SOURCE).write_bytes(initial)
        output = capture(driver, ocr, vision, directory, case['input'], initial)
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256, map_sha256=hashlib.sha256(initial).hexdigest())
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
