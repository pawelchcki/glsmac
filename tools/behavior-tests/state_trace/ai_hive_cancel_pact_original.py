#!/usr/bin/env python3
"""Record the original Hive Pact cancellation prompt and each answer."""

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
from state_trace import ai_hive_cancel_pact_contract as contract
from state_trace import ai_hive_energy_gift_original as gift
from state_trace import ai_hive_gift_pact_original as pact
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


hive, live, original, prefix = pact.hive, pact.live, pact.original, pact.prefix


def fingerprint():
    digest = hashlib.sha256(pact.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PACT_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def verified_prefix():
    suite = read_json(pact.contract.CASES)
    record = read_json(contract.PACT_RECORD)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != pact.fingerprint():
        raise ProtocolError('Original Hive Pact cancellation requires the verified Pact and map-share route')
    original_case, = validate_observations(record, suite).values()
    return original_case['checkpoints'][:-1], record['reference']['map_sha256']


def before_cancellation(args, directory, cleanup, baseline):
    driver, vision, identities, initial, map_sha256 = prefix.before_pact(args, directory, cleanup)
    if map_sha256 != baseline[1]:
        raise ProtocolError('Original Hive Pact cancellation changed the frozen source map')
    for checkpoint in baseline[0]:
        phase = checkpoint['id']
        if phase == 'initial-known-contact':
            state = initial
        else:
            for control in pact.contract.INPUTS.get(phase, ()):
                prefix.original_key(driver, control)
            state = pact.observe(driver, vision, identities, directory / f'prefix-{phase}.png', phase)
        if state != checkpoint['state']:
            raise ProtocolError(f'Original Hive Pact cancellation changed the frozen Pact prefix at {phase}')
    return driver, vision, identities, state, map_sha256


def operations_paint(image, reader):
    frames = {'top-frame-stroke': hive.line_span(image)}
    for name, region in (('header-frame', (200, 107, 823, 134)), ('message-frame', (202, 135, 822, 191))):
        frames[name] = spatial.measure_bounds(image, region, lambda pixel: pixel == (49, 78, 44))
    ok = spatial.measure_bounds(image, (207, 501, 814, 528), spatial.CONTROL_FILL.__contains__)
    if hive.labels.read_label(hive.black_label(image, ok, reader), reader) != 'OK':
        raise VisionError('Original Pact cancellation operations notice has no painted acknowledgment')
    # The original lower HUD stays the same across this notice. Its paint is measured independently.
    controls = {}
    for name, bounds in (
        ('datalinks', (264, 716, 512, 742)),
        ('profile', (513, 716, 759, 742)),
        ('hqinfo', (782, 721, 901, 758)),
        ('world-map-control', (902, 722, 959, 761)),
        ('detail-map-control', (960, 721, 1019, 762)),
    ):
        colors = hive.lower.MAP_PALETTE if name.endswith('map-control') else spatial.CONTROL_FILL
        controls[name] = spatial.measure_bounds(image, bounds, colors.__contains__)
    return {'frames': frames, 'ok': ok, 'hud_controls': controls}


def paint_phase(image, reader, phase, geometry, native):
    if phase == 'returned-to-map':
        return pact.phase_paint(image, reader, phase, geometry, native)
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Hive Pact cancellation session has not settled')
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != wanted:
        raise VisionError('Original Hive Pact cancellation list or native focus has not settled')
    title = prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status = prefix.painted_text(image, reader, spec['status_box'], spec['status'])
    is_notice = phase == 'operations-notice'
    left, right = (207, 817) if is_notice else (345, 840)
    topics = [pact.topic_paint(image, reader, (left, top, right, top + 20), label) for top, label in spec['topics']]
    paint = operations_paint(image, reader) if is_notice else hive.dialog_paint(image, reader, 'hive-greeting')
    choices = gift.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Hive Pact cancellation painted highlight differs from native')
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
                if image.size != tuple(pact.contract.hive.SIZE):
                    raise VisionError('Original Hive Pact cancellation requires the unscaled viewport')
                paint = paint_phase(image, vision.vision, phase, geometry, native)
        except VisionError as error:
            previous, last_error = None, error
        else:
            raw = original.native(driver)
            world = live.opening.opening_state(driver, raw, identities)
            map_knowledge, tech = pact.capture_knowledge(driver, world, raw)
            world.update(diplomacy=native, map_knowledge=map_knowledge, ecology_ownership={'native_mask': tech},
                         pact_presentation={'space': spatial.VIEWPORT_SPACE, 'size': pact.contract.hive.SIZE,
                                            'native_geometry': geometry, 'paint': paint})
            if previous == world:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Hive Pact cancellation {phase} did not settle: {last_error}')


def capture_case(args, case, directory, baseline):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        driver, vision, identities, initial, map_sha256 = before_cancellation(args, directory, cleanup, baseline)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'pact-further-business':
                state = initial
            else:
                for control in contract.INPUTS[phase]:
                    prefix.original_key(driver, control)
                state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['cancel_pact'] = contract.normalize(points, fixture)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        pact_record_sha256=hashlib.sha256(contract.PACT_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive Pact cancellation scenario')
    initial = fingerprint()
    baseline = verified_prefix()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory, baseline)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Hive Pact cancellation alternatives changed executable or original map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Pact cancellation recorder changed during execution')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Pact cancellation failed: {error}', file=sys.stderr)
        raise
