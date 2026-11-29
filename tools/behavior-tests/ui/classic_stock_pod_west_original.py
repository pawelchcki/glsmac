#!/usr/bin/env python3
"""Observe a moved Colony Pod, the nutrient guide and its same-turn build refusal."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_stock_pod_guide_original as guide
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-stock-pod-west.json'
PREFIX_RECORD = HERE / 'observations/smac-gog-classic-stock-pod-guide.json'
stock, turns = guide.stock, guide.turns
editor, hud, landing, paint = guide.editor, guide.hud, guide.landing, guide.paint
NUTRIENT_COLORS = {(143, 140, 18), (113, 103, 15), (193, 173, 26), (219, 205, 22)}
POD_PAINT = {(235, 235, 235), (163, 188, 185)}


def map_objects(image, ocr, shifted):
    base = turns.city_marker(image, ocr)
    delta = 96 if shifted else 0

    def measured(area, colors):
        left, top, right, bottom = area
        return paint.bounds(image, (left + delta, top, right + delta, bottom), colors)

    return {'base': base,
            'pod_sprite': measured((399, 282, 470, 324), POD_PAINT),
            'nutrient_icon': measured((407, 338, 461, 373), NUTRIENT_COLORS)}


def nutrient_guide(image, ocr):
    p = image.load()
    line = []
    for y in range(328, 632):
        estimate = round(353 + (629 - y) * 0.65)
        line.extend((x, y) for x in range(estimate - 8, estimate + 9) if p[x, y] == guide.ANNOTATION_COLOR)
    if len(line) < 750 or len({y for _, y in line}) < 250:
        raise VisionError('waiting for the original nutrient annotation')
    rows = stock.rows_of_text(image, (127, 650, 685, 713))
    if len(rows) != 3:
        raise VisionError('waiting for all three original nutrient guide lines')
    highlight = editor.label(image, ocr, (279, 650, 458, 673), 'NUTRIENT', guide.LINK_TEXT)
    return {'view': 'nutrient-guide', 'frame': hud.frame(image, (119, 646, 695, 720), editor.OUTLINE),
            'text_bounds': [paint.bounds(image, row, {editor.BLUE}) for row in rows],
            'highlight': highlight, 'map': map_objects(image, ocr, True),
            'connector_bounds': guide.enclosing(line), 'connector_pixels': len(line),
            'illustration': {'bounds': paint.bounds(image, (39, 644, 103, 689), NUTRIENT_COLORS)},
            'close': editor.button(image, ocr, (22, 722, 686, 749), (321, 727, 397, 744), 'CLOSE'),
            'campaign': turns.campaign(image, ocr, 2114, 122)}


def spent_pod(image, ocr, rejected=False):
    caption = turns.caption
    view = {'view': 'spent-pod', 'campaign': turns.campaign(image, ocr, 2114, 122),
            'name': guide.pod_name(image, ocr),
            'home': caption(image, ocr, (12, 667, 132, 680), 'SPARTA COMMAND'),
            'moves': caption(image, ocr, (12, 680, 116, 696), 'ALREADY MOVED', (255, 0, 0)),
            'orders': caption(image, ocr, (13, 697, 85, 711), 'NO ORDERS'),
            'tile': caption(image, ocr, (187, 678, 233, 693), '(20,26)'),
            'terrain': caption(image, ocr, (144, 635, 231, 654), 'FLAT & RAINY'),
            'elevation': caption(image, ocr, (144, 620, 233, 637), 'ELEV: 502M'),
            'map': map_objects(image, ocr, True)}
    if rejected:
        view['build-refusal'] = caption(image, ocr, (370, 525, 675, 541),
                                        'THAT UNIT HAS ALREADY MOVED THIS TURN.', (232, 212, 140))
    return view


def capture(driver, ocr, menus, directory, config):
    cases = read_json(guide.CASES)
    previous = validate_observations(read_json(PREFIX_RECORD), cases)[config['prefix']]
    prior = guide.capture(driver, ocr, menus, directory, cases['cases'][0]['input'])
    if canonical(prior) != canonical(previous):
        raise ProtocolError('original west route differs from the independently recorded tutorial')
    trace = []

    def observe(identity, reader):
        locations = landing.settled(driver, ocr, directory / f'{identity}.png', reader)
        trace.append({'id': identity, 'locations': locations})
        return locations

    def key(action):
        subprocess.run(['xdotool', 'key', '--clearmodifiers', action], env=driver.env, check=True, timeout=10)

    def rover(image):
        return {'rover': turns.map_frame(image, ocr, menus, 2114, 122, False),
                'map': map_objects(image, ocr, False)}

    observe('ready-pod', lambda image: guide.visible_pod(image, ocr))
    key('KP_Left')
    moved = observe('west-movement-selects-rover', rover)
    stock.click(driver, moved['map']['pod_sprite'], (433, 302))
    help_panel = observe('nutrient-resource-guide', lambda image: nutrient_guide(image, ocr))
    stock.click(driver, help_panel['close']['bounds'], (351, 736))
    spent = observe('west-pod-already-moved', lambda image: spent_pod(image, ocr))
    key('b')
    refused = observe('same-turn-build-refused', lambda image: spent_pod(image, ocr, True))
    if {name: value for name, value in refused.items() if name != 'build-refusal'} != spent:
        raise ProtocolError('the original spent-movement refusal altered the selected Pod and tile')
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
        raise ProtocolError('expected the declared original Colony Pod west case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-stock-pod-west-', dir=args.artifacts))
    print(f'Private original Colony Pod west captures: {directory}', file=sys.stderr, flush=True)
    modules = (guide, turns, stock, stock.classic, editor, editor.classic_menus, editor.menus,
               editor.menus.glyphs, stock.files, hud, landing, paint, stock.spatial)
    paths = {Path(__file__), CASES, guide.CASES, turns.CASES, stock.CASES, turns.PREFIX_EVIDENCE,
             guide.PREFIX_RECORD, PREFIX_RECORD, *(Path(module.__file__) for module in modules)}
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
