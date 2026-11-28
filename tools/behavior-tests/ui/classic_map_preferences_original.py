#!/usr/bin/env python3
"""Measure the classic original warning pages and actual base-name visibility."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import map_zoom_original as zoom
from ui import audio_visual_locations_original as preferences
from ui import classic_first_turn_warning_original as turn
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-map-preferences.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
BASE_NAME = "GAIA'S LANDING"
BASE_NAME_COLOR = zoom.anchor.BASE_LABEL_COLOR
MAP_NAME = 'SHOW BASE NAMES.'
WARNING_TITLE = 'WARNING PREFERENCES'
MAP_TITLE = 'MAP PREFERENCES'
PAGES = {
    'warning-1': (WARNING_TITLE, 13, 'MORE'),
    'warning-2': (WARNING_TITLE, 4, 'BACK'),
    'map': (MAP_TITLE, 8, None),
}
STEPS = {
    'warning-open': ('warning-1', None), 'warning-more': ('warning-2', None), 'warning-back': ('warning-1', None),
    'map-options': ('map', True), 'draft-off': ('map', False), 'reopen': ('map', True),
    'draft-off-again': ('map', False), 'reopen-off': ('map', False), 'draft-on': ('map', True),
}


def rows(image, ocr):
    pixels = image.load()
    entries = []
    for top, bottom in preferences.bands(
            range(159, 485), lambda y: any(pixels[x, y] == preferences.TEXT for x in range(440, 872))):
        region = (440, top, 872, bottom)
        label = paint.text(image, region, preferences.TEXT, ocr)
        y = (top + bottom - 1) // 2
        bright = sum(min(pixel) > 105 for pixel in image.crop((420, y - 7, 435, y + 8)).getdata())
        if bright != 0 and not 30 <= bright <= 50:
            raise VisionError('classic original checkbox has ambiguous state')
        rectangle = paint.bounds(image, (418, y - 12, 437, y + 12), preferences.CHECKBOX_PAINT)
        entries.append({'label': label, 'label_bounds': paint.bounds(image, region, {preferences.TEXT}),
                        'checkbox_bounds': rectangle, 'checked': bright != 0})
    return entries


def panel(image, ocr, view, base_names):
    title, count, page_control = PAGES[view]
    pixels = image.load()
    controls = preferences.button_paint(image, pixels, ocr, (185, 148, 415, 536), 201)
    if set(controls) != set(preferences.contract.TABS + preferences.contract.ACTIONS):
        raise VisionError('classic original Preferences tabs and footer are incomplete')
    selected = [tab for tab in preferences.contract.TABS if controls[tab]['highlighted']]
    if selected != [title]:
        raise VisionError('classic original Preferences tab has not settled')
    switch = preferences.button_paint(image, pixels, ocr, (416, 503, 644, 536), 425)
    if set(switch) != ({page_control} if page_control else set()):
        raise VisionError('classic original Preferences overflow has not settled')
    choices = rows(image, ocr)
    if len(choices) != count:
        raise VisionError('classic original Preferences page is incomplete')
    if base_names is not None:
        checked = [row['checked'] for row in choices if row['label'] == MAP_NAME]
        if checked != [base_names]:
            raise VisionError('classic original Show Base Names control has not settled')
    return {'view': view, 'controls': controls, 'page_switch': switch,
            'frame': paint.bounds(image, (171, 144, 900, 548), {(73, 108, 61)}), 'rows': choices}


def map_view(image, ocr, base_names, old_bounds=None):
    visible = turn.map_year(image, ocr, 2101)
    try:
        bounds = zoom.name_glyph_bounds(image, ocr, BASE_NAME)
    except VisionError:
        bounds = None
    if bool(bounds) != base_names or (base_names and old_bounds is not None and bounds != old_bounds):
        raise VisionError('classic original Gaia’s Landing label is waiting for redraw')
    if not base_names:
        if old_bounds is None or BASE_NAME_COLOR in image.crop(old_bounds).getdata():
            raise VisionError('classic original Gaia’s Landing label still has matching paint')
    return {**visible, 'base_label': {'label': BASE_NAME, 'bounds': bounds} if bounds else None}


def dispatch(driver, step, prior):
    if 'key' in step:
        subprocess.run(['xdotool', 'key', '--clearmodifiers', step['key']],
                       env=driver.env, check=True, timeout=10)
        return
    identity = step['control']
    if identity in prior['controls']:
        box = prior['controls'][identity]['painted_bounds']
    elif identity in prior['page_switch']:
        box = prior['page_switch'][identity]['painted_bounds']
    else:
        row, = [entry for entry in prior['rows'] if entry['label'] == identity]
        box = row['checkbox_bounds']
    x, y = step['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('classic original Preferences input misses its measured control')
    driver.click(x, y)


def relative_map_label(point, anchor):
    label = point.get('base_label')
    if label is None:
        return point
    left, top, right, bottom = label['bounds']
    x, y = anchor[:2]
    relative = {**label, 'space': 'initial-base-label-origin-top-left',
                'bounds': [left - x, top - y, right - x, bottom - y]}
    return {**point, 'base_label': relative}


def capture(driver, ocr, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    frozen, = read_json(LANDING_RECORD)['observations']
    if config['landing_prefix'] != frozen['id'] or canonical(prefix) != canonical(frozen['output']):
        raise ProtocolError('classic landing no longer matches the independent original recording')
    initial = landing.settled(driver, ocr, directory / 'initial.png', lambda image: map_view(image, ocr, True))
    bounds = initial['base_label']['bounds']
    trace = [{'action': {'id': 'initial'}, 'locations': relative_map_label(initial, bounds)}]
    absolute_labels = {'initial': initial['base_label']}
    for step in config['actions']:
        dispatch(driver, step, trace[-1]['locations'])
        identity = step['id']
        if identity in STEPS:
            page, names = STEPS[identity]
            read = lambda image: panel(image, ocr, page, names)
        else:
            read = lambda image: map_view(image, ocr, identity != 'commit-off', bounds)
        result = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        if 'base_label' in result:
            absolute_labels[identity] = result['base_label']
        trace.append({'action': step, 'locations': relative_map_label(result, bounds)})
    (directory / 'absolute-base-labels.json').write_text(canonical(absolute_labels) + '\n')
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared classic Preferences case')
    case, = request['cases']
    modules = (classic, landing, hud, paint, preferences, turn, zoom)
    sources = (Path(__file__), CASES, LANDING_RECORD, *(Path(mod.__file__) for mod in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-preferences-', dir=args.artifacts))
    print(f'Private original classic Preferences captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        result = capture(driver, ocr, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
