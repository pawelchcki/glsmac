#!/usr/bin/env python3
"""Record both original replies to the Treaty proposed during Yang's incoming call."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import first_contact_maps_original as maps
from state_trace import first_contact_treaty_reply_contract as contract
from state_trace import ai_hive_gift_pact_original as pact
from state_trace import ai_hive_joint_attack_original as joint
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


first, original, active = maps.FIRST, maps.ORIGINAL, maps.active
hive, live = first.hud, first.live


def fingerprint():
    digest = hashlib.sha256((maps.fingerprint() + joint.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.MAP_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_records():
    active_suite = read_json(active.CASES)
    active_case, = active_suite['cases']
    active_record = read_json(maps.BASELINE)
    map_suite, map_record = read_json(maps.CASES), read_json(contract.MAP_RECORD)
    for record, recorder in ((active_record, active), (map_record, maps)):
        if record['repeat'] != 2 or record['reference']['adapter_sha256'] != recorder.fingerprint():
            raise ProtocolError('Original incoming Treaty requires both verified first-contact prefixes')
    prior_active = validate_observations(active_record, active_suite)[active_case['id']]['checkpoints']
    prior_map = validate_observations(map_record, map_suite)[contract.MAP_ACCEPTANCE]['checkpoints']
    return active_case, prior_active, prior_map


def before_treaty(args, directory, cleanup, source):
    offer_case, prior_active, prior_map = source
    fixture = offer_case['input']['fixture']
    observer = original.base.FactionVision()
    cleanup.callback(observer.vision.close)
    vision = original.transport.base.ContextVision()
    cleanup.callback(vision.vision.close)
    driver = maps.MapExchangeDriver(args.assets, args.wine, directory)
    cleanup.callback(driver.close)
    game_maps = driver.work / 'game/maps'
    for entry in game_maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    map_data = original.base.arid_map()
    (game_maps / 'PLANET.MP').write_bytes(map_data)
    raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
    for index, (action, expected) in enumerate(zip(offer_case['input']['actions'], prior_active, strict=True)):
        if action['kind'] == 'stage-foreign-placement':
            first.stage_hidden_scout(driver, raw, fixture)
        control = action['args']
        if 'key' in control:
            original.base.raw_key(driver, control['key'])
        read = first.observe if index < 3 else active.active_phase
        state = read(driver, vision, directory / f"prefix-{action['id']}.png", action, fixture)
        baseline = {key: value for key, value in expected['state'].items() if key != 'first_contact_trace'}
        if state != baseline:
            raise ProtocolError(f"Original incoming Treaty changed the known first-call prefix at {action['id']}")
    if maps.add_census(driver, state) != prior_map[0]['state']:
        raise ProtocolError('Original incoming Treaty changed the prior map offer')
    driver.arm_after_hold(0)
    original.base.raw_key(driver, 'Down')
    choice = {'id': 'select-map-exchange', 'args': {'view': 'map-offer', 'selection': 1}}
    selected = active.active_phase(driver, vision, directory / 'prefix-map-selection.png', choice, fixture)
    if maps.add_census(driver, selected) != prior_map[1]['state']:
        raise ProtocolError('Original incoming Treaty changed the prior map selection')
    original.base.raw_key(driver, 'Return')
    offered = maps.post_reply(driver, vision, directory / 'prefix-ai-treaty-offer.png', fixture)
    if offered != {key: value for key, value in prior_map[2]['state'].items() if key != 'map_exchange'}:
        raise ProtocolError('Original incoming Treaty changed the verified offered state')
    return driver, vision, fixture, hashlib.sha256(map_data).hexdigest()


def painted_status(image, reader, expected):
    region = (340, 620, 424, 636)
    if expected != 'NONE':
        return pact.prefix.painted_text(image, reader, region, expected)
    bounds = spatial.measure_bounds(image, region, pact.prefix.blue)
    source = image.crop(bounds)
    mask = reader.Image.new('L', source.size, 255)
    mask.putdata([0 if pact.prefix.blue(pixel) else 255 for pixel in source.getdata()])
    mask = reader.ImageOps.expand(mask, 8, 255)
    votes = [reader.text(mask.resize((mask.width * scale, mask.height * scale),
                                     reader.Image.Resampling.LANCZOS)) for scale in (2, 3, 4)]
    if votes.count(expected) < 2:
        raise VisionError(f'Original incoming Treaty HUD reads {votes}')
    return {'label': expected, 'bounds': bounds}


def commerce_paint(image, reader, title, status, geometry):
    if geometry['native_list'] is not None:
        raise VisionError('Original incoming Treaty Commerce notice still has a portrait list')
    notice = pact.topic_paint(image, reader, (207, 303, 459, 322), 'TREATY WITH THE HIVE')
    topic = pact.prefix.painted_text(image, reader, (608, 303, 678, 322), 'COMMERCE')
    body = spatial.measure_bounds(image, (202, 297, 822, 450), lambda pixel: pixel == (49, 78, 44))
    ok = spatial.measure_bounds(image, (207, 451, 814, 477), spatial.CONTROL_FILL.__contains__)
    if hive.labels.read_label(hive.black_label(image, ok, reader), reader) != 'OK':
        raise VisionError('Original incoming Treaty Commerce notice has no measured OK')
    return {'view': 'commerce-notice', 'title': title, 'status': status, 'topics': [notice, topic],
            'message_frame': body, 'ok': ok, 'choices': []}


def paint_phase(image, reader, geometry, native, phase, branch):
    if phase == 'returned-to-map':
        live.read_ui(image, reader, 'map', native)
        return dict(hive.map_paint(image, reader, 'map'), view='map')
    if phase == 'commlink-open':
        measured = live.read_ui(image, reader, 'commlink', native)
        status = pact.prefix.painted_text(image, reader, (971, 359, 1021, 384),
                                         contract.COMMLINK_STATUS[branch])
        return dict(hive.map_paint(image, reader, 'commlink-open'), view='commlink',
                    peer=measured['contact'], relationship=status)
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original incoming Treaty portrait session is not active')
    title = pact.prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status = painted_status(image, reader, spec['status'])
    if phase == 'commerce-notice':
        return commerce_paint(image, reader, title, status, geometry)
    choices = joint.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original incoming Treaty painted highlight differs from its choice')
    wanted = {'count': len(choices), 'selected': spec['selected']} if choices else None
    if geometry['native_list'] != wanted:
        raise VisionError('Original incoming Treaty list does not match its painted selection')
    result = hive.dialog_paint(image, reader, 'hive-greeting')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    result.update(view='dialog', title=title, status=status, choices=choices, topics=topics)
    return result


def observe(driver, vision, fixture, frame, phase, branch):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            with vision.Image.open(frame) as screen:
                image = screen.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original incoming Treaty requires the unscaled viewport')
                geometry = hive.read_trees(driver)
                render = paint_phase(image, vision.vision, geometry, native, phase, branch)
                raw = original.native(driver)
                world = first.stock.colony_state(driver, raw)
                contact = first.native_locations(driver, world, fixture)
                if contact['commlink_window']['visible'] != (phase == 'commlink-open'):
                    raise VisionError('Original incoming Treaty Commlink visibility has not settled')
        except VisionError as error:
            previous, last_error = None, error
        else:
            world.update(diplomacy=native, contact_locations=contact, map_knowledge=maps.capture_map(driver, world),
                         incoming_treaty_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                       'native_geometry': geometry, 'paint': render})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original incoming Treaty checkpoint {phase} did not settle: {last_error}')


def capture_case(args, case, directory, source):
    branch = case['input']['fixture']['reply']
    with ExitStack() as cleanup:
        driver, vision, contact_fixture, map_sha256 = before_treaty(args, directory, cleanup, source)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'commlink-open':
                x, y = contract.COMMLINK_CLICK
                box = points[-1]['state']['incoming_treaty_presentation']['paint']['commlink_button']
                if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
                    raise ProtocolError('Original incoming Treaty Commlink click missed the measured original button')
                driver.click(x, y)
            for control in contract.INPUTS.get(phase, ()):
                original.base.raw_key(driver, control)
            state = observe(driver, vision, contact_fixture, directory / f'{phase}.png', phase, branch)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        events = driver.finish()
        prior = source[-1][-1]['state']
        if events != prior['map_exchange']['events']:
            raise ProtocolError('Original incoming Treaty altered the verified map-exchange hardware history')
        points[-1]['state']['incoming_treaty_reply'] = contract.normalize(points, case['input']['fixture'], prior)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        accepted_map_record_sha256=hashlib.sha256(contract.MAP_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original incoming Treaty reply alternatives')
    initial = fingerprint()
    source = source_records()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory, source)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original incoming Treaty replies changed runtime or world source')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original incoming Treaty recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original incoming Treaty capture failed: {error}', file=sys.stderr)
        raise
