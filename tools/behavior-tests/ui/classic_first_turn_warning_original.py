#!/usr/bin/env python3
"""Measure original classic end-turn warning replies and the displayed year."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-first-turn-warning.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
NORMAL = {(103, 91, 181), (28, 80, 99)}
SELECTED = {(104, 140, 196), (120, 164, 212)}
PANEL = (261, 257, 762, 416)


def label(image, ocr, box, expected, color=BLUE, compact=False):
    return landing.caption(image, ocr, paint, box, expected, color, compact=compact)


def warned(image, ocr, affirmative):
    choices = {}
    for index, (identity, text, y) in enumerate((('cancel', 'CANCEL.', 340), ('yes', 'YES, END THE TURN.', 362))):
        selected = image.getpixel((715, y + 7)) in SELECTED
        if selected != (index == int(affirmative)):
            raise VisionError('original classic warning control focus has not settled')
        label_box = (274, y + 3, 486, y + 19)
        face_box = (267, y - 1, 754, y + 21)
        ink = label(image, ocr, label_box, text, BLACK)
        choices[identity] = {'bounds': paint.bounds(image, face_box, SELECTED if selected else NORMAL),
                             'label': ink, 'selected': selected}
    ok = {'bounds': paint.bounds(image, (267, 390, 754, 414), NORMAL),
          'label': label(image, ocr, (483, 393, 537, 410), 'OK', BLACK)}
    return {'view': 'turn-warning', 'frame_bounds': paint.bounds(image, PANEL, {(49, 78, 44)}),
            'title': label(image, ocr, (362, 261, 662, 281), 'OPERATIONS DIRECTOR'),
            'prompt': [label(image, ocr, (268, 287, 754, 310),
                             'SOME OF OUR UNITS HAVE NOT YET MOVED THIS TURN. DO YOU REALLY WANT TO'),
                       label(image, ocr, (268, 308, 753, 330), 'END THE TURN NOW?')],
            'choices': choices, 'ok': ok}


def map_year(image, ocr, year):
    campaign = label(image, ocr, (784, 726, 900, 741), f'MISSION YEAR {year}', hud.TEAL_TEXT, compact=True)
    turn = label(image, ocr, (833, 574, 977, 591), 'TURN COMPLETE', hud.ORANGE_TEXT)
    scout = label(image, ocr, (32, 637, 118, 655), 'SCOUT PATROL', hud.GREEN_TEXT, compact=True)
    movement = label(image, ocr, (12, 696, 78, 709), 'MOVES:1', hud.GREEN_TEXT, compact=True)
    orders = label(image, ocr, (10, 708, 131, 724), 'NO ORDERS', hud.GREEN_TEXT, compact=True)
    return {'view': 'map', 'year': year, 'campaign_year': campaign,
            'turn_complete': {'bounds': paint.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}), 'label': turn},
            'scout': {'type': scout, 'moves': movement, 'orders': orders}}


def settle_action(driver, ocr, directory, action, prior):
    identity = action['id']
    if 'key' in action:
        driver.key(action['key'])
    else:
        control = action['control']
        if control == 'turn-complete':
            box = prior['turn_complete']['bounds']
        elif control == 'ok':
            box = prior['ok']['bounds']
        else:
            box = prior['choices'][control]['bounds']
        x, y = action['click']
        if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
            raise ProtocolError('classic turn action misses the independently measured control')
        driver.click(x, y)
    if identity in ('warning-default-decline', 'warning-confirm'):
        year = 2102 if identity == 'warning-confirm' else 2101
        read = lambda image: map_year(image, ocr, year)
    else:
        read = lambda image: warned(image, ocr, identity == 'warning-choose-yes')
    return landing.settled(driver, ocr, directory / f'{identity}.png', read)


def capture(driver, ocr, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior, = read_json(LANDING_RECORD)['observations']
    if prior['id'] != config['landing_prefix'] or canonical(prior['output']) != canonical(prefix):
        raise ProtocolError('fresh original classic landing does not match its prior independent recording')
    start = landing.settled(driver, ocr, directory / 'initial.png', lambda image: map_year(image, ocr, 2101))
    trace = [{'action': {'id': 'initial'}, 'locations': start}]
    for action in config['actions']:
        observed = settle_action(driver, ocr, directory, action, trace[-1]['locations'])
        trace.append({'action': action, 'locations': observed})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original classic turn case')
    case, = request['cases']
    files = (Path(__file__), CASES, LANDING_RECORD, *(Path(mod.__file__) for mod in (landing, classic, hud, paint)))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in files)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-turn-', dir=args.artifacts))
    print(f'Private original classic turn captures: {directory}', file=sys.stderr, flush=True)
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
