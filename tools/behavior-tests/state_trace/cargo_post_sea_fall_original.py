#!/usr/bin/env python3
"""Record a west move attempt after the original sea fall beneath a loaded Transport."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import cargo_post_sea_fall_contract as contract, cargo_sea_fall_original as prior
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


bloom, rising, cargo = prior.bloom, prior.rising, prior.cargo
original = prior.original


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.PREFIX_RECORD, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def capture_prefix(driver, observer, vision, menu, directory, prefix):
    fixture = prefix['input']['fixture']
    lowers = fixture['initial_progress'] == 19
    source = cargo.launch.coastal.prepare_source(driver)
    map_data, _ = cargo.prepare_dock(driver, observer, vision, directory)
    previous = None
    for step in cargo.contract.STEPS[:6]:
        cargo.drive(driver, step, previous)
        previous = cargo.observe(driver, directory / f'{step.action}.png', vision, menu, step)
    launched, initial_tiles = prior.snapshot(driver)
    launched['sea_level_presentation'] = prior.launched_hud(previous)
    frames = {'launch-loaded': (launched, initial_tiles)}

    original.timing.hold_units(driver)
    bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
    frames['hold-loaded'] = prior.snapshot(driver)
    prior.stage(driver, fixture)
    frames['prepared'] = prior.snapshot(driver)
    driver.arm_after_hold(0)
    driver.click(890, 584)
    if lowers:
        notice = rising.frame(driver, vision, directory / 'warning.png', lambda image: prior.falling.warning(image, vision))
        state, tiles = prior.snapshot(driver)
        state['sea_level_presentation'] = notice
        frames['sea-fall-warning'] = state, tiles
        driver.click(510, 430)
    bloom.capture.settled_round(driver, vision, directory, 2103)
    frames['settled-map'] = prior.snapshot(driver)
    driver.click(624, 312)
    paint = rising.frame(driver, vision, directory / 'picked.png', lambda image: prior.picked_hud(image, vision, lowers))
    state, tiles = prior.snapshot(driver)
    state['sea_level_presentation'] = paint
    frames['picked-shore'] = state, tiles
    points = []
    for spec in prefix['input']['checkpoints']:
        state, tiles = frames[spec['id']]
        state['terrain'] = prior.falling.contract.terrain(initial_tiles, tiles)
        points.append({**spec, 'state': state})
    return points, initial_tiles, source, hashlib.sha256(map_data).hexdigest()


def measure_after(image, vision, lowers):
    if not lowers:
        return prior.picked_hud(image, vision, False)
    for bounds in contract.UNIT_HUD_REGIONS.values():
        if bloom.GREEN in set(image.crop(bounds).getdata()):
            raise VisionError('Original Scout unit glyphs have not cleared from the empty shore HUD')
    glyph = bloom.glyph
    elements = {
        'mission-year': glyph(image, vision, 'MISSION YEAR 2103', (784, 726, 900, 741), bloom.TEAL),
        'coordinates': glyph(image, vision, '(21,67)', (185, 676, 236, 697), bloom.GREEN, compact=True),
    }
    for name, label, region, color in prior.contract.HUD[True]:
        if name != 'scout-order':
            elements[name] = glyph(image, vision, label, region, color)
    return dict(rising.viewport(elements),
                empty_unit_glyph_regions={name: list(bounds) for name, bounds in contract.UNIT_HUD_REGIONS.items()})


def observe_after(driver, vision, image, lowers):
    paint = measure_after(image, vision, lowers)
    state, tiles = prior.snapshot(driver)
    actors = state['cargo_native']['actors']
    destination = prior.contract.CITY if lowers else prior.contract.SHORE
    if not actors or state['turn'] != 3 or actors[0]['tile'] != destination:
        raise VisionError('Original post-fall keypad command has not settled in its expected map state')
    state['sea_level_presentation'] = paint
    return state, tiles


def capture_case(args, case, prefix, expected_prefix, directory):
    fixture = case['input']['fixture']
    lowers = fixture['initial_progress'] == 19
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    menu = cargo.menus.glyphs.IngameMenuVision()
    driver = None
    try:
        driver = prior.CargoFallDriver(args.assets, args.wine, directory)
        prefix_points, initial_tiles, source, map_digest = capture_prefix(driver, observer, vision, menu, directory, prefix)
        original.base.raw_key(driver, fixture['command'])
        state, tiles = rising.frame(driver, vision, directory / 'after-west.png',
                                    lambda image: observe_after(driver, vision, image, lowers))
        state['terrain'] = prior.falling.contract.terrain(initial_tiles, tiles)
        events = driver.finish()
        before = prefix_points[-1]['state']
        before['cargo_sea_fall_trace'] = prior.contract.normalize(prefix_points, prefix['input']['fixture'], events)
        (directory / 'prefix.json').write_text(json.dumps({'checkpoints': prefix_points}, indent=2) + '\n')
        if {'checkpoints': prefix_points} != expected_prefix:
            raise ProtocolError('Original post-fall move did not reproduce the frozen loaded-Transport prefix')
        points = [{**spec, 'state': sample} for spec, sample in
                  zip(case['input']['checkpoints'], (before, state), strict=True)]
        state['cargo_post_sea_fall_trace'] = contract.normalize(points, fixture)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_digest, gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prefix_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        return metadata, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
        menu.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original post-sea-fall move route')
    initial = fingerprint()
    prefix_cases = read_json(prior.contract.CASES)
    previous = read_json(contract.PREFIX_RECORD)
    if previous['repeat'] != 2 or previous['reference']['adapter_sha256'] != prior.fingerprint():
        raise ProtocolError('Original post-fall move needs the exact frozen sea-fall prefix')
    outputs = validate_observations(previous, prefix_cases)
    cases_by_id = {case['id']: case for case in prefix_cases['cases']}
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        prefix_id = case['input']['fixture']['prefix_case']
        folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, cases_by_id[prefix_id], outputs[prefix_id], folder)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original post-fall move pair changed its runtime or fixture map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    if fingerprint() != initial:
        raise ProtocolError('Original post-fall move recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original post-fall move failed: {error}', file=sys.stderr)
        raise
