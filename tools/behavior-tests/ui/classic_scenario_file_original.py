#!/usr/bin/env python3
"""Record original classic scenario Save and Load and restored editor values."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from compare import read_json, write_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import classic_scenario_victory_original as victory
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-scenario-file.json'
FILENAME = 'TRCSTUDY.SC'
FILE_SIGNATURE = b'TERRAN\0\x1a'
TEAL = (71, 144, 161)
NAVY = (13, 23, 36)
LIST_DARK = (35, 59, 34)
FRAME = (73, 108, 61)
ICONS = {(183, 204, 198), (116, 144, 144), (78, 131, 135)}


def file_rows(image, ocr, mode, present):
    labels = ['..', 'ALPHA CENTAURI SCENARIOS']
    if present:
        labels.append(FILENAME)
    selected = 2 if mode == 'load' else 0
    rows = []
    for index, text in enumerate(labels):
        top = 186 + index * 22
        focused = editor.selection(image, index == selected, text, (646, top + 7))
        ink = NAVY if focused else editor.BLUE
        area = (382, top + 1, 620, top + 17)
        icon = paint.bounds(image, (361, top, 380, top + 16), ICONS)
        glyph = paint.bounds(image, area, {ink})
        if text == 'ALPHA CENTAURI SCENARIOS':
            editor.label(image, ocr, area, text)
        bounds = (paint.bounds(image, (359, top, 665, top + 17), editor.SELECTED)
                  if focused else paint.union([icon, glyph]))
        rows.append({'name': text, 'bounds': bounds, 'icon': icon, 'glyph_bounds': glyph, 'selected': focused})
    return rows


def filename_entry(image, ocr, mode, typing):
    field = paint.bounds(image, (359, 473, 666, 498), {editor.BLUE})
    cursor = [x for x in range(field[0] + 1, field[2] - 1) if image.getpixel((x, 493)) == editor.BLUE]
    if len(cursor) > 1:
        raise VisionError('original scenario filename caret has more than one painted column')
    right_edge = cursor[0] if cursor else field[2] - 1
    selection = None
    if typing:
        text_box = (365, 481, right_edge, 492)
        ink = editor.BLUE
    else:
        selection = paint.bounds(image, (365, 479, right_edge, 493), {editor.BLUE})
        left, top, right, bottom = selection
        text_box = (left + 1, top + 1, right - 1, bottom - 1)
        ink = NAVY
    glyph = paint.bounds(image, text_box, {ink})
    result = {'field': field, 'selection': selection, 'glyph_bounds': glyph}
    if typing or mode == 'load':
        read = paint.text(image, text_box, ink, ocr, compact=True)
        if read.removesuffix('|').replace('.', '') != FILENAME.replace('.', ''):
            raise VisionError('waiting for the actual scenario filename in the original entry field')
        result['name'] = FILENAME
    return result


def picker(image, ocr, mode, spec):
    return {'frame': paint.bounds(image, (352, 153, 674, 548), {FRAME}),
            'title': editor.label(image, ocr, (477, 160, 551, 181), mode.upper(), TEAL),
            'list_frame': paint.bounds(image, (355, 180, 667, 476), {LIST_DARK}),
            'entries': file_rows(image, ocr, mode, spec['present']),
            'filename': filename_entry(image, ocr, mode, spec.get('typing', False)),
            'ok': editor.button(image, ocr, (362, 501, 511, 525), (422, 504, 453, 521), 'OK'),
            'cancel': editor.button(image, ocr, (512, 501, 663, 525), (552, 504, 626, 521), 'CANCEL')}


def read_view(image, ocr, menu_vision, spec):
    kind = spec['view']
    if kind in ('save', 'load'):
        return {'view': kind, 'dialog': picker(image, ocr, kind, spec)}
    if kind == 'root':
        border = sum(image.getpixel((x, 154)) == FRAME for x in range(355, 668))
        if border > 300:
            raise VisionError('waiting for the original scenario selector to close')
    if not spec.get('restored_map'):
        return victory.view(image, ocr, menu_vision, spec)
    result = victory.view(image, ocr, menu_vision, {'view': 'root'})
    terrain_slot = image.crop((732, 610, 756, 651))
    if any(pixel in editor.NORMAL | editor.SELECTED for pixel in terrain_slot.getdata()):
        raise VisionError('waiting for the original reloaded editor side controls')
    result['selected_unit'] = landing.caption(image, ocr, paint, (32, 637, 118, 655),
                                              'SCOUT PATROL', hud.GREEN_TEXT, compact=True)
    result['campaign_year'] = landing.caption(image, ocr, paint, (784, 726, 900, 741),
                                               'MISSION YEAR 2101', hud.TEAL_TEXT, compact=True)
    result['editor_toolbar'] = {
        'panel': paint.bounds(image, (259, 574, 764, 687), {editor.OUTLINE}),
        'mode': editor.label(image, ocr, (554, 605, 718, 615), 'EDITING: ELEVATIONS', editor.EDITOR_GREEN),
        'side_buttons': {'map': paint.bounds(image, (732, 584, 756, 608), editor.NORMAL),
                         'terrain': None,
                         'information': paint.bounds(image, (732, 650, 756, 677), editor.NORMAL)},
    }
    return result


def file_profile(data):
    if len(data) < 100000 or not data.startswith(FILE_SIGNATURE):
        raise ProtocolError('the original did not produce readable classic scenario data')
    version, = struct.unpack_from('<I', data, len(FILE_SIGNATURE))
    if version != 86:
        raise ProtocolError('unexpected original scenario file version')
    return {'format': 'classic-original-scenario', 'version': version}


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(editor.LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh classic scenario file run differs from its prior original landing')
    active_file = driver.executable.parent / 'scenarios' / FILENAME
    saved = None
    trace = []
    for step in config['actions']:
        if 'type' in step:
            subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '100', step['type']],
                           env=driver.env, check=True, timeout=10)
        else:
            previous = trace[-1]['locations'] if trace else None
            left, top, right, bottom = victory.control(previous, step['control'])
            x, y = step['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('classic original scenario file action misses the measured control')
            driver.click(x, y)
        locations = landing.settled(driver, ocr, directory / f"{step['id']}.png",
                                    lambda image: read_view(image, ocr, menu_vision, step['observe']))
        row = {'action': step, 'locations': locations}
        if step.get('file') == 'absent' and active_file.exists():
            raise ProtocolError('original canceled Save created the private scenario file')
        if step.get('file') == 'written':
            saved = active_file.read_bytes()
            row['file_profile'] = file_profile(saved)
            (directory / FILENAME).write_bytes(saved)
            write_json(directory / 'private-file-receipt.json', {'bytes': len(saved), 'sha256': hashlib.sha256(saved).hexdigest()})
        if step.get('file') == 'same':
            if saved is None or active_file.read_bytes() != saved:
                raise ProtocolError('original Load changed the private scenario file')
            row['file_profile'] = file_profile(saved)
        trace.append(row)
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic scenario file case')
    case, = request['cases']
    modules = (classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs, hud, landing, paint, victory)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-scenario-file-', dir=args.artifacts))
    print(f'Private original classic scenario file captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        menu_vision = editor.menus.glyphs.IngameMenuVision()
        close.callback(menu_vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, menu_vision, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
