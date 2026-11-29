#!/usr/bin/env python3
"""Record the original outcomes of a 25-credit expense request during Yang's incoming call."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_gift_pact_original as pact
from state_trace import ai_hive_joint_attack_original as joint
from state_trace import first_contact_tech_expenses_contract as contract
from state_trace import first_contact_tech_for_truce_original as contact
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


first, original, active, hive, live = contact.first, contact.original, contact.active, contact.hive, contact.live


def fingerprint():
    digest = hashlib.sha256(contact.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def before_expenses(args, directory, cleanup, source):
    driver, vision, fixture, _, map_sha256 = contact.before_demand(args, directory, cleanup, source, [])
    source_case, baseline = source
    for index in (3, 4):
        action = source_case['input']['actions'][index]
        original.base.raw_key(driver, action['args']['key'])
        state = active.active_phase(driver, vision, directory / f"prefix-{action['id']}.png", action, fixture)
        if state != baseline[index]['state']:
            raise ProtocolError(f"Original expenses changed the verified initial barter at {action['id']}")
    return driver, vision, fixture, map_sha256


def paint_phase(image, reader, geometry, native, phase):
    if phase == 'returned-to-map':
        live.read_ui(image, reader, 'map', native)
        return dict(hive.map_paint(image, reader, 'map'), view='map')
    if phase == 'commlink-open':
        measured = live.read_ui(image, reader, 'commlink', native)
        status = contact.painted_status(image, reader, (966, 359, 1023, 384), 'TRUCE')
        return dict(hive.map_paint(image, reader, 'commlink-open'), view='commlink',
                    peer=measured['contact'], relationship=status)
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original expenses portrait session is not active')
    spec = contract.PRESENTATION[phase]
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != expected:
        raise VisionError('Original expenses native list or selection has not settled')
    title = pact.prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status = contact.painted_status(image, reader, (340, 620, 424, 636), spec['status'])
    choices = joint.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([spec['selected']] if choices else []):
        raise VisionError('Original expenses highlight differs from the native selection')
    paint = hive.dialog_paint(image, reader, 'hive-greeting')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    return dict(paint, title=title, status=status, choices=choices, topics=topics)


def observe(driver, vision, fixture, frame, phase):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            with vision.Image.open(frame) as screen:
                image = screen.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original expenses requires the unscaled viewport')
                geometry = hive.read_trees(driver)
                paint = paint_phase(image, vision.vision, geometry, native, phase)
            world = first.stock.colony_state(driver, original.native(driver))
            location = first.native_locations(driver, world, fixture)
            knowledge, owners = contact.capture_knowledge(driver, world)
        except VisionError as error:
            previous, last_error = None, error
        else:
            world.update(diplomacy=native, contact_locations=location, map_knowledge=knowledge,
                         tech_expenses={'technology_id': contract.TECH, 'ownership_mask': owners},
                         expenses_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                'native_geometry': geometry, 'paint': paint})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original expenses checkpoint {phase} did not settle: {last_error}')


def capture_case(args, case, directory, source):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        driver, vision, location_fixture, map_sha256 = before_expenses(args, directory, cleanup, source)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'commlink-open':
                x, y = contract.COMMLINK_CLICK
                box = points[-1]['state']['expenses_presentation']['paint']['commlink_button']
                if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
                    raise ProtocolError('Original expenses Commlink click missed the painted button')
                driver.click(x, y)
            for control in contract.INPUTS.get(phase, ()):
                original.base.raw_key(driver, control)
            state = observe(driver, vision, location_fixture, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['tech_expenses']['events'] = driver.finish()
        points[-1]['state']['tech_expenses']['outcome'] = contract.normalize(points, fixture, source[1][4]['state'])
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        active_call_record_sha256=hashlib.sha256(contact.contract.PREFIX_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original expenses alternatives')
    initial = fingerprint()
    source = contact.source_record()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory, source)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original expenses changed runtime or world source')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original expenses recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original expenses capture failed: {error}', file=sys.stderr)
        raise
