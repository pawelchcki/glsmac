#!/usr/bin/env python3
"""Measure the stock original Colony Pod guide and both dismissal controls."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_stock_scenario_turn_original as turns
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-stock-pod-guide.json'
PREFIX_RECORD = HERE / 'observations/smac-gog-classic-stock-scenario-turn.json'
stock = turns.stock
editor, hud, landing, paint = turns.editor, turns.hud, turns.landing, turns.paint
ANNOTATION_COLOR = (116, 192, 160)
LINK_TEXT = (132, 192, 200)


def connector_pixels(image):
    pixels = image.load()
    hits = []
    for y in range(292, 631):
        estimate = round(324 + (629 - y) * 0.635)
        hits.extend((x, y) for x in range(estimate - 6, estimate + 7) if pixels[x, y] == ANNOTATION_COLOR)
    return hits


def enclosing(points):
    xs, ys = zip(*points, strict=True)
    return [min(xs), min(ys), max(xs) + 1, max(ys) + 1]


def open_guide(image, ocr):
    line = connector_pixels(image)
    if len(line) < 800 or len({y for _, y in line}) < 300:
        raise VisionError('waiting for the painted original Colony Pod connector')
    top = min(y for _, y in line)
    bottom = max(y for _, y in line)
    guide_text = stock.rows_of_text(image, (20, 650, 627, 714))
    if len(guide_text) != 3:
        raise VisionError('waiting for all three original Colony Pod guide lines')
    copy = [paint.text(image, row, editor.BLUE, ocr, compact=True) for row in guide_text]
    if 'SPARTACOMMAND' not in copy[0] or 'FOUNDANEWBASE' not in copy[1] or 'KEYTOCONSTRUCTABASE' not in copy[2]:
        raise VisionError('waiting for the stock original founding guidance')
    return {'view': 'colony-pod-guide', 'frame': hud.frame(image, (14, 647, 633, 722), editor.OUTLINE),
            'text_bounds': [paint.bounds(image, row, {editor.BLUE}) for row in guide_text],
            'highlight': editor.label(image, ocr, (268, 653, 365, 671), 'COLONY POD', LINK_TEXT),
            'connector': {'bounds': enclosing(line), 'unit_end_bounds': enclosing([(x, y) for x, y in line if y == top]),
                          'panel_end_bounds': enclosing([(x, y) for x, y in line if y == bottom]),
                          'painted_pixels': len(line)},
            'buttons': {'close': editor.button(image, ocr, (326, 722, 627, 749), (449, 727, 503, 745), 'CLOSE'),
                        'disable': editor.button(image, ocr, (22, 722, 324, 749), (105, 727, 251, 746),
                                                 "DON'T SHOW AGAIN")},
            'campaign': turns.campaign(image, ocr, 2114, 122)}


def pod_name(image, ocr):
    label = turns.caption(image, ocr, (30, 638, 105, 659), 'COLONY POD')
    label['bounds'] = paint.bounds(image, (30, 638, 105, 655), {hud.GREEN_TEXT})
    return label


def visible_pod(image, ocr):
    if connector_pixels(image):
        raise VisionError('the original Colony Pod guide remains visible')
    caption = turns.caption
    return {'view': 'colony-pod-on-map', 'campaign': turns.campaign(image, ocr, 2114, 122),
            'name': pod_name(image, ocr),
            'strength': caption(image, ocr, (37, 653, 114, 665), '(0-1-1)'),
            'home': caption(image, ocr, (12, 667, 132, 680), 'SPARTA COMMAND'),
            'moves': caption(image, ocr, (13, 683, 82, 696), 'MOVES: 1'),
            'orders': caption(image, ocr, (13, 697, 85, 711), 'NO ORDERS'),
            'tile': caption(image, ocr, (187, 678, 233, 693), '(22,26)'),
            'unit_panel': hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE),
            'tile_panel': hud.frame(image, (138, 568, 242, 701), hud.GREEN_OUTLINE),
            'stack_panel': hud.frame(image, (138, 701, 765, 762), hud.GREEN_OUTLINE)}


def capture(driver, ocr, menus, directory, config):
    cases = read_json(turns.CASES)
    initial, = cases['cases']
    expected = validate_observations(read_json(PREFIX_RECORD), cases)[config['prefix']]
    prior = turns.capture(driver, ocr, menus, directory, initial['input'])
    if canonical(prior) != canonical(expected):
        raise ProtocolError('the original guide route differs from the independently recorded Pod birth')
    trace = []

    def observe(identity, reader):
        locations = landing.settled(driver, ocr, directory / f'{identity}.png', reader)
        trace.append({'id': identity, 'locations': locations})
        return locations

    def wait():
        subprocess.run(['xdotool', 'key', '--clearmodifiers', 'w'], env=driver.env, check=True, timeout=10)

    def rover(identity):
        return observe(identity, lambda image: turns.map_frame(image, ocr, menus, 2114, 122, False))

    def guide(identity):
        return observe(identity, lambda image: open_guide(image, ocr))

    def pod(identity):
        return observe(identity, lambda image: visible_pod(image, ocr))

    stock.click(driver, prior['trace'][-1]['locations']['ok']['bounds'], (646, 523))
    start = rover('ready-rover')
    wait()
    initial = guide('first-guide')
    stock.click(driver, initial['buttons']['close']['bounds'], (471, 735))
    closed = pod('closed-guide')
    wait()
    if rover('rover-after-close') != start:
        raise ProtocolError('switching to the original Rover altered the observed world')
    wait()
    repeated = guide('guide-reopened')
    if repeated != initial:
        raise ProtocolError('the reopened original guide differs in presentation')
    stock.click(driver, repeated['buttons']['disable']['bounds'], (171, 735))
    if pod('disabled-guide') != closed:
        raise ProtocolError('the original dismissal controls yield different Pod readouts')
    wait()
    if rover('rover-after-disable') != start:
        raise ProtocolError('the original Rover readout changed after disabling the guide')
    wait()
    suppressed = pod('pod-reselected-guide-suppressed')
    for index in range(3):
        check = landing.settled(driver, ocr, directory / f'private-recheck-{index}.png',
                                lambda image: visible_pod(image, ocr))
        if check != suppressed:
            raise ProtocolError('the dismissed original guide did not stay absent on repeated observation')
    return {'prefix': config['prefix'], 'prefix_checkpoints': len(prior['trace']),
            'size': config['viewport'], 'space': stock.spatial.VIEWPORT_SPACE, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original stock Colony Pod guide case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-stock-pod-guide-', dir=args.artifacts))
    print(f'Private original Colony Pod guide captures: {directory}', file=sys.stderr, flush=True)
    modules = (turns, stock, stock.classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs,
               stock.files, hud, landing, paint, stock.spatial)
    paths = {Path(__file__), CASES, turns.CASES, stock.CASES, turns.PREFIX_EVIDENCE, PREFIX_RECORD,
             *(Path(module.__file__) for module in modules)}
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sorted(paths))).hexdigest()
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        menus = editor.menus.glyphs.IngameMenuVision()
        close.callback(menus.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, menus, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
