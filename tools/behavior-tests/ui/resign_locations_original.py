#!/usr/bin/env python3
"""Observe original resignation, score and Planetary Archives controls."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import ingame_menu_locations_original as menu
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError
from ui.workshop_trace_original import MODAL_STATE


CASES = Path(__file__).with_name('cases') / 'resign-locations.json'
SIZE = (1024, 768)
BLUE = (92, 124, 188)
SCORE_BLUE = (104, 140, 196)
BLACK = (0, 0, 0)
GREEN = (88, 140, 44)
BRIGHT_GREEN = (16, 228, 0)
WHITE = (216, 224, 235)
ORANGE = (232, 136, 8)
NORMAL = {(103, 91, 181), (28, 80, 99)}
SELECTED = {(104, 140, 196), (120, 164, 212)}
YEAR = 0x009A64D4
HUMAN_MASK = 0x009A64E8
ALIVE_MASK = 0x009A64E9
PREFIX = ('map-ready', 'game-menu', 'game-cascade', 'confirm-default')
PATHS = {
    'resign-default-decline': (*PREFIX, 'declined'),
    'resign-confirm-and-archives': (*PREFIX, 'confirm-yes', 'score', 'archives'),
}


def glyph(image, ocr, box, color, expected):
    label = text(image, box, color, ocr).replace('’', "'")
    # The original bitmap capital I OCRs as a vertical bar in this font.
    label = label.replace(' | ', ' I ')
    if label != expected:
        raise VisionError(f'original retirement label {label!r} differs from {expected!r}')
    return {'label': label, 'bounds': bounds(image, box, {color})}


def control(image, ocr, face_box, label_box, expected, colors=NORMAL):
    label = glyph(image, ocr, label_box, BLACK, expected)
    return {'label': label['label'], 'glyph_bounds': label['bounds'], 'bounds': bounds(image, face_box, colors)}


def confirm(image, ocr, yes):
    choices = []
    for index, (top, label) in enumerate(((320, "SORRY, I'M AFRAID I CAN'T DO THAT."),
                                         (342, 'YES, OPEN THE POD BAY DOORS!'))):
        selected = image.getpixel((715, top + 7)) in SELECTED
        if selected != (index == int(yes)):
            raise VisionError('original retirement choice focus has not settled')
        face = SELECTED if selected else NORMAL
        row = control(image, ocr, (269, top, 753, top + 20), (273, top + 2, 550, top + 18), label, face)
        choices.append(dict(row, selected=selected))
    return {
        'frame_bounds': bounds(image, (262, 257, 760, 394), {(49, 78, 44)}),
        'title': glyph(image, ocr, (355, 266, 682, 282), BLUE, "SID MEIER'S ALPHA CENTAURI"),
        'prompt': glyph(image, ocr, (270, 287, 753, 316), BLUE, 'ARE YOU READY TO RETIRE?'),
        'choices': choices,
        'ok': control(image, ocr, (269, 372, 753, 392), (420, 374, 604, 389), 'OK'),
    }


def score(image, ocr):
    rows = []
    for top, bottom, color, name, value in ((34, 49, GREEN, 'POPULATION', '+1'),
                                             (49, 63, GREEN, 'TECHNOLOGY', '+1'),
                                             (74, 94, BRIGHT_GREEN, 'ALPHA CENTAURI SCORE', '2')):
        rows.append({'label': glyph(image, ocr, (196, top, 359, bottom), color, name),
                     'value': glyph(image, ocr, (795, top, 830, bottom), color, value)})
    hud_icons = []
    palette = {(53, 61, 115), BLUE, (120, 164, 212)}
    for index, left in enumerate(range(263, 516, 42)):
        area = (left, 713, left + 36, 756)
        highlighted = bounds(image, area, palette)
        focused = any(pixel == (120, 164, 212) for pixel in image.crop(area).getdata())
        hud_icons.append({'index': index, 'bounds': highlighted, 'highlighted': focused})
    if [entry['index'] for entry in hud_icons if entry['highlighted']] != [6]:
        raise VisionError('original score HUD icon is not highlighted')
    return {
        'frame_bounds': bounds(image, (190, 6, 833, 507), {(59, 90, 51)}),
        'title': glyph(image, ocr, (382, 8, 651, 27), SCORE_BLUE, 'GAIAN ALPHA CENTAURI SCORE'),
        'rows': rows,
        'controls': [control(image, ocr, (259, 505, 512, 533), (280, 512, 485, 527), 'DATALINKS'),
                     control(image, ocr, (512, 505, 765, 533), (540, 512, 720, 527), 'CLOSE')],
        'hud_caption': glyph(image, ocr, (405, 580, 693, 602), SCORE_BLUE,
                             'GAIAN ALPHA CENTAURI SCORE, M.Y. 2101'),
        'hud_icons': hud_icons,
    }


def archives(image, ocr):
    copy = ((390, 416, 'FOLLOWING YOUR RETIREMENT, THE'), (416, 438, 'PEOPLE COLLECT YOUR MOST'),
            (439, 460, 'MEMORABLE WRITINGS INTO A'), (460, 484, 'HOLOBOOK OF WISDOM ENTITLED:'))
    return {
        'title': [glyph(image, ocr, (192, 107, 370, 134), WHITE, 'WELCOME TO THE'),
                  glyph(image, ocr, (185, 136, 376, 169), WHITE, 'PLANETARY ARCHIVES')],
        'explanation': [glyph(image, ocr, (156, top, 392, bottom), ORANGE, label) for top, bottom, label in copy],
        'art': {'book': bounds(image, (185, 215, 375, 375), {(53, 61, 115)}),
                'portrait': bounds(image, (230, 515, 325, 627), {(53, 61, 115)}),
                'divider': bounds(image, (413, 110, 427, 649), {GREEN})},
        'title_of_work': glyph(image, ocr, (430, 625, 747, 646), WHITE,
                               "LADY DEIRDRE'S BIG BOOK OF RECYCLING TANKS HUMOR"),
        'rating': glyph(image, ocr, (468, 647, 731, 670), WHITE, 'ALPHA CENTAURI RATING: 0%'),
        'close': control(image, ocr, (758, 643, 895, 678), (784, 652, 866, 666), 'CLOSE',
                         {(32, 8, 6), (136, 12, 12)}),
    }


def map_view(image, context, menu_vision, point_id):
    panel = menu.observe(image, menu_vision)
    child = panel['child']
    target = {'map-ready': (0, None), 'game-menu': (9, None), 'game-cascade': (9, 0), 'declined': (9, None)}
    colors = (len(panel['headers']), child['parent_index'] if child else None)
    if colors != target[point_id]:
        raise VisionError('original map menu lifecycle has not settled')
    if child and not any(row.get('label') == 'RESIGN' for row in child['rows']):
        raise VisionError('original Game cascade has no Resign label')
    context.require_text(image, (785, 572, 1013, 598), 'TURN COMPLETE')
    menu_face = hud.HUD_BUTTON | {(161, 86, 15), (136, 69, 28), (255, 255, 255)}
    return {'menu_control': hud.button_face(image, (0, 521, 130, 555), (20, 539), menu_face),
            **panel}


def main_view(memory):
    modal = memory.image_word(MODAL_STATE, signed=True)
    if modal not in (0, 1):
        raise VisionError('original modal flag is outside the observed range')
    return {'turn': memory.image_word(YEAR, signed=True), 'modal_flag': modal,
            'human_mask': memory.read(memory.address(HUMAN_MASK), 1)[0],
            'alive_mask': memory.read(memory.address(ALIVE_MASK), 1)[0]}


def observe(driver, context, menu_vision, directory, identity, action, initial):
    ocr = context.vision
    previous = None
    last_error = 'no frame'
    deadline = time.monotonic() + 25
    path = directory / f'resign-{identity}.png'
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            memory = original.NativeMemory(driver)
            try:
                native = main_view(memory)
            finally:
                memory.close()
            with ocr.Image.open(path) as screenshot:
                if screenshot.size != SIZE:
                    raise ProtocolError('original resignation requires the unscaled viewport')
                image = screenshot.convert('RGB')
                if identity.startswith('confirm-'):
                    picture = confirm(image, ocr, identity == 'confirm-yes')
                elif identity == 'score':
                    picture = score(image, ocr)
                elif identity == 'archives':
                    picture = archives(image, ocr)
                else:
                    picture = map_view(image, context, menu_vision, identity)
            point = {'id': identity, 'input': action, 'native': native, 'paint': picture}
            if point == previous:
                if original.native(driver) != initial:
                    raise ProtocolError(f'original resignation changed the guarded world at {identity}')
                return point
            previous = point
            last_error = 'original retirement observation has not repeated'
        except VisionError as failure:
            last_error = str(failure)
            previous = None
        time.sleep(.2)
    raise ProtocolError(f'original retirement did not settle at {identity}: {last_error}')


def capture(driver, setup_vision, context, menu_vision, directory, case, map_data):
    maps = driver.work / 'game/maps'
    for entry in maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    (maps / 'PLANET.MP').write_bytes(map_data)
    config = case['input']
    world = original.setup(driver, setup_vision, context, directory, config['seed'])
    trace = []
    for identity, action in zip(PATHS[case['id']], [None, *config['actions']], strict=True):
        if isinstance(action, str):
            original.base.raw_key(driver, action)
        elif action:
            driver.click(*action)
        trace.append(observe(driver, context, menu_vision, directory, identity, action, world))
    return {'space': spatial.VIEWPORT_SPACE, 'size': list(SIZE), 'world': world, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    declared = probe_request(read_json(CASES))['cases']
    if not request['cases'] or any(case not in declared for case in request['cases']):
        raise ProtocolError('expected the declared original retirement cases')
    digest = hashlib.sha256(original.fingerprint().encode('ascii'))
    for path in (Path(__file__), CASES, Path(menu.__file__), Path(menu.glyphs.__file__),
                 Path(hud.__file__), Path(spatial.__file__), Path(pixels.__file__)):
        digest.update(path.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    map_data = original.base.arid_map()
    results = []
    metadata = None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix='resign-', dir=args.artifacts))
        print(f'Private original retirement captures: {directory}', file=sys.stderr, flush=True)
        setup_vision = original.base.FactionVision()
        context = original.transport.base.ContextVision()
        menu_vision = menu.glyphs.IngameMenuVision()
        driver = None
        try:
            driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
            output = capture(driver, setup_vision, context, menu_vision, directory, case, map_data)
            observed = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest.hexdigest(),
                            map_sha256=hashlib.sha256(map_data).hexdigest(), ocr_version=menu_vision.vision.version,
                            ocr_model_sha256=menu_vision.vision.model_sha256)
            if metadata is not None and observed != metadata:
                raise ProtocolError('original runtime metadata changed across resignation cases')
            metadata = observed
            results.append({'id': case['id'], 'status': 'ok', 'output': output})
        finally:
            if driver is not None:
                driver.close()
            setup_vision.vision.close()
            context.vision.close()
            menu_vision.close()
    write_response(metadata, results)


if __name__ == '__main__':
    main()
