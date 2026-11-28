#!/usr/bin/env python3
"""Record original Scenario Editor reserves and mission-year entry controls."""

import argparse
from contextlib import ExitStack
import hashlib
from itertools import pairwise
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from compare import read_json, write_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-scenario-values.json'
FACTIONS = ('GAIANS', 'HIVE', 'UNIVERSITY', 'MORGANITES', 'SPARTANS', 'BELIEVERS', 'PEACEKEEPERS')
LEADERS = ('DEIRDRE', 'YANG', 'ZAKHAROV', 'MORGAN', 'SANTIAGO', 'MIRIAM', 'LAL')
BLUE = editor.BLUE
BLACK = editor.BLACK
SELECTION = (100, 81, 63)
INPUT_INK = (120, 164, 212)
OUTLINE = editor.OUTLINE


def label(image, ocr, box, text, color=BLUE):
    return editor.label(image, ocr, box, text, color)


def integer(text):
    value = text.translate(str.maketrans({'I': '1', 'O': '0'}))
    if not value.isdecimal():
        raise VisionError('original classic numeric field is not legible')
    return int(value)


def campaign(image, ocr, year):
    year_text = landing.caption(image, ocr, paint, (784, 726, 900, 741),
                                f'MISSION YEAR {year}', hud.TEAL_TEXT, compact=True)
    reserve = integer(paint.text(image, (830, 741, 868, 755), hud.TEAL_TEXT, ocr, compact=True))
    number = paint.bounds(image, (830, 741, 868, 755), {hud.TEAL_TEXT})
    return {'year': year_text, 'reserve': reserve, 'reserve_bounds': number,
            'frame': hud.frame(image, (784, 724, 902, 760), hud.DARK_OUTLINE)}


def chooser(image, ocr, index):
    choices = {}
    for position, name in enumerate(FACTIONS):
        top = 306 + 22 * position
        selected = editor.selection(image, position == index, name, (760, top + 8))
        choices[name] = {'bounds': paint.bounds(image, (211, top, 810, top + 20),
                                               editor.SELECTED if selected else editor.NORMAL),
                         'glyph': label(image, ocr, (214, top + 2, 371, top + 19), name, BLACK),
                         'selected': selected}
    return {'title': label(image, ocr, (423, 271, 590, 294), 'SELECT A FACTION'),
            'frame': paint.bounds(image, (200, 264, 824, 506), {OUTLINE}),
            'choices': choices,
            'ok': editor.button(image, ocr, (212, 473, 509, 496), (342, 476, 375, 491), 'OK'),
            'cancel': editor.button(image, ocr, (513, 473, 810, 496), (626, 476, 699, 493), 'CANCEL')}


def leader_summary(image, ocr):
    left, top, right, bottom = (179, 291, 843, 312)
    columns = [x for x in range(left, right) if any(image.getpixel((x, y)) == BLUE for y in range(top, bottom))]
    gaps = [(start, end) for start, end in pairwise(columns) if end - start >= 8]
    if len(gaps) != 13:
        raise VisionError('original leader ledger has no seven complete leader/value groups')
    separators = gaps[1::2]
    starts = [columns[0], *(end for _, end in separators)]
    stops = [*(start + 1 for start, _ in separators), columns[-1] + 1]
    leaders = []
    for name, start, stop in zip(LEADERS, starts, stops, strict=True):
        box = (start, top, stop, bottom)
        read = paint.text(image, box, BLUE, ocr).replace('}', ')')
        match = re.fullmatch(rf'\({name}: ([0-9IO]+)\)', read)
        if not match:
            raise VisionError(f'waiting for the measured original {name} reserve')
        leaders.append({'name': name, 'reserve': integer(match[1]), 'bounds': paint.bounds(image, box, {BLUE})})
    return leaders


