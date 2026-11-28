#!/usr/bin/env python3
"""Compare original classic Base Locator Zoom before and after its preference edit."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import base_locator_locations_original as locate
from ui import classic_city_production_locations_original as city
from ui import classic_landing_locations_original as landing
from ui import classic_map_preferences_original as map_prefs
from ui import classic_menu_locations_original as classic
from ui import classic_preferences_gamma_original as prefs
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-base-locator-preference.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
TUTORIAL = 'TUTORIAL MESSAGES.'
RECENTER = "ZOOM-TO-BASE DOESN'T RECENTER MAP."
PREFERENCES = {'basic-open': ('basic', TUTORIAL, True), 'tutorial-off': ('basic', TUTORIAL, False),
               'advanced-open': ('advanced', RECENTER, False), 'preference-enabled': ('advanced', RECENTER, True),
               'advanced-reopen': ('advanced', RECENTER, True)}
MINIMAP = (790, 606, 1010, 718)
TERRAIN_COLORS = {(80, 65, 51), (93, 76, 59)}


def checkbox(page, name):
    chosen = [row for row in page['rows'] if row['label'].replace('’', "'") == name]
    if len(chosen) != 1:
        raise VisionError('classic Preferences did not render the targeted option')
    return chosen[0]


def settings(image, ocr, view, key, checked):
    point = prefs.preferences(image, ocr, view)
    if checkbox(point, key)['checked'] != checked:
        raise VisionError(f'classic preference {key} has not settled')
    return point


def minimap_pick(frame, ocr, choices):
    with ocr.Image.open(frame) as screenshot:
        bounds = paint.bounds(screenshot.convert('RGB'), MINIMAP, TERRAIN_COLORS)
    y = (bounds[1] + bounds[3]) / 2
    target = choices['north' if y >= 665 else 'south']
    x, line = target
    if not MINIMAP[0] <= x < MINIMAP[2] or not MINIMAP[1] <= line < MINIMAP[3]:
        raise ProtocolError('classic pan target is outside the observed minimap region')
    return {'visible_terrain_bounds': bounds, 'target': target}


def dispatch(driver, action, previous, pan):
    if 'pan' in action:
        driver.click(*pan['target'])
        return
    if 'key' in action:
        key = action['key']
        if key == 'Escape':
            driver.key(key)
        else:
            subprocess.run(['xdotool', 'key', '--clearmodifiers', key], env=driver.env, check=True, timeout=10)
        return
    control = action['control']
    if previous['view'] == 'locator':
        box = previous['buttons'][control]['bounds']
    elif control in previous['controls']:
        box = previous['controls'][control]['painted_bounds']
    else:
        box = checkbox(previous, control)['checkbox_bounds']
    x, y = action['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('classic Base Locator input misses the observed control')
    driver.click(x, y)


def capture(driver, ocr, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    frozen, = read_json(LANDING_RECORD)['observations']
    if config['landing_prefix'] != frozen['id'] or canonical(prefix) != canonical(frozen['output']):
        raise ProtocolError('classic landing differs from its independent recording')
    trace = []
    anchor = None
    pan = None
    raw = {}
    for action in config['actions']:
        identity = action['id']
        dispatch(driver, action, trace[-1]['locations'] if trace else None, pan)
        path = directory / f'{identity}.png'
        if identity in PREFERENCES:
            read = lambda image: settings(image, ocr, *PREFERENCES[identity])
        elif identity.startswith('locator-'):
            read = lambda image: {'view': 'locator', **locate.locator(image, ocr, map_prefs.BASE_NAME, False)}
        elif identity.startswith('zoom-'):
            read = lambda image: city.city_view(image, ocr)
        else:
            read = lambda image: map_prefs.map_view(image, ocr, not identity.startswith('pan-'), anchor)
        point = landing.settled(driver, ocr, path, read)
        if identity == 'tutorial-ok':
            anchor = point['base_label']['bounds']
            pan = minimap_pick(path, ocr, config['minimap_targets'])
            raw['pan'] = pan
        if 'base_label' in point:
            raw[identity] = point['base_label']
            point = map_prefs.relative_map_label(point, anchor)
        trace.append({'action': action, 'locations': point})
    (directory / 'absolute-map-locations.json').write_text(canonical(raw) + '\n')
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic Base Locator case')
    case, = request['cases']
    modules = (city, classic, hud, landing, locate, map_prefs, paint, prefs)
    sources = (Path(__file__), CASES, LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-locator-', dir=args.artifacts))
    print(f'Private original classic Base Locator captures: {directory}', file=sys.stderr, flush=True)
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
