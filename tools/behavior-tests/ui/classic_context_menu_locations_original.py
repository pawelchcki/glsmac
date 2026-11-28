#!/usr/bin/env python3
"""Measure classic map context menus and exercise an original Zoom to Base action."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_landing_locations_original as landing
from ui import classic_map_preferences_original as map_prefs
from ui import classic_menu_locations_original as classic
from ui import classic_preferences_gamma_original as prefs
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-context-menu-locations.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
DETAIL = 'DETAILED RIGHT-CLICK MENUS.'
PREF_STATES = {'advanced-open': False, 'detailed-on': True, 'advanced-reopen': True,
               'advanced-restore': True, 'detailed-off': False}
POPMENU = {'simple-context': False, 'detailed-context': True, 'restored-context': False}


def preferences(image, ocr, checked):
    point = prefs.preferences(image, ocr, 'advanced')
    if [row['checked'] for row in point['rows'] if row['label'] == DETAIL] != [checked]:
        raise VisionError('classic original Detailed Right-click Menus has not settled')
    return point


def move_rect(rect, dx, dy):
    if rect is None:
        return None
    return [rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy]


def context_menu(image, vision, pointer, detailed):
    left = pointer[0] + 1
    canvas = vision.vision.Image.new('RGB', image.size)
    # The existing child-menu reader uses x=140. Only the measurement image is
    # translated. Original viewport coordinates are restored immediately.
    canvas.paste(image.crop((left, 0, left + 330, image.height)), (140, 0))
    rows = vision.child(canvas)
    if not rows or len(rows) != (24 if detailed else 21):
        raise VisionError('classic right-click menu has not reached the capital context and mode')
    measured = menus.child_locations(canvas, {'header_index': None, 'rows': rows})
    dx = left - 140
    outer = move_rect(measured['bounds'], dx, 0)
    expected_top = 1 if detailed else pointer[1] + 2
    if outer[1] != expected_top:
        raise VisionError('classic right-click menu does not have the observed vertical placement')
    rects = ('bounds', 'glyph_bounds', 'right_glyph_bounds')
    absolute_rows = [{**row, **{key: move_rect(row[key], dx, 0) for key in rects}}
                     for row in measured['rows']]
    if sum(row.get('label') == 'ZOOM TO BASE' for row in absolute_rows) != 1:
        raise VisionError('classic right-click menu has no measured capital Zoom to Base command')
    label = 'viewport-top' if detailed else 'pointer-plus-two'
    return {'view': 'context', 'anchor': label, 'bounds': outer, 'rows': absolute_rows}


def relative(point):
    if point['view'] != 'context':
        return point
    left, top = point['bounds'][:2]
    rects = ('bounds', 'glyph_bounds', 'right_glyph_bounds')
    return {**point, 'coordinate_space': 'context-menu-origin-top-left',
            'bounds': move_rect(point['bounds'], -left, -top),
            'rows': [{**row, **{key: move_rect(row[key], -left, -top) for key in rects}}
                     for row in point['rows']]}


def dispatch(driver, action, before, pointer):
    if 'right_click' in action:
        x, y = pointer
        subprocess.run(['xdotool', 'mousemove', '--sync', str(x), str(y), 'sleep', '.18',
                        'mousedown', '3', 'sleep', '.18', 'mouseup', '3'],
                       env=driver.env, check=True, timeout=10)
        return
    if 'key' in action:
        if action['key'] == 'Escape':
            driver.key('Escape')
        else:
            subprocess.run(['xdotool', 'key', '--clearmodifiers', action['key']],
                           env=driver.env, check=True, timeout=10)
        return
    if 'context_command' in action:
        row, = [entry for entry in before['rows'] if entry.get('label') == action['context_command']]
        x, y, right, bottom = row['bounds']
        driver.click((x + right) // 2, (y + bottom) // 2)
        return
    name = action['control']
    if before['view'] == 'advanced':
        if name in before['controls']:
            box = before['controls'][name]['painted_bounds']
        else:
            entry, = [row for row in before['rows'] if row['label'] == name]
            box = entry['checkbox_bounds']
    elif before['view'] == 'city-tour':
        box = before['guide']['buttons'][name]['plate_bounds']
    else:
        box = before['controls'][name]
    x, y = action['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('classic original context-menu action misses the observed control')
    driver.click(x, y)


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    known, = read_json(LANDING_RECORD)['observations']
    if config['landing_prefix'] != known['id'] or canonical(prefix) != canonical(known['output']):
        raise ProtocolError('classic landing differs from its independent original recording')
    with ocr.Image.open(directory / 'map-after-close.png') as initial:
        bounds = map_prefs.zoom.name_glyph_bounds(initial.convert('RGB'), ocr, map_prefs.BASE_NAME)
    click = config['capital_click']
    pointer = (click['x'], bounds[1] - click['above_base_name'])
    trace = []
    before = None
    private = {'capital_label': bounds, 'right_click': list(pointer), 'contexts': {}}
    for action in config['actions']:
        identity = action['id']
        dispatch(driver, action, before, pointer)
        if identity in POPMENU:
            read = lambda image: context_menu(image, menu_vision, pointer, POPMENU[identity])
        elif identity in PREF_STATES:
            read = lambda image: preferences(image, ocr, PREF_STATES[identity])
        elif identity in {'zoom-to-base', 'city-ready'}:
            read = lambda image: city.city_view(image, ocr, tour=identity == 'zoom-to-base')
        else:
            read = lambda image: {'view': 'map', **landing.read_map(image, ocr, paint, hud)}
        before = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        if before['view'] == 'context':
            private['contexts'][identity] = before
        trace.append({'action': action, 'locations': relative(before)})
    (directory / 'absolute-context-locations.json').write_text(canonical(private) + '\n')
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic map context-menu case')
    case, = request['cases']
    modules = (city, classic, hud, landing, map_prefs, menus, menus.glyphs, paint, prefs)
    files = (Path(__file__), CASES, LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-context-', dir=args.artifacts))
    print(f'Private original classic context-menu captures: {directory}', file=sys.stderr, flush=True)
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
