#!/usr/bin/env python3
"""Observe the original Battle Plans map exchange and the next ordinary round."""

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
from state_trace import ai_hive_battle_plans_contract as contract
from state_trace import ai_hive_joint_attack_original as joint
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import classic_first_turn_warning_original as warning
from ui import map_hud_locations_original as hud, spatial
from ui.vision import VisionError


original, live, hive, pact = joint.original, joint.live, joint.hive, joint.pact


def fingerprint():
    digest = hashlib.sha256(joint.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.AGREEMENT_RECORD,
                 Path(warning.__file__), Path(warning.landing.__file__), Path(hud.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def verified_agreement():
    suite = read_json(joint.contract.CASES)
    case, = suite['cases']
    record = read_json(contract.AGREEMENT_RECORD)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != joint.fingerprint():
        raise ProtocolError('Original Battle Plans require the verified stock third-party agreement')
    expected = validate_observations(record, suite)[case['id']]
    return case['input']['fixture'], expected['checkpoints'], record['reference']['map_sha256']


def before_plans(args, directory, cleanup, baseline):
    fixture, accepted, expected_map = baseline
    driver, vision, identities, _, map_sha256 = joint.prefix.before_pact(args, directory, cleanup)
    if map_sha256 != expected_map:
        raise ProtocolError('Original Battle Plans changed the verified source map')
    for prior in accepted[:-1]:
        phase = prior['id']
        if phase == 'third-party-readback':
            joint.stage_request(driver, fixture)
        for control in joint.contract.INPUTS.get(phase, ()):
            joint.prefix.original_key(driver, control)
        state = joint.observe(driver, vision, identities, directory / f'prefix-{phase}.png', phase)
        if state != prior['state']:
            raise ProtocolError(f'Original Battle Plans stock agreement prefix changed at {phase}')
    return driver, vision, identities, state, map_sha256


def map_paint(image, reader, geometry, native, year):
    paint = joint.paint_phase(image, reader, 'returned-to-map', geometry, native)
    turn = warning.label(image, reader, (833, 574, 977, 591), 'TURN COMPLETE', hud.ORANGE_TEXT)
    calendar = warning.label(image, reader, (784, 726, 900, 741), f'MISSION YEAR {year}',
                             hud.TEAL_TEXT, compact=True)
    paint.update(turn_complete={'bounds': spatial.measure_bounds(image, (780, 569, 1019, 598),
                                                                   lambda pixel: pixel == hud.ORANGE_TEXT),
                                'label': turn},
                 calendar=calendar)
    return paint


def paint_phase(image, reader, phase, geometry, native):
    if phase in contract.MAPS:
        return map_paint(image, reader, geometry, native, contract.MAPS[phase])
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, spec['peer']):
        raise VisionError('Original Battle Plans portrait phase has not settled')
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != wanted:
        raise VisionError('Original Battle Plans native selection has not settled')
    title = joint.prefix.painted_text(image, reader, (414, 110, 615, 131), 'HIVE - NONCOMMITTAL')
    status = joint.prefix.painted_text(image, reader, (340, 620, 424, 636), 'TREATY')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    result = hive.dialog_paint(image, reader, 'hive-greeting')
    choices = joint.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Battle Plans painted highlight differs from native')
    result.update(session='dialog', choices=choices, title=title, status=status, topics=topics)
    return result


def observe(driver, vision, identities, frame, phase):
    is_warning = phase in contract.WARNINGS
    year = contract.MAPS.get(phase, 2101)
    previous, last_error = None, None
    deadline = time.monotonic() + (90 if year == 2102 else 35)
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            with vision.Image.open(frame) as screen:
                image = screen.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original Battle Plans requires its unscaled viewport')
                if year == 2102 and original.base.dismiss_research(driver, vision, image):
                    previous = None
                    continue
                if is_warning:
                    geometry = None
                    paint = warning.warned(image, vision.vision, phase == 'turn-affirmative-selected')
                else:
                    geometry = hive.read_trees(driver)
                    paint = paint_phase(image, vision.vision, phase, geometry, native)
                raw = original.native(driver)
                if raw['turn'] != year - 2100:
                    raise VisionError('Original Battle Plans year has not settled')
        except VisionError as error:
            previous, last_error = None, error
        else:
            world = live.opening.opening_state(driver, raw, identities)
            knowledge, mask = pact.capture_knowledge(driver, world, raw)
            world.update(diplomacy=native, map_knowledge=knowledge, ecology_ownership={'native_mask': mask},
                         plans_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                             'native_geometry': geometry, 'paint': paint})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Battle Plans checkpoint {phase} did not settle: {last_error}')


def capture_case(args, case, directory, baseline):
    with ExitStack() as cleanup:
        driver, vision, identities, startup, map_sha256 = before_plans(args, directory, cleanup, baseline)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'joint-further-business':
                state = dict(startup)
                state['plans_presentation'] = state.pop('attack_presentation')
            else:
                if phase == 'turn-warning':
                    box = points[-1]['state']['plans_presentation']['paint']['turn_complete']['bounds']
                    x, y = contract.TURN_CLICK
                    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
                        raise ProtocolError('Original Battle Plans turn input misses its measured control')
                    driver.click(x, y)
                for control in contract.INPUTS.get(phase, ()):
                    joint.prefix.original_key(driver, control)
                state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['battle_plans'] = contract.normalize(points, case['input']['fixture'], baseline[1][-2]['state'])
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        agreement_record_sha256=hashlib.sha256(contract.AGREEMENT_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive Battle Plans scenario')
    initial = fingerprint()
    baseline = verified_agreement()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request['cases']
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture_case(args, case, directory, baseline)
    if fingerprint() != initial:
        raise ProtocolError('Original Battle Plans recorder changed during execution')
    reference = dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial)
    write_response(reference, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Battle Plans capture failed: {error}', file=sys.stderr)
        raise
