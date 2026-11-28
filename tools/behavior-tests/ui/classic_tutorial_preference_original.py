#!/usr/bin/env python3
"""Verify the classic original Tutorial Messages setting through two first-use guides."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_preferences_gamma_original as prefs
from ui import classic_workshop_locations_original as workshop
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-tutorial-preference.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
CITY_RECORD = HERE / 'observations/smac-gog-classic-city-production-locations.json'
WORKSHOP_RECORD = HERE / 'observations/smac-gog-classic-workshop-locations.json'
TUTORIAL = 'TUTORIAL MESSAGES.'
PREFERENCE_POINTS = {'preferences-open', 'draft-disable', 'preferences-reopen'}
CITY_POINTS = {'city-with-guide', 'city-ready'}
WORKSHOP_POINTS = {'workshop-with-guide', 'workshop-ready'}


def preference(image, ocr, checked):
    result = prefs.preferences(image, ocr, 'basic')
    config, = [row for row in result['rows'] if row['label'] == TUTORIAL]
    if config['checked'] != checked:
        raise VisionError('classic Tutorial Messages checkbox has not settled')
    return result


def click_bounds(prior, name):
    view = prior['view']
    if view == 'basic':
        if name in prior['controls']:
            return prior['controls'][name]['painted_bounds']
        row, = [entry for entry in prior['rows'] if entry['label'] == name]
        return row['checkbox_bounds']
    if view == 'city-tour':
        return prior['guide']['buttons'][name]['plate_bounds']
    if view == 'city':
        return prior['controls'][name]
    item, = [element for element in prior['elements'] if element['id'] == name and element['role'] == 'button']
    return item['bounds']


def dispatch(driver, action, prior):
    if 'key' in action:
        key = action['key']
        if key == 'ctrl+p':
            subprocess.run(['xdotool', 'key', '--clearmodifiers', key], env=driver.env, check=True, timeout=10)
        else:
            workshop.action(driver, key)
        return
    left, top, right, bottom = click_bounds(prior, action['control'])
    x, y = action['click']
    if not left <= x < right or not top <= y < bottom:
        raise ProtocolError('classic Tutorial Messages click misses its measured control')
    driver.click(x, y)


def capture(driver, ocr, case, directory):
    config = case['input']
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    prior_landing, = read_json(LANDING_RECORD)['observations']
    if config['landing_prefix'] != prior_landing['id'] or canonical(prefix) != canonical(prior_landing['output']):
        raise ProtocolError('classic landing differs from the independent original record')
    prior_city, = read_json(CITY_RECORD)['observations']
    prior_workshop, = read_json(WORKSHOP_RECORD)['observations']
    city_states = {point['action']['id']: point['locations'] for point in prior_city['output']['trace']}
    workshop_states = {point['id']: point['locations'] for point in prior_workshop['output']['trace']}
    agreement = {'city-with-guide': city_states['city-tour'], 'city-ready': city_states['city-open'],
                 'workshop-with-guide': {'view': 'workshop-guide', **workshop_states['tour-offer']},
                 'workshop-ready': {'view': 'workshop', **workshop_states['continue-to-workshop']}}
    frame_map = {'view': 'map', **prefix['trace'][-1]['locations']}
    confirmed = any(step['id'] == 'confirm-preferences' for step in config['actions'])
    trace = []
    for action in config['actions']:
        identity = action['id']
        dispatch(driver, action, trace[-1]['locations'] if trace else None)
        if identity in PREFERENCE_POINTS:
            expected = identity == 'preferences-open' or (identity == 'preferences-reopen' and not confirmed)
            read = lambda image: preference(image, ocr, expected)
        elif identity in CITY_POINTS:
            read = lambda image: city.city_view(image, ocr, tour=identity == 'city-with-guide')
        elif identity in WORKSHOP_POINTS:
            guide = identity == 'workshop-with-guide'
            read = lambda image: {'view': 'workshop-guide' if guide else 'workshop',
                                  **workshop.read_workshop(image, ocr, 'tour' if guide else 'workshop')}
        else:
            read = lambda image: {'view': 'map', **landing.read_map(image, ocr, paint, hud)}
        measured = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        if identity in agreement and canonical(measured) != canonical(agreement[identity]):
            raise ProtocolError(f'classic {identity} differs from the independent original view')
        if measured['view'] == 'map' and canonical(measured) != canonical(frame_map):
            raise ProtocolError('classic Tutorial Messages route changed the guarded map HUD')
        trace.append({'action': action, 'locations': measured})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    declared = probe_request(read_json(CASES))['cases']
    if not request['cases'] or any(case not in declared for case in request['cases']):
        raise ProtocolError('expected the declared original classic Tutorial Messages cases')
    modules = (city, classic, hud, landing, paint, prefs, workshop)
    sources = (Path(__file__), CASES, LANDING_RECORD, CITY_RECORD, WORKSHOP_RECORD,
               *(Path(module.__file__) for module in modules))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    metadata = None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix='classic-tutorial-', dir=args.artifacts))
        print(f'Private original classic Tutorial Messages captures: {directory}', file=sys.stderr, flush=True)
        with ExitStack() as close:
            ocr = MenuVision()
            close.callback(ocr.close)
            driver = classic.ClassicDriver(args.assets, args.wine, directory)
            close.callback(driver.close)
            output = capture(driver, ocr, case, directory)
            observed = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest,
                            ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            if metadata is not None and observed != metadata:
                raise ProtocolError('classic Tutorial Messages cases used different runtime metadata')
            metadata = observed
            results.append({'id': case['id'], 'status': 'ok', 'output': output})
    write_response(metadata, results)


if __name__ == '__main__':
    main()
