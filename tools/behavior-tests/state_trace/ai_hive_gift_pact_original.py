#!/usr/bin/env python3
"""Record original Hive technology acceptance, Pact, and both map-share directions."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_energy_gift_original as gift
from state_trace import ai_hive_gift_pact_contract as contract
from state_trace import ai_hive_pact_counteroffer_original as prefix
from state_trace import ai_technology_win as technology
from state_trace import first_contact_maps_original as maps
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


hive, live, original = prefix.hive, prefix.live, prefix.original


def fingerprint():
    digest = hashlib.sha256(gift.fingerprint().encode())
    digest.update(maps.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, Path(technology.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def capture_knowledge(driver, world, raw):
    was = {(f"player:{row['owner']}", row['x'], row['y']): row['runtime_id'] for row in raw['bases']}
    if len(was) != len(world['bases']):
        raise ProtocolError('Original Pact could not align the original base slots with the world')
    bases = [dict(row, native_slot=was[row['owner'], row['x'], row['y']]) for row in world['bases']]
    census = maps.capture_map(driver, dict(world, bases=bases))
    groups = {}
    for index, mask in enumerate(census.pop('tile_visibility_masks')):
        if mask:
            groups.setdefault(mask, []).append(index)
    census['nonzero_tile_masks'] = [{'mask': mask, 'indices': groups[mask]} for mask in sorted(groups)]
    memory = original.NativeMemory(driver)
    try:
        return census, memory.read(memory.address(technology.TECH_OWNERS + contract.TECH), 1)[0]
    finally:
        memory.close()


def summary_paint(image, reader, title, status, topics):
    message = spatial.measure_bounds(image, (202, 309, 822, 432), lambda pixel: pixel == (49, 78, 44))
    ok = spatial.measure_bounds(image, (207, 423, 814, 459), spatial.CONTROL_FILL.__contains__)
    if hive.labels.read_label(hive.black_label(image, ok, reader), reader) != 'OK':
        raise VisionError('Original Pact summary has no painted acknowledgment')
    controls = {
        'datalinks': (264, 716, 512, 742),
        'profile': (513, 716, 759, 742),
        'hqinfo': (782, 721, 901, 758),
        'world-map-control': (902, 722, 959, 761),
        'detail-map-control': (960, 721, 1019, 762),
    }
    painted_controls = {}
    for name, region in controls.items():
        colors = hive.lower.MAP_PALETTE if name.endswith('map-control') else spatial.CONTROL_FILL
        painted_controls[name] = spatial.measure_bounds(image, region, colors.__contains__)
    return {'session': 'summary-notice', 'title': title, 'status': status, 'topics': topics,
            'message_frame': message, 'ok': ok, 'choices': [], 'hud_controls': painted_controls}


def topic_paint(image, reader, region, label):
    bounds = spatial.measure_bounds(image, region, prefix.blue)
    cropped = image.crop(bounds)
    mask = reader.Image.new('L', cropped.size, 255)
    mask.putdata([0 if prefix.blue(pixel) else 255 for pixel in cropped.getdata()])
    mask = reader.ImageOps.expand(mask, 8, 255)
    votes = [prefix.compact(reader.text(mask.resize((mask.width * scale, mask.height * scale),
                                                   reader.Image.Resampling.NEAREST)))
             for scale in (3, 4, 5)]
    if sum(prefix.compact(label) in vote for vote in votes) < 2:
        raise VisionError(f'Original Pact topic {label} differs: {votes}')
    return {'label': label, 'bounds': bounds}


def phase_paint(image, reader, phase, geometry, native):
    if phase == 'returned-to-map':
        ui = live.read_ui(image, reader, 'map', native)
        return {'session': ui['stage'], 'choices': [], 'commlink_button': hive.map_paint(image, reader, 'map')['commlink_button']}
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Hive Pact session has not settled')
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != wanted:
        raise VisionError('Original Hive Pact list or selection has not settled')
    title = prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status_box = (340, 620, 424, 636) if spec['status'] == 'TREATY' else (340, 605, 510, 620)
    status = prefix.painted_text(image, reader, status_box, spec['status'])
    is_summary = phase == 'pact-summary-notice'
    left, right = (207, 817) if is_summary else (345, 840)
    topics = [topic_paint(image, reader, (left, y, right, y + 20), label)
              for y, label in spec['topics']]
    if is_summary:
        return summary_paint(image, reader, title, status, topics)
    paint = hive.dialog_paint(image, reader, 'hive-greeting')
    choices = gift.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Hive Pact painted highlight differs from native selection')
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
                if image.size != tuple(contract.hive.SIZE):
                    raise VisionError('Original Hive Pact requires the unscaled viewport')
                paint = phase_paint(image, vision.vision, phase, geometry, native)
        except VisionError as error:
            previous, last_error = None, error
        else:
            raw = original.native(driver)
            world = live.opening.opening_state(driver, raw, identities)
            map_knowledge, tech = capture_knowledge(driver, world, raw)
            world.update(diplomacy=native, map_knowledge=map_knowledge, ecology_ownership={'native_mask': tech},
                         pact_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.hive.SIZE,
                                            'native_geometry': geometry, 'paint': paint})
            if previous == world:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Hive Pact {phase} did not settle: {last_error}')


def capture_case(args, case, directory):
    with ExitStack() as cleanup:
        driver, vision, identities, initial, map_sha256 = prefix.before_pact(args, directory, cleanup)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'initial-known-contact':
                state = initial
            else:
                for control in contract.INPUTS.get(phase, ()):
                    prefix.original_key(driver, control)
                state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['gift_pact'] = contract.normalize(points, case['input']['fixture'])
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        treaty_record_sha256=hashlib.sha256(prefix.contract.ACCEPTANCE_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive gift and Pact scenario')
    accepted = read_json(prefix.contract.ACCEPTANCE_RECORD)
    if accepted['repeat'] != 2 or accepted['reference']['adapter_sha256'] != prefix.acceptance.fingerprint():
        raise ProtocolError('Original Hive Pact requires the verified Treaty acceptance prefix')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request['cases']
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture_case(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Pact recorder changed during execution')
    reference = dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial)
    write_response(reference, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive gift and Pact failed: {error}', file=sys.stderr)
        raise
