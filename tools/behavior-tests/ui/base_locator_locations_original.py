#!/usr/bin/env python3
"""Measure the original Base Locator and distinct Zoom, Cancel and OK outcomes."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import map_zoom_original as zoom, original, rendered_world_original as rendered
from ui import base_window_widget_tree_original as city_tree
from ui import first_city_locations_original as city
from ui import lower_hud_widget_tree_original as hud_tree
from ui import save_load_locations_original as paint, spatial
from ui.vision import VisionError
from ui.workshop_trace_original import MODAL_STATE


CASES = Path(__file__).with_name('cases') / 'base-locator-locations.json'
LOCATOR = {'open', 'sort-size', 'sort-distance', 'sort-name', 'open-for-cancel', 'open-for-ok'}
CENTERED = {'initial', 'zoom', 'city-closed', 'ok'}
AWAY_TARGET = [29, 57]
TITLE_BOX = (385, 262, 647, 281)
TITLE_COLOR = (92, 124, 188)
BLACK = (0, 0, 0)
FACE = {(28, 80, 99), (103, 91, 181), (104, 140, 196), (120, 164, 212)}
SELECTED = {(104, 140, 196), (120, 164, 212)}
BUTTONS = (('sort-name', 148, 'SORT: NAME'), ('sort-size', 269, 'SORT: SIZE'),
           ('sort-distance', 390, 'SORT: DIST'), ('zoom', 512, 'ZOOM'),
           ('ok', 633, 'OK'), ('cancel', 754, 'CANCEL'))


def glyph(image, ocr, box, color, expected=None):
    label = paint.text(image, box, color, ocr).replace('’', "'")
    if expected is not None and label != expected:
        raise VisionError(f'original Base Locator read {label!r}, expected {expected!r}')
    return {'text': label, 'bounds': paint.bounds(image, box, {color})}


def locator(image, ocr, name, expected_size):
    title = glyph(image, ocr, TITLE_BOX, TITLE_COLOR, 'SELECT BASE TO FIND')
    buttons = {}
    for identity, x, label in BUTTONS:
        title_box = (x + 6, 326, x + 115, 343)
        ink = glyph(image, ocr, title_box, BLACK, label)
        buttons[identity] = {'label': ink['text'], 'glyph_bounds': ink['bounds'],
                             'bounds': paint.bounds(image, (x, 323, x + 120, 348), FACE)}
    selection = (145, 290, 875, 314)
    active = paint.bounds(image, selection, SELECTED)
    size_suffix = ', SIZE: 1' if expected_size else ''
    row = {'bounds': active, 'selected': True,
           'name': glyph(image, ocr, (155, 294, 360, 308), BLACK, name.upper()),
           'range_label': glyph(image, ocr, (725, 294, 869, 308), BLACK, f'DISTANCE: 0{size_suffix}')}
    return {'title': title, 'header_frame': paint.bounds(image, (143, 257, 881, 322), {(49, 78, 44)}),
            'rows': [row], 'buttons': buttons}


def map_view(driver, vision, image, name, widget_identities, centered):
    vision.require_text(image, (785, 572, 1013, 598), 'TURN COMPLETE')
    widget, = [entry for entry in hud_tree.read_tree(driver, widget_identities)
               if entry['id'] == 'world-map' and entry['subtree_visible']]
    try:
        visible_city = zoom.name_glyph_bounds(image, vision.vision, name)
    except VisionError:
        visible_city = None
    if bool(visible_city) != centered:
        raise VisionError('original Base Locator camera and visible capital label have not settled')
    return {'minimap_native_bounds': widget['viewport_bounds'], 'base_glyph_bounds': visible_city}


def observe(driver, vision, frame, action, initial, identities, widget_identities, centered_target):
    identity = action['id']
    view = 'locator' if identity in LOCATOR else 'city' if identity == 'zoom' else 'map'
    target = centered_target if identity in CENTERED else AWAY_TARGET
    previous = None
    last_error = 'no frame'
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = original.native(driver)
        if raw != initial:
            raise ProtocolError('original base locator changed an all-player world field')
        stable = identities.state(raw, 'core')
        base, _, name, camera = rendered.native_scene(driver, raw, stable)
        memory = original.NativeMemory(driver)
        try:
            modal = memory.image_word(MODAL_STATE, signed=True)
        finally:
            memory.close()
        _, city_widgets = city_tree.native_tree(driver)
        try:
            if camera['target_tile_xy'] != target or city_widgets[0]['subtree_visible'] != (view == 'city'):
                raise VisionError('original Base Locator camera or native city window has not settled')
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert('RGB')
            if image.size != rendered.VIEWPORT:
                raise ProtocolError('original Base Locator requires the unscaled viewport')
            if view == 'locator':
                measured = locator(image, vision.vision, name, identity == 'sort-size')
            elif view == 'city':
                measured = city.city_elements(image, vision.vision, name)
            else:
                measured = map_view(driver, vision, image, name, widget_identities, identity in CENTERED)
            point = {'action': action, 'view': view, 'camera': camera, 'modal_flag': modal, 'paint': measured,
                     'base': {'id': base['id'], 'name': name, 'tile': [base['x'], base['y']]}}
            if view == 'city':
                point['city_widgets'] = city_widgets
            if point == previous:
                return point
            previous = point
            last_error = 'original Base Locator view has not repeated'
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    raise ProtocolError(f'original Base Locator did not settle at {identity}: {last_error}')


def dispatch(driver, step, previous):
    if 'key' in step:
        original.base.raw_key(driver, step['key'])
        return
    if 'control' in step:
        box = previous['paint']['buttons'][step['control']]['bounds']
    else:
        box = previous['paint']['minimap_native_bounds']
    x, y = step['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('original Base Locator input falls outside the observed control')
    driver.click(x, y)


def capture(driver, observer, vision, folder, config, terrain):
    maps = driver.work / 'game/maps'
    for entry in maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    (maps / 'PLANET.MP').write_bytes(terrain)
    initial = original.setup(driver, observer, vision, folder, config['seed'])
    identities = original.Identity(initial)
    _, _, _, camera = rendered.native_scene(driver, initial, identities.state(initial, 'core'))
    widget_identities = {}
    trace = []
    for action in ({'id': 'initial'}, *config['actions']):
        if trace:
            dispatch(driver, action, trace[-1])
        frame = folder / f"base-locator-{action['id']}.png"
        trace.append(observe(driver, vision, frame, action, initial, identities,
                             widget_identities, camera['target_tile_xy']))
    return {'space': spatial.VIEWPORT_SPACE, 'size': list(rendered.VIEWPORT), 'world': initial, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original Base Locator case')
    case, = request['cases']
    digest = hashlib.sha256(rendered.fingerprint().encode('ascii'))
    for path in (Path(__file__), CASES, *(Path(dependency.__file__) for dependency in
                                          (city, city_tree, hud_tree, paint, zoom))):
        digest.update(path.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='base-locator-', dir=args.artifacts))
    print(f'Private original Base Locator captures: {folder}', file=sys.stderr, flush=True)
    terrain = original.base.arid_map()
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, observer, vision, folder, case['input'], terrain)
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest.hexdigest(),
                        map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
