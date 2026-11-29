#!/usr/bin/env python3
"""Measure original classic Scenario Victory Conditions and Parameters."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-scenario-victory.json'
VICTORY = (
    'OBJECTIVE UNITS MUST REACH FRIENDLY OBJECTIVE BASE.',
    'OBJECTIVE UNITS MUST REACH FRIENDLY HQ BASE.',
    'ALL ARTIFACTS ARE OBJECTIVE UNITS.',
    'SECRET PROJECTS COUNT AS OBJECTIVES.',
    'ALL BASES COUNT AS OBJECTIVES.',
    'ALL TERRAIN ENHANCEMENTS COUNT AS OBJECTIVES.',
    'BASE FACILITIES AS OBJECTIVES.',
    'EACH SQUARE OF TERRITORY COUNTS AS OBJECTIVE.',
    'EACH ENERGY CREDIT COUNTS AS OBJECTIVE.',
    'EACH POPULATION UNIT COUNTS AS OBJECTIVE.',
    'EACH TECHNOLOGY COUNTS AS OBJECTIVE.',
    'SOLO MISSION: ONLY HUMAN PLAYER VICTORY/DEFEAT.',
    'HIGHEST ALPHA CENTAURI SCORE WINS.',
)
PARAMETERS = (
    'OBJECTIVES REQUIRED FOR VICTORY:', 'OBJECTIVES FOR SUDDEN DEATH VICTORY:',
    'POINTS FOR EACH OBJECTIVE ACHIEVED:', 'BONUS POINTS FOR ACHIEVING VICTORY:',
    'STARTING YEAR OF TIME FRAME:', 'FINAL YEAR OF SCENARIO:', 'CURRENT SUNSPOT TURNS-TO-GO:',
)
CHECKED = {(53, 61, 115), (17, 50, 79), (92, 124, 188), (120, 164, 212)}
UNCHECKED = {(11, 18, 24), (13, 28, 48), (13, 25, 42)}
SELECTION = (100, 81, 63)
INPUT_INK = (120, 164, 212)


def buttons(image, ocr, top):
    return {text.lower(): editor.button(image, ocr, (left, top, right, top + 23),
                                        (center - 38, top + 3, center + 39, top + 20), text)
            for text, left, right, center in (('OK', 195, 509, 352), ('CANCEL', 513, 827, 669))}


def victory(image, ocr, active):
    rows = []
    for index, name in enumerate(VICTORY):
        y = 187 + 22 * index
        mark_box = (198, y, 220, y + 20)
        enabled = INPUT_INK in set(image.crop(mark_box).getdata())
        if enabled != (index in active):
            raise VisionError(f'original victory condition has not reached {name} setting')
        rows.append({'index': index, 'checked': enabled,
                     'checkbox': {'bounds': paint.bounds(image, mark_box, CHECKED if enabled else UNCHECKED)},
                     'plate_bounds': paint.bounds(image, (221, y, 825, y + 20),
                                                  editor.SELECTED if enabled else editor.NORMAL),
                     'label': editor.label(image, ocr, (222, y + 1, 818, y + 19), name, editor.BLACK)})
    return {'title': editor.label(image, ocr, (375, 154, 640, 176), 'SCENARIO VICTORY CONDITIONS'),
            'frame': paint.bounds(image, (186, 150, 838, 477), {editor.OUTLINE}),
            'rows': rows, **buttons(image, ocr, 487)}


def parameters(image, ocr, target, drafting):
    rows = []
    expected = (target, 9999, 0, 0, 2100, 2600)
    for index, name in enumerate(PARAMETERS):
        top = 293 + 23 * index
        area = (456, top, 506, top + 21)
        selected = SELECTION in set(image.crop(area).getdata())
        if selected != (index != 0 or not drafting):
            raise VisionError('original scenario parameter selection has not settled')
        selection = paint.bounds(image, area, {SELECTION}) if selected else None
        digits = selection or (456, top + 3, 502, top + 19)
        color = editor.BLACK if selected else INPUT_INK
        data = {'bounds': paint.bounds(image, digits, {color}), 'selection': selection}
        if index < len(expected):
            text = paint.text(image, digits, color, ocr, compact=True)
            if text != str(expected[index]):
                raise VisionError(f'waiting for the original {name} value')
            data['value'] = int(text)
        rows.append({'index': index, 'label': editor.label(image, ocr, (199, top + 3, 455, top + 20),
                                                             name, INPUT_INK), 'entry': data})
    return {'title': editor.label(image, ocr, (383, 258, 648, 282), 'SCENARIO PARAMETERS'),
            'frame': paint.bounds(image, (187, 255, 837, 464), {editor.OUTLINE}),
            'rows': rows, **buttons(image, ocr, 471)}


def view(image, ocr, menu_vision, spec):
    name = spec['view']
    if name in ('root', 'warning', 'scenario'):
        return editor.read_frame(image, ocr, menu_vision, spec)
    dialog = (victory(image, ocr, spec['checked']) if name == 'victory'
              else parameters(image, ocr, spec['target'], spec.get('drafting', False)))
    year = landing.caption(image, ocr, paint, (784, 726, 900, 741), 'MISSION YEAR 2101', hud.TEAL_TEXT, compact=True)
    return {'view': name, 'dialog': dialog, 'campaign_year': year}


def control(previous, declared):
    role, _, value = declared.partition(':')
    if role == 'option':
        return previous['dialog']['rows'][int(value)]['checkbox']['bounds']
    return editor.control_bounds(previous, declared)


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(editor.LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh original victory setup differs from its independent landing')
    trace = []
    for step in config['actions']:
        previous = trace[-1]['locations'] if trace else None
        if 'type' in step:
            subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '100', step['type']],
                           env=driver.env, check=True, timeout=10)
        else:
            left, top, right, bottom = control(previous, step['control'])
            x, y = step['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('classic scenario victory click misses the measured control')
            driver.click(x, y)
        result = landing.settled(driver, ocr, directory / f"{step['id']}.png",
                                  lambda image: view(image, ocr, menu_vision, step['observe']))
        trace.append({'action': step, 'locations': result})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared classic Scenario Victory Conditions and Parameters case')
    case, = request['cases']
    modules = (classic, editor, editor.classic_menus, editor.menus, editor.menus.glyphs, hud, landing, paint)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-victory-', dir=args.artifacts))
    print(f'Private original classic victory settings captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        vision = editor.menus.glyphs.IngameMenuVision()
        close.callback(vision.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        result = capture(driver, ocr, vision, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
