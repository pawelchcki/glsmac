#!/usr/bin/env python3
"""Observe the original Hive treaty acceptance after a matched refusal prefix."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import validate_observations
from protocol import ProtocolError, load_request, write_response
from ui import hive_diplomacy_locations_original as refusal
from ui import hive_treaty_acceptance_contract as contract, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/hive-treaty-acceptance.json'
CONTRACT = DIRECTORY / 'hive-treaty-acceptance.md'
REFUSAL_RECORD = DIRECTORY / 'observations/smacx-gog-2.0-hive-diplomacy-locations.json'
LIVE = refusal.live
ORIGINAL = refusal.ORIGINAL


def fingerprint():
    digest = hashlib.sha256(refusal.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), CASES, CONTRACT, REFUSAL_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_records(case):
    source = LIVE.read_json(LIVE.CASES)
    identity = case['input']['shared_reference_case']
    scenario = next(row['input'] for row in source['cases'] if row['id'] == identity)
    states = validate_observations(LIVE.read_json(refusal.BASELINE), source)[identity]
    geometry, = validate_observations(LIVE.read_json(REFUSAL_RECORD), LIVE.read_json(refusal.CASES)).values()
    return scenario, {point['id']: point['state'] for point in states['checkpoints']}, {
        point['id']: point for point in geometry['trace']}


def status_paint(image, ocr):
    region = (340, 620, 424, 636)
    status = LIVE.text(image, ocr, region)
    if status != 'TREATY':
        raise VisionError('Original Hive Treaty status has not settled')
    return {'text': status, 'bounds': spatial.measure_bounds(
        image, region, lambda pixel: pixel[2] > 80 and pixel[2] > pixel[0] + 20)}


def commerce_paint(image, ocr, geometry):
    notice = LIVE.text(image, ocr, (207, 303, 459, 322))
    topic = LIVE.text(image, ocr, (608, 303, 678, 322))
    if 'TREATY WITH THE HIVE' not in notice or topic != 'COMMERCE' or geometry['native_list'] is not None:
        raise VisionError('Original Hive Commerce notice has not settled')
    body = spatial.measure_bounds(image, (202, 297, 822, 450), lambda pixel: pixel == (49, 78, 44))
    ok = spatial.measure_bounds(image, (207, 451, 814, 477), spatial.CONTROL_FILL.__contains__)
    if refusal.labels.read_label(refusal.black_label(image, ok, ocr), ocr) != 'OK':
        raise VisionError('Original Hive Commerce notice has no rendered acknowledgment')
    return {'stage': 'commerce-notice', 'choices': 0, 'selected': None, 'status': 'TREATY'}, {
        'message_frame': body, 'ok': ok, 'choices': [], 'status': status_paint(image, ocr)}


def treaty_paint(image, ocr, stage, diplomacy, geometry):
    if stage == 'returned-to-map':
        ui = LIVE.read_ui(image, ocr, 'map', diplomacy)
        return ui, refusal.map_paint(image, ocr, stage)
    if (diplomacy['session'], diplomacy['modal'], diplomacy['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Hive acceptance modal has not settled')
    if stage == 'commerce-notice':
        return commerce_paint(image, ocr, geometry)
    acknowledgment = stage == 'treaty-acknowledgment'
    heading = LIVE.text(image, ocr, (420, 111, 607, 129))
    if heading != ('SOCIAL EXPERIMENTS' if acknowledgment else 'HIVE - NONCOMMITTAL'):
        raise VisionError('Original Hive acceptance heading has not settled')
    if not acknowledgment and 'FURTHER BUSINESS' not in LIVE.text(image, ocr, (345, 138, 815, 158)):
        raise VisionError('Original Hive further-business message has not settled')
    count, selected = LIVE.choice_state(image)
    if (count, selected) != ((0, None) if acknowledgment else (3, 0)):
        raise VisionError('Original Hive acceptance choice list has not settled')
    if geometry['native_list'] != ({'count': count, 'selected': selected} if count else None):
        raise VisionError('Original Hive acceptance native and painted selections differ')
    paint = refusal.dialog_paint(image, ocr, 'hive-greeting' if acknowledgment else 'truce-further-business')
    paint['status'] = status_paint(image, ocr)
    return {'stage': stage, 'heading': heading, 'choices': count, 'selected': selected, 'status': 'TREATY'}, paint


def observe(driver, vision, identities, frame, name):
    deadline = time.monotonic() + 35
    previous, last_error = None, None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            geometry = refusal.read_trees(driver)
            with vision.Image.open(frame) as image:
                ui, paint = treaty_paint(image.convert('RGB'), vision.vision, name, diplomacy, geometry)
        except VisionError as error:
            previous, last_error = None, error
            time.sleep(.3)
            continue
        state = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
        state.update(diplomacy=diplomacy, diplomacy_ui=ui)
        point = {'id': name, 'state': state, 'native_geometry': geometry, 'paint': paint}
        if point == previous:
            return point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f'Original Hive acceptance checkpoint did not settle at {name}: {last_error}')


def advance(driver, action, point):
    if action in ('acknowledge-treaty', 'acknowledge-commerce'):
        left, top, right, bottom = point['paint']['ok']
        driver.click((left + right) // 2, (top + bottom) // 2)
    else:
        expected = 'accept-treaty' if action == 'accept-treaty' else 'end-call'
        selected = [row['id'] for row in point['paint']['choices'] if row['highlighted']]
        if selected != [expected]:
            raise ProtocolError('Original Hive acceptance input is outside its verified selected choice')
        ORIGINAL.base.raw_key(driver, 'Return')


def capture(case, args, directory):
    scenario, reference_states, reference_geometry = source_records(case)
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == '.mp':
                candidate.unlink()
        map_data = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        fixture = scenario['fixture']
        world = ORIGINAL.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        identities = ORIGINAL.Identity(world)
        LIVE.stage_contact(driver, fixture['contact'])
        prefix = []
        for action in scenario['actions'][:len(contract.PREFIX)]:
            name = action['id']
            point = refusal.point_for(driver, vision, identities, directory, action, reference_states[name])
            if point != reference_geometry[name]:
                raise ProtocolError(f'Original Hive acceptance geometry differs from the refusal prefix at {name}')
            prefix.append({'id': name, 'state_sha256': point['state_sha256'], 'geometry_sha256': contract.digest(point)})
        offer = point
        trace = []
        actions = zip(case['input']['actions'], contract.STEPS, strict=True)
        for action, name in actions:
            advance(driver, action, point)
            point = observe(driver, vision, identities, directory / f'{name}.png', name)
            trace.append(point)
            (directory / 'acceptance-progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'shared_prefix': prefix, 'offer': offer, 'trace': trace}
        contract.validate_output(output, reference_states, reference_geometry)
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    refusal_state_sha256=hashlib.sha256(refusal.BASELINE.read_bytes()).hexdigest(),
                    refusal_geometry_sha256=hashlib.sha256(REFUSAL_RECORD.read_bytes()).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Hive acceptance input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='hive-treaty-acceptance-', dir=args.artifacts))
    print(f'Original Hive treaty acceptance artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive acceptance recorder changed during execution')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Hive treaty acceptance and complete faction state through return to map.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive treaty acceptance failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
