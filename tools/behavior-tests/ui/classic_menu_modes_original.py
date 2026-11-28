#!/usr/bin/env python3
"""Measure detailed classic cascades and the actual menu-mode announcement."""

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
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-menu-modes.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
CATEGORIES = ('game', 'hq', 'network', 'map', 'action', 'terraform', 'scenario', 'edit-map', 'help')
TITLE_BOX = (365, 260, 665, 282)
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
FACE = {(28, 80, 99), (103, 91, 181), (104, 140, 196), (120, 164, 212)}
ROOTS = {'root-detailed', 'hide-child'}


def menu_projection(image, vision, expected):
    view = menus.observe(image, vision)
    child = view['child']
    observed = child['parent_index'] if child else None
    if len(view['headers']) != 9 or observed != expected:
        raise VisionError('classic original menu has not reached the selected header')
    return view


def note(image, ocr, vision):
    previous_menu = menu_projection(image, vision, None)
    caption = landing.caption(image, ocr, paint, TITLE_BOX, 'SIMPLE MENUS', BLUE)
    message = landing.caption(image, ocr, paint, (208, 287, 812, 311),
                              'SWITCHING TO SIMPLIFIED MENUS FOR MAP, ACTION, AND TERRAFORM.', BLUE)
    ok = {'bounds': paint.bounds(image, (205, 317, 818, 350), FACE),
          'glyph': landing.caption(image, ocr, paint, (480, 324, 545, 340), 'OK', BLACK)}
    return {'view': 'announcement', 'backdrop_menu': previous_menu,
            'frame': paint.bounds(image, (202, 255, 823, 350), {(49, 78, 44)}),
            'title': caption, 'prompt': message, 'ok': ok}


def bounds_for(previous, action):
    control = action.get('control')
    if control:
        choice, = [row for row in previous['child']['rows'] if row.get('label') == control]
        return choice['bounds']
    if action['id'] not in ('root-detailed', 'close-root'):
        index = CATEGORIES.index(action['id'].partition('-')[2])
        return previous['headers'][index]['bounds']
    return (0, 521, 130, 555)


def dispatch(driver, action, previous):
    if 'key' in action:
        driver.key(action['key'])
        return
    box = bounds_for(previous, action)
    x, y = action['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('classic original menu click misses the measured control')
    driver.click(x, y)


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prior['output']) != canonical(prefix):
        raise ProtocolError('classic original landing differs from its independent recording')
    trace = []
    for action in config['actions']:
        identity = action['id']
        dispatch(driver, action, trace[-1]['locations'] if trace else None)
        if identity == 'switch-simple':
            read = lambda image: note(image, ocr, menu_vision)
        elif identity == 'close-root':
            read = lambda image: {'view': 'map', **landing.read_map(image, ocr, paint, hud)}
        else:
            if identity in ROOTS:
                index = None
            else:
                index = CATEGORIES.index(identity.partition('-')[2])
            read = lambda image: {'view': 'menu', **menu_projection(image, menu_vision, index)}
        measured = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        trace.append({'action': action, 'locations': measured})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    allowed = probe_request(read_json(CASES))['cases']
    if not request['cases'] or any(case not in allowed for case in request['cases']):
        raise ProtocolError('expected the declared original classic gameplay menu cases')
    modules = (classic, hud, landing, menus, menus.glyphs, paint)
    files = (Path(__file__), CASES, LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    metadata = None
    results = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix='classic-menu-modes-', dir=args.artifacts))
        print(f'Private classic original menu mode captures: {directory}', file=sys.stderr, flush=True)
        with ExitStack() as close:
            ocr = MenuVision()
            close.callback(ocr.close)
            menu_vision = menus.glyphs.IngameMenuVision()
            close.callback(menu_vision.close)
            driver = classic.ClassicDriver(args.assets, args.wine, directory)
            close.callback(driver.close)
            result = capture(driver, ocr, menu_vision, directory, case['input'])
            recorded = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                            ocr_model_sha256=ocr.model_sha256)
            if metadata is not None and recorded != metadata:
                raise ProtocolError('original classic menu cases used unequal runtime metadata')
            metadata = recorded
            results.append({'id': case['id'], 'status': 'ok', 'output': result})
    write_response(metadata, results)


if __name__ == '__main__':
    main()
