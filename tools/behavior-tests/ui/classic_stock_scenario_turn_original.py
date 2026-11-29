#!/usr/bin/env python3
"""Observe real turns and Colony Pod production in the original Explore scenario."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_stock_scenario_original as stock
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-stock-scenario-turn.json'
PREFIX_EVIDENCE = HERE / 'observations/smac-gog-classic-stock-scenario.json'
editor, hud, landing, paint = stock.editor, stock.hud, stock.landing, stock.paint


def turn_warning(image, ocr, end_turn):
    title = editor.label(image, ocr, (404, 262, 624, 282), 'OPERATIONS DIRECTOR')
    message = stock.rows_of_text(image, (271, 289, 750, 331))
    if len(message) != 2:
        raise VisionError('waiting for the original unspent-moves warning')
    lines = [paint.text(image, area, editor.BLUE, ocr) for area in message]
    if 'HAVE NOT YET MOVED' not in lines[0] or 'END THE TURN NOW' not in lines[1]:
        raise VisionError('waiting for the original unspent-moves warning text')
    choices = []
    for index, label in enumerate(('CANCEL.', 'YES, END THE TURN.')):
        top = 340 + 22 * index
        active = editor.selection(image, index == int(end_turn), label, (650, top + 7))
        ink = (272, top + 2, 439, top + 17)
        choices.append({'label': label, 'selected': active,
                        'bounds': paint.bounds(image, (270, top, 750, top + 21),
                                               editor.SELECTED if active else editor.NORMAL),
                        'glyph': editor.label(image, ocr, ink, label, editor.BLACK)})
    return {'view': 'turn-warning', 'title': title, 'choices': choices,
            'warning_bounds': [paint.bounds(image, area, {editor.BLUE}) for area in message],
            'title_frame': hud.frame(image, (263, 257, 760, 285), editor.OUTLINE),
            'content_frame': hud.frame(image, (263, 285, 760, 388), editor.OUTLINE),
            'ok': editor.button(image, ocr, (271, 390, 751, 415), (492, 393, 527, 411), 'OK')}


def caption(image, ocr, region, label, color=hud.GREEN_TEXT):
    return landing.caption(image, ocr, paint, region, label, color, compact=True)


def campaign(image, ocr, year, energy):
    digits = caption(image, ocr, (831, 741, 857, 754), str(energy), hud.TEAL_TEXT)
    return {'year': caption(image, ocr, (785, 724, 900, 741), f'MISSION YEAR {year}', hud.TEAL_TEXT),
            'energy': {'label': f'ENERGY: {energy}', 'digits': digits,
                       'bounds': paint.bounds(image, (785, 741, 900, 754), {hud.TEAL_TEXT})}}


def city_marker(image, ocr):
    pixels = image.load()
    lines = []
    for y in range(80, 505):
        xs = [x for x in range(36, 950) if pixels[x, y] == stock.GRAY_TEXT]
        if len(xs) < 9 or xs[-1] - xs[0] < 55:
            continue
        if not lines or y - lines[-1][-1][0] > 2:
            lines.append([])
        lines[-1].append((y, xs[0], xs[-1]))
    candidates = [line for line in lines if len(line) >= 5]
    if len(candidates) != 2:
        raise VisionError('waiting for the actual Sparta Command map captions')

    def region(line):
        return (min(left for _, left, _ in line) - 3, line[0][0] - 3,
                max(right for _, _, right in line) + 4, line[-1][0] + 4)

    title = caption(image, ocr, region(candidates[0]), 'SPARTA COMMAND', stock.GRAY_TEXT)
    project = caption(image, ocr, region(candidates[1]), '(GOV: COLONY POD)', stock.GRAY_TEXT)
    x, y = title['bounds'][:2]
    sprite = paint.bounds(image, (x + 16, y - 49, x + 82, y - 1),
                          {(205, 150, 45), (170, 122, 33), (193, 142, 117)})
    return {'title': title, 'project': project, 'sprite': sprite}


def map_frame(image, ocr, menus, year, energy, built):
    if editor.menus.observe(image, menus)['headers']:
        raise VisionError('original Explore gameplay menu is still visible')
    if sum(image.getpixel((x, 258)) == editor.OUTLINE for x in range(272, 750)) > 100:
        raise VisionError('waiting for the end of the original turn warning')
    map_panel = {'view': 'gameplay', 'campaign': campaign(image, ocr, year, energy),
                 'unit': {'home': caption(image, ocr, (12, 679, 118, 695), 'SPARTA COMMAND'),
                          'moves': caption(image, ocr, (12, 694, 117, 709), 'MOVES: 2'),
                          'orders': caption(image, ocr, (12, 707, 116, 724), 'NO ORDERS')},
                 'tile': caption(image, ocr, (185, 676, 235, 694), '(24,24)'),
                 'base': city_marker(image, ocr),
                 'turn_complete': paint.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT})}
    if built:
        map_panel['notice'] = caption(image, ocr, (290, 585, 570, 603),
                                      'GOVERNOR OF SPARTA COMMAND BUILDS COLONY POD.', hud.TEAL_TEXT)
    return map_panel


def city_panel(image, ocr, year, energy, turns, produced=False, support=False):
    dark_blue = (53, 61, 115)
    text = (68, 100, 160)
    city = {'view': 'city-resource',
            'city': caption(image, ocr, (373, 585, 658, 618), 'SPARTA COMMAND', stock.GRAY_TEXT),
            'year': caption(image, ocr, (180, 457, 247, 471), str(year), (120, 164, 212)),
            'energy': caption(image, ocr, (182, 472, 252, 485), str(energy), (120, 164, 212)),
            'project': caption(image, ocr, (30, 638, 111, 654), 'COLONY POD', dark_blue),
            'estimate': caption(image, ocr, (35, 723, 112, 742), f'TURNS: {turns}', text),
            'facilities': caption(image, ocr, (712, 101, 843, 121), 'BASE FACILITIES', dark_blue),
            'ok': editor.button(image, ocr, (529, 511, 771, 536), (630, 513, 667, 530), 'OK'),
            'frame': paint.bounds(image, (164, 66, 857, 539), {editor.OUTLINE}),
            'resource_tabs': [], 'queue_rows': [], 'mineral_cells': [],
            'citizen_portraits': [], 'stationed_units': []}
    for label, left, right, selection in (('RESOURCE', 317, 448, not support), ('SUPPORT', 447, 577, support),
                                          ('PSYCH', 577, 707, False)):
        tab = (left + 3, 301, right - 3, 318)
        city['resource_tabs'].append({'label': label, 'selected': selection,
                                      'bounds': paint.bounds(image, (left, 298, right, 324),
                                                             editor.SELECTED if selection else editor.NORMAL),
                                      'glyph': editor.label(image, ocr, tab, label, editor.BLACK)})
    for index in range(8):
        top = 599 + index * 14
        region = (144, top, 235, top + 13)
        city['queue_rows'].append(caption(image, ocr, region, f'{index + 1}. EMPTY SLOT', (36, 91, 110)))
    for region in ((267, 625, 311, 680), (315, 625, 359, 680)):
        local = image.crop(region).getcolors(4096) or []
        if any(color == (224, 192, 96) for _, color in local):
            city['citizen_portraits'].append({'bounds': paint.bounds(image, region, {(224, 192, 96)})})
    unit_ink = {(0, 255, 0), (163, 188, 185), (226, 203, 176), (235, 235, 235)}
    for region in ((247, 706, 303, 760), (306, 706, 361, 760)):
        local = image.crop(region).getcolors(4096) or []
        if any(color == (0, 255, 0) for _, color in local):
            city['stationed_units'].append({'bounds': paint.bounds(image, region, unit_ink)})
    if (len(city['citizen_portraits']), len(city['stationed_units'])) != ((1, 2) if produced else (2, 1)):
        raise VisionError('waiting for the original citizen and stationed unit counts')
    cell_colors = {(231, 235, 231), (176, 212, 235), (120, 164, 212), (92, 124, 188)}
    for row in range(3):
        y = 659 + 21 * row
        for column in range(9):
            x = 18 + 12 * column
            bounds = paint.bounds(image, (x, y, x + 12, y + 21), cell_colors)
            sample = image.getpixel((x + 4, y + 5))
            city['mineral_cells'].append({'row': row, 'column': column, 'bounds': bounds,
                                          'filled': sample in ((231, 235, 231), (176, 212, 235))})
    return city


def capture(driver, ocr, menus, directory, config):
    cases = read_json(stock.CASES)
    initial, = cases['cases']
    previous = validate_observations(read_json(PREFIX_EVIDENCE), cases)[config['prefix']]
    projection = stock.capture(driver, ocr, menus, directory, initial['input'])
    if canonical(projection) != canonical(previous):
        raise ProtocolError('the first-turn run differs from the independently verified stock launch')
    trace = []

    def observe(identity, reader):
        view = landing.settled(driver, ocr, directory / f'{identity}.png', reader)
        trace.append({'id': identity, 'locations': view})
        return view

    def open_city(label, point, year, energy, turns, produced=False, support=False):
        target = point['base']['sprite']
        stock.click(driver, target, stock.center(target), double=True)
        return observe(label, lambda image: city_panel(image, ocr, year, energy, turns, produced, support))

    def confirm_turn(before, identity):
        stock.click(driver, before['turn_complete'], (899, 582))
        default = observe(f'{identity}-warning', lambda image: turn_warning(image, ocr, False))
        stock.click(driver, default['choices'][1]['bounds'], (470, 372))
        selected = observe(f'{identity}-yes', lambda image: turn_warning(image, ocr, True))
        stock.click(driver, selected['ok']['bounds'], (510, 402))

    opening = observe('opening-map', lambda image: map_frame(image, ocr, menus, 2112, 120, False))
    stock.click(driver, opening['turn_complete'], (899, 582))
    declined = observe('decline-warning', lambda image: turn_warning(image, ocr, False))
    stock.click(driver, declined['ok']['bounds'], (510, 402))
    if observe('cancel-preserves-opening', lambda image: map_frame(image, ocr, menus, 2112, 120, False)) != opening:
        raise ProtocolError('canceling the original turn warning changed the opening map state')
    city = open_city('city-two-turns', opening, 2112, 120, 2)
    stock.click(driver, city['ok']['bounds'], (646, 523))
    before = observe('city-closed-before-first-turn', lambda image: map_frame(image, ocr, menus, 2112, 120, False))
    confirm_turn(before, 'first-turn')
    after_first = observe('first-turn-advanced', lambda image: map_frame(image, ocr, menus, 2113, 121, False))
    city = open_city('city-one-turn', after_first, 2113, 121, 1)
    stock.click(driver, city['ok']['bounds'], (646, 523))
    before = observe('city-closed-before-second-turn', lambda image: map_frame(image, ocr, menus, 2113, 121, False))
    confirm_turn(before, 'second-turn')
    birth = observe('actual-colony-pod-built', lambda image: map_frame(image, ocr, menus, 2114, 122, True))
    city = open_city('new-colony-pod-support', birth, 2114, 122, 26, True, True)
    stock.click(driver, city['resource_tabs'][0]['bounds'], (383, 310))
    observe('new-colony-pod-stationed', lambda image: city_panel(image, ocr, 2114, 122, 26, True))
    return {'prefix': config['prefix'], 'prefix_checkpoints': len(previous['trace']), 'space': stock.spatial.VIEWPORT_SPACE,
            'size': config['viewport'], 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original stock scenario turn case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-stock-scenario-turn-', dir=args.artifacts))
    print(f'Private original classic stock scenario turn captures: {directory}', file=sys.stderr, flush=True)
    dependencies = {stock, stock.classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs,
                    stock.files, hud, landing, paint, stock.spatial}
    paths = [Path(__file__), CASES, stock.CASES, PREFIX_EVIDENCE, *(Path(m.__file__) for m in dependencies)]
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sorted(paths))).hexdigest()
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        menus = editor.menus.glyphs.IngameMenuVision()
        close.callback(menus.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, menus, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
