#!/usr/bin/env python3
"""Observe a real original Hive energy gift after the verified Treaty prefix."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_energy_gift_contract as contract
from state_trace import ai_hive_pact_counteroffer_original as prefix
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import text
from ui.vision import VisionError


hive, live, original = prefix.hive, prefix.live, prefix.original


def fingerprint():
    digest = hashlib.sha256(prefix.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.ACCEPTANCE_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def fund_gift(driver, grant):
    memory = original.NativeMemory(driver)
    try:
        address = live.FACTION_ENERGY + live.FACTION_STRIDE
        if memory.image_word(address, signed=True) != grant['before']:
            raise ProtocolError('Original Hive gift treasury fixture did not start at the declared balance')
        with open(memory.file.name, 'r+b', buffering=0) as process:
            if os.pwrite(process.fileno(), struct.pack('<i', grant['after']), memory.address(address)) != 4:
                raise ProtocolError('Original Hive gift treasury fixture write was incomplete')
        if memory.image_word(address, signed=True) != grant['after']:
            raise ProtocolError('Original Hive gift treasury fixture failed direct readback')
    finally:
        memory.close()


def paint_choices(image, reader, choices):
    rows = []
    for index, (identity, label) in enumerate(choices):
        y = 305 + index * 22
        bounds = spatial.measure_bounds(image, (207, y - 1, 812, y + 21), spatial.CONTROL_FILL.__contains__)
        left, top, right, bottom = bounds
        region = (left + 2, top + 2, right - 2, bottom - 2)
        observed = text(image, region, (0, 0, 0), reader)
        if label.isdigit():
            matches = observed.strip() == label
        else:
            matches = prefix.compact(label) in prefix.compact(observed)
        if not matches:
            raise VisionError(f'Original Hive gift choice {identity} reads {observed}')
        rows.append({'id': identity, 'index': index, 'bounds': bounds, 'label': label,
                     'glyph_bounds': spatial.measure_bounds(image, region, lambda pixel: pixel == (0, 0, 0)),
                     'highlighted': image.getpixel((right - 8, top + 6)) in hive.SELECTION_FACE})
    return rows


def phase_paint(image, reader, phase, geometry, native):
    if phase == 'returned-to-map':
        ui = live.read_ui(image, reader, 'map', native)
        return {'session': ui['stage'], 'choices': [], 'commlink_button': hive.map_paint(image, reader, 'map')['commlink_button']}
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Hive gift portrait modal is not ready')
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != expected:
        raise VisionError('Original Hive gift native choice focus has not settled')
    title = prefix.painted_text(image, reader, (420, 111, 607, 129), spec['title'])
    topics = [prefix.painted_text(image, reader, (345, y, 815, y + 20), label, fragment=True)
              for y, label in spec['topics']]
    status = prefix.painted_text(image, reader, (340, 620, 424, 636), 'TREATY')
    paint = hive.dialog_paint(image, reader, 'hive-greeting')
    choices = paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Hive gift painted highlight differs from native selection')
    paint.update(session='dialog', title=title, topics=topics, status=status, choices=choices)
    return paint


def observe(driver, vision, identities, frame, phase):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            geometry = hive.read_trees(driver)
            with vision.Image.open(frame) as capture:
                image = capture.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original Hive gift requires the unscaled viewport')
                paint = phase_paint(image, vision.vision, phase, geometry, native)
        except VisionError as error:
            previous, last_error = None, error
        else:
            world = live.opening.opening_state(driver, original.native(driver), identities)
            world.update(diplomacy=native, gift_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                             'native_geometry': geometry, 'paint': paint})
            if previous == world:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Hive gift {phase} did not settle: {last_error}')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        driver, vision, identities, initial, map_sha256 = prefix.before_pact(args, directory, cleanup)
        initial['gift_presentation'] = initial.pop('pact_presentation')
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'initial-known-contact':
                state = initial
            else:
                if phase == 'gift-funds-readback':
                    fund_gift(driver, fixture['gaian_treasury_fixture'])
                for control in contract.INPUTS.get(phase, ()):
                    prefix.original_key(driver, control)
                state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['energy_gift'] = contract.normalize(points, fixture)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        treaty_record_sha256=hashlib.sha256(contract.ACCEPTANCE_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive energy gift scenario')
    accepted = read_json(contract.ACCEPTANCE_RECORD)
    if accepted['repeat'] != 2 or accepted['reference']['adapter_sha256'] != prefix.acceptance.fingerprint():
        raise ProtocolError('Original Hive energy gift needs the verified Treaty acceptance prefix')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request['cases']
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture_case(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive energy gift recorder changed during execution')
    reference = dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial)
    write_response(reference, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive energy gift capture failed: {error}', file=sys.stderr)
        raise
