#!/usr/bin/env python3
"""Trace original classic scenario restrictions and their visible command effects."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_scenario_editor_original as editor
from ui import classic_scenario_victory_original as victory
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-scenario-rules.json'
HQ_BASELINE = HERE / 'observations/smac-gog-classic-menu-modes.json'
RULES = (
    'NO NATIVE LIFE—FUNGUS, MIND WORMS, PLANET, ETC.',
    'NO COLONY PODS CAN BE BUILT.',
    'NO TERRAFORMING (RAISING/LOWERING TERRAIN).',
    'NO TECHNOLOGICAL ADVANCES.',
    'NO TECHNOLOGY TRADING.',
    'NO SECRET PROJECTS CAN BE BUILT.',
    'UNITY PODS NEVER PRODUCE ARTIFACTS.',
    'UNITY PODS NEVER PRODUCE MONOLITHS.',
    'UNITY PODS NEVER PRODUCE RESOURCES.',
    'UNITY PODS NEVER PRODUCE VEHICLES.',
    'UNITY PODS NEVER PRODUCE TECH.',
    'FORCE CURRENT DIFFICULTY LEVEL.',
    'FORCE PLAYER TO PLAY CURRENT FACTION.',
    'NO PLANETARY COUNCIL',
    'NO SOCIAL ENGINEERING',
)
RESTRICTED_PROJECTS = ('SCOUT PATROL', 'FORMERS', 'STOCKPILE ENERGY', 'THE WEATHER PARADIGM')


def rules_dialog(image, ocr, expected):
    rows = []
    for index, name in enumerate(RULES):
        top = 143 + 22 * index
        area = (182, top, 205, top + 20)
        mark = victory.INPUT_INK in set(image.crop(area).getdata())
        if mark != (index in expected):
            raise VisionError(f'original scenario rule mark has not reached {name} setting')
        glyph = (207, top + 1, 835, top + 19)
        observed = paint.text(image, glyph, editor.BLACK, ocr)
        if observed == RULES[0].replace('ETC.', 'ETE.') and index == 0:
            observed = RULES[0]
        if observed != name:
            raise VisionError(f'waiting for the original {name} row')
        rows.append({'index': index, 'checked': mark,
                     'checkbox': {'bounds': paint.bounds(image, area, victory.CHECKED if mark else victory.UNCHECKED)},
                     'plate_bounds': paint.bounds(image, (205, top, 840, top + 20),
                                                  editor.SELECTED if mark else editor.NORMAL),
                     'label': {'label': observed, 'bounds': paint.bounds(image, glyph, {editor.BLACK})}})
    buttons = {'ok': editor.button(image, ocr, (182, 487, 509, 510), (324, 490, 369, 507), 'OK'),
               'cancel': editor.button(image, ocr, (513, 487, 841, 510), (630, 490, 724, 507), 'CANCEL')}
    return {'title': editor.label(image, ocr, (390, 110, 638, 133), 'SPECIAL SCENARIO RULES'),
            'frame': paint.bounds(image, (173, 107, 851, 479), {editor.OUTLINE}),
            'rows': rows, **buttons}


def hq_menu(image, menu_vision, restricted, baseline):
    menu = editor.classic_menus.menu_projection(image, menu_vision, 1)
    rows = menu['child']['rows']
    expected = baseline[1:] if restricted else baseline
    if [(row.get('label'), row.get('tone')) for row in rows] != expected:
        raise VisionError('original HQ menu availability differs from the declared restrictions')
    return menu


def restricted_production(image, ocr):
    options = []
    for index, expected in enumerate(RESTRICTED_PROJECTS):
        left = 175 + index * 135
        region = (left + 2, 73, left + 133, 91)
        inks = city.picker.TITLE_COLORS.intersection(image.crop(region).getdata())
        if len(inks) != 1:
            raise VisionError('original restricted production card has ambiguous title paint')
        observed = paint.text(image, region, next(iter(inks)), ocr)
        if observed != expected:
            raise VisionError('original restricted production card does not match the declared offer')
        options.append({'id': observed.lower().removeprefix('the ').replace(' ', '-'), 'label': observed})
    cards, focused = city.picker.painted_cards(image, options)
    if focused != [1]:
        raise VisionError('original restricted picker has not focused the current Formers project')
    buttons = {}
    for name, box in city.picker.FOOTER:
        measure = paint.bounds(image, box, city.spatial.CONTROL_FILL)
        left, top, right, bottom = measure
        buttons[name] = {'bounds': measure, 'label': city.glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3),
                                                            editor.BLACK, name.upper())}
    return {'view': 'production-picker', 'selected_index': focused[0], 'cards': cards, 'buttons': buttons,
            'frame_bounds': paint.bounds(image, (175, 68, 850, 500), city.picker.CARD_EDGE)}


def read_view(image, ocr, menu_vision, spec, hq_baseline):
    kind = spec['view']
    if kind == 'rules':
        return {'view': kind, 'dialog': rules_dialog(image, ocr, spec['checked'])}
    if kind == 'hq':
        return {'view': kind, 'menu': hq_menu(image, menu_vision, spec.get('restricted', False), hq_baseline)}
    if kind in ('city-tour', 'city'):
        return city.city_view(image, ocr, tour=kind == 'city-tour')
    if kind == 'production-picker':
        return restricted_production(image, ocr)
    return editor.read_frame(image, ocr, menu_vision, spec)


def bounds(previous, control):
    if previous and previous['view'] in ('city-tour', 'city', 'production-picker'):
        return city.allowed_click(previous, control)
    return victory.control(previous, control)


def capture(driver, ocr, menu_vision, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(editor.LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prefix) != canonical(prior['output']):
        raise ProtocolError('fresh original scenario rules run differs from its accepted classic landing')
    default_case = read_json(HQ_BASELINE)['observations'][0]['output']
    hq, = (point['locations']['child']['rows'] for point in default_case['trace'] if point['action']['id'] == 'detailed-hq')
    baseline = [(row.get('label'), row.get('tone')) for row in hq]
    trace = []
    for step in config['actions']:
        if 'key' in step:
            driver.key(step['key'])
        else:
            previous = trace[-1]['locations'] if trace else None
            left, top, right, bottom = bounds(previous, step['control'])
            x, y = step['click']
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('classic scenario restriction input misses the measured control')
            driver.click(x, y)
        locations = landing.settled(driver, ocr, directory / f"{step['id']}.png",
                                    lambda image: read_view(image, ocr, menu_vision, step['observe'], baseline))
        trace.append({'action': step, 'locations': locations})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic scenario restrictions case')
    case, = request['cases']
    modules = (city, city.picker, classic, editor, editor.classic_menus, editor.menus,
               editor.menus.glyphs, hud, landing, paint, victory)
    files = (Path(__file__), CASES, editor.LANDING_RECORD, HQ_BASELINE, *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-scenario-rules-', dir=args.artifacts))
    print(f'Private original classic scenario restrictions captures: {directory}', file=sys.stderr, flush=True)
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