def entry(image, ocr, value_type, selected, faction):
    is_year = value_type == 'year'
    x, y, width = (283, 294, 32) if is_year else (242, 320, 16)
    full_field = (176, y - 6, 848, y + 29)
    selection_box = (x - 1, y - 1, x + width + 4, y + 21)
    if (image.getpixel((x + 1, y + 1)) == SELECTION) != selected:
        raise VisionError('waiting for original numeric entry selection')
    ink = BLACK if selected else INPUT_INK
    digits = (x, y + 3, x + width, y + 18)
    value = integer(paint.text(image, digits, ink, ocr, compact=True))
    data = {'title': label(image, ocr, (370, 259, 653, 282), 'SET MISSION YEAR' if is_year
                           else f'SET {faction} ENERGY RESERVES'),
            'frame': paint.bounds(image, (173, 255, 852, y + 30), {OUTLINE}),
            'field': paint.bounds(image, full_field, {OUTLINE}),
            'caption': label(image, ocr, (181, y + 2, x - 3, y + 19), 'MISSION YEAR:' if is_year else 'ENERGY:',
                             INPUT_INK),
            'value': value, 'value_bounds': paint.bounds(image, digits, {ink}),
            'selection': paint.bounds(image, selection_box, {SELECTION}) if selected else None,
            'ok': editor.button(image, ocr, (180, 333 if is_year else 353, 509, 355 if is_year else 375),
                                (329, 336 if is_year else 355, 366, 353 if is_year else 372), 'OK'),
            'cancel': editor.button(image, ocr, (513, 333 if is_year else 353, 842, 355 if is_year else 375),
                                    (628, 336 if is_year else 355, 728, 353 if is_year else 372), 'CANCEL')}
    if not is_year:
        data['leaders'] = leader_summary(image, ocr)
    return data


def view(image, ocr, menu_vision, spec, baseline):
    kind = spec['view']
    index = 6 if kind == 'scenario' else None
    data = {'view': kind, 'menu': editor.menu(image, ocr, menu_vision, index, spec.get('active', False)),
            'campaign': campaign(image, ocr, spec.get('year', 2101))}
    if kind == 'warning':
        data['dialog'] = editor.warning(image, ocr, spec['choice'] == 1)
    elif kind == 'faction':
        data['dialog'] = chooser(image, ocr, spec['choice'])
    elif kind in ('energy', 'year'):
        data['dialog'] = entry(image, ocr, kind, spec['selected'], spec.get('faction'))
    expected_reserve = spec.get('reserve', baseline)
    if expected_reserve is not None and data['campaign']['reserve'] != expected_reserve:
        raise VisionError('waiting for original Gaian reserve in the campaign HUD')
    if kind in ('energy', 'year'):
        value = spec.get('value', baseline)
        if data['dialog']['value'] != value:
            raise VisionError('waiting for the declared original numeric entry')
    if kind == 'energy':
        actual = [leader['reserve'] for leader in data['dialog']['leaders']]
        expected = [expected_reserve, spec.get('hive', 10), 10, 110, 10, 10, 10]
        if actual != expected:
            raise VisionError('waiting for the declared all-leader reserve readback')
    return data


def stable_starting_fields(actual, spec, baseline):
    """Hold randomized original reserves to their own process's initial value."""
    data = {**actual, 'campaign': dict(actual['campaign'])}
    if 'reserve' not in spec:
        data['campaign']['reserve'] = 'original-start'
        left, top, _, bottom = data['campaign'].pop('reserve_bounds')
        data['campaign']['reserve_origin_and_height'] = [left, top, bottom - top]
    if spec['view'] == 'energy':
        dialog = {**actual['dialog'], 'leaders': [dict(row) for row in actual['dialog']['leaders']]}
        data['dialog'] = dialog
        if 'reserve' not in spec:
            dialog['leaders'][0]['reserve'] = 'original-start'
        if spec.get('value', baseline) == baseline and 'value' not in spec:
            dialog['value'] = 'original-start'
            left, top, _, bottom = dialog.pop('value_bounds')
            dialog['value_origin_and_height'] = [left, top, bottom - top]
    return data


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(editor.LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh original editor values run differs from its accepted classic landing')
    baseline = None
    trace, raw = [], []
    for action in config['actions']:
        if 'type' in action:
            subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '100', action['type']],
                           env=driver.env, check=True, timeout=10)
        else:
            before = trace[-1]['locations'] if trace else None
            left, top, right, bottom = editor.control_bounds(before, action['control'])
            x, y = action['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('original editor values input misses its measured control')
            driver.click(x, y)
        spec = action['observe']
        datum = landing.settled(driver, ocr, directory / f"{action['id']}.png",
                                lambda image: view(image, ocr, menu_vision, spec, baseline))
        if baseline is None:
            baseline = datum['campaign']['reserve']
        raw.append({'id': action['id'], 'locations': datum})
        trace.append({'action': action, 'locations': stable_starting_fields(datum, spec, baseline)})
    write_json(directory / 'absolute-original-values.json', raw)
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic Scenario Editor values case')
    case, = request['cases']
    modules = (classic, editor, editor.classic_menus, hud, landing, menus, menus.glyphs, paint)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-editor-values-', dir=args.artifacts))
    print(f'Private original classic Scenario Editor values captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        vision = menus.glyphs.IngameMenuVision()
        close.callback(vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, vision, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
