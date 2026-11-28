#!/usr/bin/env python3
"""Record original Map and Base Grid control geometry and visible strokes."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original, rendered_world_original as rendered
from ui import ingame_menu_locations_original as menu
from ui import spatial
from ui.vision import VisionError


CASES = Path(__file__).with_name('cases') / 'map-grid-locations.json'
BASE_GRID_COLOR = (255, 0, 0)
# The original selected unit blinks in this region even with both overlays off.
SCOUT_ANIMATION_REGION = (490, 260, 522, 312)
OVERLAYS = {'baseline': (False, False), 'menu-closed': (False, False),
            'map-grid-only': (True, False), 'both-grids': (True, True),
            'base-grid-only': (False, True), 'grids-restored': (False, False)}


def spans(points):
    runs = []
    for x in points:
        if runs and x == runs[-1][1]:
            runs[-1][1] += 1
        else:
            runs.append([x, x + 1])
    return runs


def extent(rows):
    if not rows:
        return None
    return [min(run[0] for _, runs in rows for run in runs), rows[0][0],
            max(run[1] for _, runs in rows for run in runs), rows[-1][0] + 1]


def pixels(image, base):
    current = image.load()
    baseline = base.load()
    left, top, right, bottom = rendered.MAP_IMAGE
    hide_left, hide_top, hide_right, hide_bottom = SCOUT_ANIMATION_REGION
    rows, red_rows = [], []
    changed_count = red_count = 0
    for y in range(top, bottom):
        skip = hide_top <= y < hide_bottom
        changed = [x for x in range(left, right) if not (skip and hide_left <= x < hide_right)
                   and baseline[x, y] != current[x, y]]
        if changed:
            red = [x for x in changed if current[x, y] == BASE_GRID_COLOR]
            rows.append([y, spans(changed)])
            changed_count += len(changed)
            if red:
                red_rows.append([y, spans(red)])
                red_count += len(red)
    return {'changed': {'pixel_count': changed_count, 'bounds': extent(rows), 'row_spans': rows},
            'red': {'pixel_count': red_count, 'bounds': extent(red_rows), 'row_spans': red_rows}}


def capture_grid(driver, context, menu_vision, frame, mode, baseline, initial, identities):
    previous = None
    last_error = 'no map image'
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with context.Image.open(frame) as screenshot:
                image = screenshot.convert('RGB')
            if image.size != rendered.VIEWPORT:
                raise ProtocolError('original grid tracing requires the unscaled viewport')
            panel = menu.observe(image, menu_vision)
            if panel['headers']:
                raise VisionError('original map is still covered by gameplay menus')
            context.require_text(image, (785, 572, 1013, 598), 'TURN COMPLETE')
            delta = pixels(image, baseline if baseline is not None else image)
            changed, red = delta['changed']['pixel_count'], delta['red']['pixel_count']
            map_grid, base_grid = OVERLAYS[mode]
            if bool(changed - red) != map_grid or bool(red) != base_grid:
                raise VisionError(f'original grid paint is not active for {mode}')
            if mode == 'baseline':
                if previous is not None and not pixels(image, previous)['changed']['pixel_count']:
                    break
                previous = image
            elif delta == previous:
                break
            else:
                previous = delta
            last_error = 'original grid paint has not repeated'
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    else:
        raise ProtocolError(f'original map grid frame did not settle at {mode}: {last_error}')
    raw = original.native(driver)
    if raw != initial:
        raise ProtocolError('original grid input changed an all-player world field')
    state = identities.state(raw, 'core')
    _, _, _, camera = rendered.native_scene(driver, raw, state)
    return {'camera': camera, 'paint': delta}, image


def capture(driver, setup, context, menu_vision, directory, case, map_data):
    maps = driver.work / 'game/maps'
    for entry in maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    (maps / 'PLANET.MP').write_bytes(map_data)
    config = case['input']
    world = original.setup(driver, setup, context, directory, config['seed'])
    identities = original.Identity(world)
    initial, baseline = capture_grid(driver, context, menu_vision, directory / 'baseline.png',
                                     'baseline', None, world, identities)
    trace = [dict(initial, action={'id': 'baseline'})]
    for action in config['actions']:
        identity = action['id']
        frame = directory / f'{identity}.png'
        if 'clicks' in action:
            for index, coords in enumerate(action['clicks']):
                driver.click(*coords)
                if index == 0:
                    menu.settled(driver, menu_vision, context, directory / f'{identity}-primary.png', 'menu')
        else:
            original.base.raw_key(driver, action['key'])
            if 'click' in action:
                menu.settled(driver, menu_vision, context, directory / f'{identity}-primary.png', 'menu')
                driver.click(*action['click'])
        if identity == 'map-cascade':
            cascade = menu.settled(driver, menu_vision, context, frame, 3)
            if original.native(driver) != world:
                raise ProtocolError('original Map cascade changed an all-player world field')
            choices = [row for row in cascade['child']['rows']
                       if row.get('label', '').replace('_', ' ') in ('TOGGLE MAP GRID', 'TOGGLE BASE GRID')]
            if len(choices) != 2:
                raise ProtocolError('original grid controls missing from the measured Map cascade')
            trace.append({'action': action, 'menu': cascade, 'grid_controls': choices})
        else:
            point, _ = capture_grid(driver, context, menu_vision, frame, identity, baseline, world, identities)
            if point['camera'] != initial['camera']:
                raise ProtocolError('original grid action displaced the native map camera')
            trace.append(dict(point, action=action))
    return {'space': spatial.VIEWPORT_SPACE, 'size': list(rendered.VIEWPORT), 'world': world,
            'map_paint_region': list(rendered.MAP_IMAGE), 'scout_animation_region': list(SCOUT_ANIMATION_REGION),
            'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original map grid case')
    case, = request['cases']
    digest = hashlib.sha256(rendered.fingerprint().encode('ascii'))
    for path in (Path(__file__), CASES, Path(menu.__file__), Path(menu.glyphs.__file__)):
        digest.update(path.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='map-grid-', dir=args.artifacts))
    print(f'Private original grid captures: {directory}', file=sys.stderr, flush=True)
    map_data = original.base.arid_map()
    with ExitStack() as close:
        setup = original.base.FactionVision()
        close.callback(setup.vision.close)
        context = original.transport.base.ContextVision()
        close.callback(context.vision.close)
        menu_vision = menu.glyphs.IngameMenuVision()
        close.callback(menu_vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        result = capture(driver, setup, context, menu_vision, directory, case, map_data)
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest.hexdigest(),
                        map_sha256=hashlib.sha256(map_data).hexdigest(), ocr_version=context.vision.version,
                        ocr_model_sha256=context.vision.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
