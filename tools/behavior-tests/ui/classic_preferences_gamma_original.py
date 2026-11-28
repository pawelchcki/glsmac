#!/usr/bin/env python3
"""Measure the remaining classic Preferences tabs and the Gamma dialog."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import audio_visual_locations_original as prefs
from ui import classic_first_turn_warning_original as turn
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-preferences-gamma.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
NAVIGATION = {
    'basic': ('PREFERENCES', 8, 365),
    'advanced': ('ADV. PREFERENCES', 12, 455),
    'automation': ('AUTOMATION PREFERENCES', 14, 501),
    'audio-visual': ('AUDIO/VISUAL PREFERENCES', 8, 355),
}
AUDIO_ID = 'audio-visual'
GAMMA_ACTION = {'gamma-open': '1.000000', 'gamma-change': '1.010000', 'gamma-reopen': '1.000000'}
BLACK = (0, 0, 0)
GREY = (128, 128, 128)
LIGHT = (192, 192, 192)
GRAYSCALE_INK = {(shade, shade, shade) for shade in range(256) if shade != GREY[0]}
VOLUME_PALETTE = {(53, 61, 115), (17, 50, 79)}
GRADIENT_SAMPLES = ((395, 380), (450, 380), (500, 380), (550, 380), (620, 380), (626, 380))


def checkboxes(image, ocr, last_row):
    pixels = image.load()
    rows = []
    for first, last in prefs.bands(range(159, last_row),
                                    lambda y: any(pixels[x, y] == prefs.TEXT for x in range(440, 872))):
        box = (440, first, 872, last)
        label = paint.text(image, box, prefs.TEXT, ocr)
        mid = (first + last - 1) // 2
        bright = sum(min(pixel) > 105 for pixel in image.crop((420, mid - 7, 435, mid + 8)).getdata())
        if bright and not 30 <= bright <= 50:
            raise VisionError('classic Preferences checkbox paint is ambiguous')
        rows.append({'label': label, 'label_bounds': paint.bounds(image, box, {prefs.TEXT}),
                     'checkbox_bounds': paint.bounds(image, (418, mid - 12, 437, mid + 12), prefs.CHECKBOX_PAINT),
                     'checked': bright != 0})
    return rows


def volume_controls(image, ocr):
    buttons = prefs.button_paint(image, image.load(), ocr, (416, 435, 546, 529), 427)
    if set(buttons) != {'MAIN ON', 'VOICE ON', 'SFX ON', 'MUSIC ON'}:
        raise VisionError('classic Preferences volume controls have not settled')
    result = {}
    for name, button in buttons.items():
        top = button['painted_bounds'][1]
        bottom = button['painted_bounds'][3]
        result[name] = {**button,
                        'left_arrow': paint.bounds(image, (544, top, 569, bottom), VOLUME_PALETTE),
                        'thumb': paint.bounds(image, (569, top, 853, bottom), VOLUME_PALETTE),
                        'right_arrow': paint.bounds(image, (853, top, 874, bottom), VOLUME_PALETTE),
                        'track': paint.bounds(image, (565, top, 853, bottom), {BLACK})}
    return result


def preferences(image, ocr, view):
    selected, count, last = NAVIGATION[view]
    controls = prefs.button_paint(image, image.load(), ocr, (185, 148, 415, 536), 201)
    if set(controls) != set(prefs.contract.TABS + prefs.contract.ACTIONS):
        raise VisionError('classic Preferences control list has not settled')
    if [name for name in prefs.contract.TABS if controls[name]['highlighted']] != [selected]:
        raise VisionError('classic Preferences is on a different tab')
    rows = checkboxes(image, ocr, last)
    if len(rows) != count:
        raise VisionError(f'classic Preferences expected {count} visible checkboxes, observed {len(rows)}')
    result = {'view': view, 'controls': controls, 'rows': rows,
              'frame': paint.bounds(image, (171, 144, 900, 548), {(73, 108, 61)})}
    if view == AUDIO_ID:
        result['volume'] = volume_controls(image, ocr)
    return result


def gamma(image, ocr, amount):
    y_value = (475, 335, 551, 359)
    if any(image.getpixel(point) != GREY for point in ((20, 20), (1000, 20), (20, 746), (1000, 746))):
        raise VisionError('classic Gamma has not covered the viewport')
    value = turn.label(image, ocr, y_value, amount, BLACK)
    buttons = {}
    for name, face, glyphs in (
        ('OK', (390, 432, 512, 457), (433, 435, 473, 450)),
        ('CANCEL', (512, 432, 636, 457), (531, 435, 608, 450)),
    ):
        buttons[name] = {'bounds': paint.bounds(image, face, {LIGHT}), 'text': turn.label(image, ocr, glyphs, name, BLACK)}
    slider = {'track': paint.bounds(image, (390, 405, 636, 432), {BLACK}),
              'left-arrow': paint.bounds(image, (395, 410, 417, 429), GRAYSCALE_INK),
              'right-arrow': paint.bounds(image, (607, 410, 629, 429), GRAYSCALE_INK),
              'thumb': paint.bounds(image, (420, 409, 608, 430), {LIGHT})}
    sample = [{'xy': list(point), 'gray': image.getpixel(point)[0]} for point in GRADIENT_SAMPLES]
    return {'view': 'gamma', 'value': value, 'buttons': buttons, 'slider': slider,
            'preview_bounds': paint.bounds(image, (390, 366, 635, 404), GRAYSCALE_INK), 'samples': sample}


def dispatch(driver, action, prior):
    if 'key' in action:
        subprocess.run(['xdotool', 'key', '--clearmodifiers', action['key']],
                       env=driver.env, check=True, timeout=10)
        return
    name = action['control']
    if prior['view'] == 'gamma':
        box = prior['buttons'][name]['bounds'] if name in prior['buttons'] else prior['slider'][name]
    else:
        box = prior['controls'][name]['painted_bounds']
    x, y = action['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('classic Preferences click misses its measured control')
    driver.click(x, y)


def capture(driver, ocr, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    frozen, = read_json(LANDING_RECORD)['observations']
    if config['landing_prefix'] != frozen['id'] or canonical(frozen['output']) != canonical(prefix):
        raise ProtocolError('classic landing differs from the prior independent recording')
    trace = []
    for action in config['actions']:
        identity = action['id']
        dispatch(driver, action, trace[-1]['locations'] if trace else None)
        if identity in GAMMA_ACTION:
            read = lambda image: gamma(image, ocr, GAMMA_ACTION[identity])
        elif identity == 'prefs-cancel':
            read = lambda image: {'view': 'map', **landing.read_map(image, ocr, paint, hud)}
        else:
            view = AUDIO_ID if identity in {'gamma-cancel', 'gamma-recancel'} else identity
            read = lambda image: preferences(image, ocr, view)
        point = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        trace.append({'action': action, 'locations': point})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared classic Preferences and Gamma case')
    case, = request['cases']
    modules = (classic, hud, landing, paint, prefs, turn)
    sources = (Path(__file__), CASES, LANDING_RECORD, *(Path(mod.__file__) for mod in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-gamma-', dir=args.artifacts))
    print(f'Private original classic Gamma captures: {directory}', file=sys.stderr, flush=True)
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
