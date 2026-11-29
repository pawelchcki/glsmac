#!/usr/bin/env python3
"""Observe the original stock Explore scenario launcher and objective review."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import classic_scenario_file_original as files
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-stock-scenario.json'
CHILD_LABELS = ('PLAY SCENARIO', 'CREATE SCENARIO', 'LOAD MAP FILE', 'EDIT SCENARIO')
STOCK_FOLDER = 'ALPHA CENTAURI SCENARIOS'
DIRECTORIES = ('1EXPLORE', '2BUILD', '3CONQUER', 'BOREHOLE', 'BOREHOLE2',
               'FACTION V FACTION', 'MP--2 PLAYERA', 'MP--4 PLAYERA', 'MP--4 PLAYERB', 'SP--7 PLAYERA')
FILENAME = 'EXPLORE.SC'
NAVY = (13, 23, 36)
TITLE = 'EXPLORE & EXPAND'
GRAY_TEXT = (137, 166, 166)


def child_menu(image, ocr):
    menu = classic.read_menu(ocr, image, classic.MAIN_CENTERS[3:])
    if tuple(row['label'] for row in menu['buttons']) != CHILD_LABELS or not menu['buttons'][0]['selected']:
        raise VisionError('waiting for the original Scenario branch and initial Play focus')
    menu['view'] = 'title-scenario'
    menu['heading'] = editor.label(image, ocr, (763, 408, 887, 430), 'SCENARIO')
    menu['heading_frame'] = paint.bounds(image, (683, 397, 970, 436), {(35, 59, 34)})
    return menu


def list_row(image, ocr, index, label, selected):
    top = 194 + 22 * index
    editor.selection(image, selected, label, (646, top + 7))
    ink = NAVY if selected else editor.BLUE
    area = (389, top + 1, 670, top + 17)
    glyph = paint.bounds(image, area, {ink})
    if label != '..':
        read = paint.text(image, area, ink, ocr, compact=True)
        if label == 'SP--7 PLAYERA':
            # The shipped directory name is independently checked on disk.
            # The original tiny unselected seven can look like a question mark.
            read = read.replace('?', '7')
        if read != label.replace(' ', ''):
            raise VisionError(f'original scenario picker row {index} reads {read!r}')
    icon = paint.bounds(image, (370, top + 1, 389, top + 17), files.ICONS)
    bounds = (paint.bounds(image, (367, top, 675, top + 18), editor.SELECTED)
              if selected else paint.union([icon, glyph]))
    return {'label': label, 'selected': selected, 'bounds': bounds, 'icon': icon, 'glyph_bounds': glyph}


def picker(image, ocr, view, labels, index, filename):
    rows = [list_row(image, ocr, i, label, i == index) for i, label in enumerate(labels)]
    field = {'bounds': paint.bounds(image, (368, 481, 674, 508), {editor.BLUE}), 'selection': None}
    if filename:
        selection = paint.bounds(image, (374, 486, 473, 504), {editor.BLUE})
        left, top, right, bottom = selection
        reads = []
        for ink in (tuple(selection), (left, top + 1, right, bottom - 1)):
            try:
                reads.append(paint.text(image, ink, NAVY, ocr, compact=True))
            except VisionError:
                continue
        if filename not in reads:
            raise VisionError('waiting for the original selected scenario path entry')
        field.update(label=filename, selection=selection, glyph_bounds=paint.bounds(image, tuple(selection), {NAVY}))
    return {'view': view, 'frame': paint.bounds(image, (355, 152, 686, 548), {editor.OUTLINE}),
            'title': editor.label(image, ocr, (487, 166, 553, 188), 'LOAD', files.TEAL),
            'list_frame': paint.bounds(image, (364, 188, 678, 486), {files.LIST_DARK}),
            'rows': rows, 'filename_field': field,
            'ok': editor.button(image, ocr, (371, 510, 520, 534), (424, 513, 465, 531), 'OK'),
            'cancel': editor.button(image, ocr, (521, 510, 671, 534), (549, 513, 642, 531), 'CANCEL')}


def rows_of_text(image, area):
    left, top, right, bottom = area
    groups = []
    for y in range(top, bottom):
        if sum(image.getpixel((x, y)) == editor.BLUE for x in range(left, right)) < 4:
            continue
        if groups and y <= groups[-1][-1] + 2:
            groups[-1].append(y)
        else:
            groups.append([y])
    return [(left, group[0] - 1, right, group[-1] + 2) for group in groups if len(group) >= 5]


def story(image, ocr, reviewing):
    if reviewing:
        frame, title, body = (165, 220, 859, 545), (425, 227, 599, 246), (177, 276, 847, 458)
        ok, ink = (178, 486, 844, 511), (495, 489, 530, 507)
        count = 5
    else:
        frame, title, body = (260, 162, 765, 608), (423, 169, 599, 189), (269, 217, 756, 537)
        ok, ink = (268, 568, 754, 593), (494, 572, 529, 590)
        count = 13
    heading = editor.label(image, ocr, title, TITLE)
    lines = rows_of_text(image, body)
    if len(lines) != count:
        raise VisionError('waiting for all original scenario text lines')
    result = {'view': 'objectives' if reviewing else 'briefing',
              'frame': paint.bounds(image, frame, {editor.OUTLINE}), 'title': heading,
              'text_bounds': [paint.bounds(image, row, {editor.BLUE}) for row in lines],
              'ok': editor.button(image, ocr, ok, ink, 'OK')}
    if reviewing:
        objectives = [paint.text(image, row, editor.BLUE, ocr) for row in lines[:2]]
        if 'MIND WORMS' not in objectives[0] or 'COLONY POD TO BUILD A BASE' not in objectives[1]:
            raise VisionError('waiting for the original scenario objective descriptions')
        keys = ('victory', 'sudden_death_victory', 'achieved')
        result['counts'] = {}
        for name, row in zip(keys, lines[2:], strict=True):
            match = re.search(r': (\d+)$', paint.text(image, row, editor.BLUE, ocr))
            if not match:
                raise VisionError('original objective counter could not be read')
            result['counts'][name] = int(match[1])
    else:
        for i, phrase in ((4, 'YOUR OBJECTIVES'), (5, 'MIND WORMS'), (8, 'SPARTA COMMAND'),
                          (12, 'REVIEW SCENARIO OBJECTIVES')):
            if phrase not in paint.text(image, lines[i], editor.BLUE, ocr):
                raise VisionError('waiting for the original Explore briefing')
    return result


def gameplay(image, ocr, menu_vision):
    if sum(image.getpixel((x, 221)) == editor.OUTLINE for x in range(177, 847)) > 100:
        raise VisionError('waiting for the original objectives panel to close')
    menu = editor.menus.observe(image, menu_vision)
    if menu['headers']:
        raise VisionError('waiting for the original gameplay menu lifecycle')
    caption = lambda box, name, ink=hud.GREEN_TEXT: landing.caption(image, ocr, paint, box, name, ink, compact=True)
    controls = {}
    for label, box, anchor, glyph in (
        ('MENU', (0, 521, 130, 555), (20, 539), (20, 529, 108, 549)),
        ('COMMLINK', (892, 521, 1024, 557), (920, 539), (913, 529, 1009, 549)),
    ):
        controls[label] = {'bounds': hud.button_face(image, box, anchor, hud.HUD_BUTTON),
                           'text': caption(glyph, label, hud.ORANGE_TEXT)}
    controls['TURN COMPLETE'] = {'bounds': paint.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}),
                                 'text': caption((833, 574, 977, 591), 'TURN COMPLETE', hud.ORANGE_TEXT)}
    result = {'view': 'gameplay', 'menu': menu, 'controls': controls,
              'panes': {name: hud.frame(image, box, color) for name, box, color in (
                  ('unit', (4, 568, 138, 763), hud.GREEN_OUTLINE),
                  ('tile', (138, 568, 242, 701), hud.GREEN_OUTLINE),
                  ('occupants', (138, 701, 765, 762), hud.GREEN_OUTLINE),
                  ('central', (264, 578, 760, 680), hud.GREEN_OUTLINE),
                  ('campaign', (784, 724, 902, 760), hud.DARK_OUTLINE),
              )},
              'unit': {'home': caption((12, 679, 118, 695), 'SPARTA COMMAND'),
                       'moves': caption((12, 694, 117, 709), 'MOVES: 2'),
                       'orders': caption((12, 707, 116, 724), 'NO ORDERS')},
              'tile': {'tile_xy': [24, 24], 'caption': caption((185, 676, 235, 694), '(24,24)')},
              'campaign': {'year': caption((785, 724, 900, 741), 'MISSION YEAR 2112', hud.TEAL_TEXT),
                           'energy': caption((785, 741, 900, 754), 'ENERGY: 120', hud.TEAL_TEXT)},
              'city': {'name': caption((382, 376, 484, 391), 'SPARTA COMMAND', GRAY_TEXT),
                       'project': caption((381, 390, 485, 405), '(GOV: COLONY POD)', GRAY_TEXT)},
              'minimap_frame': paint.bounds(image, (850, 628, 952, 686), {(255, 255, 255)})}
    return result


def click(driver, target, point, double=False):
    x, y = point
    left, top, right, bottom = target
    if not (left <= x < right and top <= y < bottom):
        raise ProtocolError(f'original scenario action at {point} misses measured location {target}')
    if double:
        subprocess.run(['xdotool', 'mousemove', str(x), str(y), 'click', '--repeat', '2', '--delay', '125', '1'],
                       env=driver.env, check=True, timeout=10)
    else:
        driver.click(x, y)


def center(bounds):
    return ((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2)


def selector_with_filename(driver, ocr, directory, view, labels, index, filename):
    deadline = time.monotonic() + 50
    text_phases = {}
    common = None
    last_error = 'no original selector screenshot'
    scratch = directory / f'{view}-selector.png'
    while time.monotonic() < deadline:
        driver.snapshot(scratch)
        try:
            with ocr.Image.open(scratch) as screenshot:
                image = screenshot.convert('RGB')
                if image.size != (1024, 768):
                    raise VisionError('original selector used the wrong viewport')
                observed = picker(image, ocr, view, labels, index, filename)
            phase = {key: observed['filename_field'].pop(key) for key in ('selection', 'glyph_bounds')}
            if common is not None and observed != common:
                raise ProtocolError('original selector changed outside the blinking filename geometry')
            common = observed
            key = tuple(phase['selection'])
            if key not in text_phases:
                scratch.replace(directory / f'{view}-filename-phase-{len(text_phases)}.png')
                text_phases[key] = phase
            if len(text_phases) == 2:
                common['filename_field']['paint_phases'] = [text_phases[key] for key in sorted(text_phases)]
                return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], **common}
            last_error = 'waiting for a second measured filename paint phase'
        except VisionError as error:
            last_error = str(error)
        time.sleep(0.12)
    raise VisionError(f'original {view} selector did not settle: {last_error}')


def capture(driver, ocr, menus, directory, spec):
    source = driver.executable.parent / 'scenarios' / spec['asset']
    if hashlib.sha256(source.read_bytes()).hexdigest() != spec['asset_sha256']:
        raise ProtocolError('unsupported original stock Explore scenario fingerprint')
    folder = source.parent.parent
    if sorted(path.name.upper().replace(' ', '') for path in folder.iterdir() if path.is_dir()) != sorted(
            name.replace(' ', '') for name in DIRECTORIES):
        raise ProtocolError('unexpected original stock scenario directories')
    trace = []

    def add(identity, snapshot):
        trace.append({'id': identity, 'locations': snapshot})
        return snapshot

    def observe(identity, reader):
        return add(identity, landing.settled(driver, ocr, directory / f'{identity}.png', reader))

    def main(identity, focus):
        return add(identity, classic.settled(driver, ocr, directory / f'{identity}.png',
                                            classic.MAIN_CENTERS, 'START GAME', focus))

    def select(view, identity, labels, index, filename=None):
        if filename:
            return add(identity, selector_with_filename(driver, ocr, directory, view, labels, index, filename))
        return observe(identity, lambda image: picker(image, ocr, view, labels, index, filename))

    driver.start()
    start = main('title', 0)
    click(driver, start['buttons'][2]['plate_bounds'], (826, 436))
    scenario = observe('scenario', lambda image: child_menu(image, ocr))
    click(driver, scenario['buttons'][0]['plate_bounds'], (826, 513))
    root = select('root', 'load', ('..', STOCK_FOLDER), 0)
    click(driver, root['cancel']['bounds'], (594, 522))
    returned = main('load-canceled', 2)
    click(driver, returned['buttons'][2]['plate_bounds'], (826, 436))
    scenario = observe('scenario-reopened', lambda image: child_menu(image, ocr))
    click(driver, scenario['buttons'][0]['plate_bounds'], (826, 513))
    root = select('root', 'load-reopened', ('..', STOCK_FOLDER), 0)
    click(driver, root['rows'][1]['bounds'], (465, 225), double=True)
    stock = select('stock', 'stock-scenarios', ('..', *DIRECTORIES), 1, '1EXPLORE')
    click(driver, stock['rows'][1]['bounds'], (420, 225), double=True)
    explore = select('explore', 'explore-directory', ('..', FILENAME), 1, FILENAME)
    click(driver, explore['ok']['bounds'], (445, 521))
    briefing = observe('briefing', lambda image: story(image, ocr, False))
    click(driver, briefing['ok']['bounds'], (510, 580))
    observe('playable', lambda image: gameplay(image, ocr, menus))
    subprocess.run(['xdotool', 'key', '--clearmodifiers', 'equal'], env=driver.env, check=True, timeout=10)
    objectives = observe('objectives-key', lambda image: story(image, ocr, True))
    click(driver, objectives['ok']['bounds'], (510, 499))
    original_map = observe('objective-dismissed', lambda image: gameplay(image, ocr, menus))
    click(driver, original_map['controls']['MENU']['bounds'], (65, 539))
    root = observe('map-menu', lambda image: editor.classic_menus.menu_projection(image, menus, None))
    target = root['headers'][1]
    if target['label'] != 'HQ':
        raise ProtocolError('missing original HQ menu header')
    click(driver, target['bounds'], center(target['bounds']))
    hq = observe('headquarters-menu', lambda image: editor.classic_menus.menu_projection(image, menus, 1))
    target, = (row for row in hq['child']['rows'] if row.get('label') == 'REVIEW SCENARIO OBJECTIVES')
    click(driver, target['bounds'], center(target['bounds']))
    review = observe('objectives-menu', lambda image: story(image, ocr, True))
    if review != objectives:
        raise ProtocolError('the original menu and keyboard objective panels differ')
    click(driver, review['ok']['bounds'], (510, 499))
    if observe('objective-returned-to-menu', lambda image: editor.classic_menus.menu_projection(image, menus, None)) != root:
        raise ProtocolError('the original HQ review did not return to the same root menu')
    click(driver, original_map['controls']['MENU']['bounds'], (65, 539))
    if observe('returned-to-map', lambda image: gameplay(image, ocr, menus)) != original_map:
        raise ProtocolError('review changed the observed original map state')
    return {'space': spatial.VIEWPORT_SPACE, 'size': spec['viewport'], 'scenario_sha256': spec['asset_sha256'],
            'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original stock Explore scenario')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-stock-scenario-', dir=args.artifacts))
    print(f'Private original classic stock scenario captures: {directory}', file=sys.stderr, flush=True)
    dependencies = (classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs, files, hud, landing,
                    paint, spatial)
    sources = (Path(__file__), CASES, *(Path(module.__file__) for module in dependencies))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        menus = editor.menus.glyphs.IngameMenuVision()
        close.callback(menus.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, menus, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
