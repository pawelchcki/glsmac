#!/usr/bin/env python3
"""Trace original Yang's unsolicited sale of the University commlink frequency."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_hive_joint_attack_original as joint
from state_trace import ai_hive_pact_counteroffer_original as portrait
from state_trace import first_contact_frequency_contract as contract
from state_trace import first_contact_maps_original as maps
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import text as painted_label
from ui.vision import VisionError


first = maps.FIRST
original = maps.ORIGINAL
active = maps.active


def fingerprint():
    digest = hashlib.sha256(maps.fingerprint().encode())
    digest.update(joint.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def stage_contact(driver, pairs):
    expected = deepcopy(first.live.native_diplomacy(driver))
    first.live.stage_contact(driver, pairs)
    for pair in pairs:
        expected['relationships'][f"player:{pair['from']}"]['status'][pair['to']] = pair['initial_status']
    if first.live.native_diplomacy(driver) != expected:
        raise ProtocolError('Original frequency fixture changed an unrelated diplomacy field')


def tile_digest(driver, world):
    census = maps.capture_map(driver, world)
    mask = census.pop('tile_visibility_masks')
    census['tile_visibility_sha256'] = hashlib.sha256(canonical(mask).encode()).hexdigest()
    return census


def acquire_world(driver, raw, fixture, native):
    world = first.stock.colony_state(driver, raw)
    world.update(diplomacy=native, contact_locations=first.native_locations(driver, world, fixture))
    return world


def topic(image, reader, label, rows):
    for top in rows:
        try:
            return portrait.painted_text(image, reader, (345, top, 850, top + 19), label, fragment=True)
        except VisionError:
            continue
    raise VisionError(f'Original frequency route did not paint {label}')


def map_paint(image, reader, phase, fixture, native):
    opened = phase == 'commlink-open'
    first.live.read_ui(image, reader, 'commlink' if opened else 'map', native)
    view = first.hud.map_paint(image, reader, phase if opened else 'map')
    if opened:
        blue = (0, 97, 235)
        pale = (216, 224, 235)
        area = (883, 382, 962, 402)
        contacts = []
        rows = [('1. YANG', (883, 359, 962, 381), blue)]
        if fixture['reply'] == 'accept':
            rows.append(('2. ZAKHAROV', area, pale))
        elif pale in image.crop(area).getdata():
            raise VisionError('Original refusal unexpectedly painted a second Commlink contact')
        for name, box, color in rows:
            if painted_label(image, box, color, reader) != name:
                raise VisionError(f'Original Commlink entry {name} is unreadable')
            contacts.append(dict(label=name, bounds=spatial.measure_bounds(image, box, {color}.__contains__)))
        status = portrait.painted_text(image, reader, (970, 359, 1023, 381), 'TRUCE')
        view.update(contacts=contacts, hive_status=status)
    return view


def paint(image, reader, phase, geometry, native, fixture):
    if phase in ('returned-to-map', 'commlink-open'):
        return map_paint(image, reader, phase, fixture, native)
    if (native['modal'], native['session'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original incoming Hive portrait is not open')
    choices, selection, topic_specs = contract.PRESENTATION[phase]
    expected_list = {'count': len(choices), 'selected': selection} if choices else None
    if geometry['native_list'] != expected_list or first.live.choice_state(image) != (len(choices), selection):
        raise VisionError('Original frequency route native and painted choices have not settled')
    painted = first.hud.dialog_paint(image, reader, 'hive-greeting')
    painted.update(view='dialog',
                   heading=portrait.painted_text(image, reader, (420, 111, 607, 129), 'HIVE - NONCOMMITTAL'),
                   topics=[topic(image, reader, match, rows) for match, rows in topic_specs],
                   choices=joint.paint_choices(image, reader, choices))
    if [row['index'] for row in painted['choices'] if row['highlighted']] != ([] if selection is None else [selection]):
        raise VisionError('Original frequency choice highlight differs from the native list')
    return painted


def observe(driver, vision, frame, action, fixture):
    phase = action['id']
    if phase in contract.ENCOUNTER:
        world = first.observe(driver, vision, frame, action, fixture)
        return dict(world, map_census=tile_digest(driver, world))
    previous, failure = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = first.live.native_diplomacy(driver)
        try:
            geometry = first.hud.read_trees(driver)
            with vision.Image.open(frame) as raw_image:
                image = raw_image.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original frequency route requires the unscaled viewport')
                measured = paint(image, vision.vision, phase, geometry, native, fixture)
        except (VisionError, ProtocolError) as error:
            previous, failure = None, error
        else:
            raw = original.native(driver)
            world = acquire_world(driver, raw, fixture, native)
            world.update(map_census=tile_digest(driver, world),
                         contact_ui=dict(space=spatial.VIEWPORT_SPACE, size=contract.SIZE,
                                         geometry=geometry, paint=measured))
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original frequency route did not settle at {phase}: {failure}')


def confirm_baseline(phase, state, expected, pairs):
    measured = deepcopy(state)
    del measured['map_census']
    if phase == 'incoming-contact':
        for pair in pairs:
            measured['diplomacy']['relationships'][f"player:{pair['from']}"]['status'][pair['to']] = pair['prior_status']
    if measured != expected:
        raise ProtocolError(f'Original frequency route changed the accepted encounter at {phase}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    baseline_suite = read_json(first.CASES)
    baseline_case, = baseline_suite['cases']
    baseline = validate_observations(read_json(active.BASELINE), baseline_suite)[baseline_case['id']]
    prefix = {point['id']: point['state'] for point in baseline['checkpoints'][:3]}
    prior_fixture = baseline_case['input']['fixture']
    if {key: fixture[key] for key in prior_fixture if key != 'profile'} != {
            key: value for key, value in prior_fixture.items() if key != 'profile'}:
        raise ProtocolError('Original frequency route changed the accepted map encounter fixture')
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = first.ContactDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game_maps = driver.work / 'game/maps'
        for entry in game_maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (game_maps / 'PLANET.MP').write_bytes(map_data)
        initial = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        points = []
        actions = case['input']['actions']
        for action, checkpoint in zip(actions, case['input']['checkpoints'], strict=True):
            phase = action['id']
            if phase == 'hidden-hive-scout':
                first.stage_hidden_scout(driver, initial, fixture)
            elif phase == 'introducer-contacts':
                stage_contact(driver, fixture['hive_university_contact'])
            elif phase == 'incoming-contact':
                driver.arm_after_hold(0)
            if 'key' in action['args']:
                original.base.raw_key(driver, action['args']['key'])
            elif 'click' in action['args']:
                driver.click(*action['args']['click'])
            state = observe(driver, vision, directory / f'{phase}.png', action, fixture)
            if phase in prefix:
                confirm_baseline(phase, state, prefix[phase], fixture['hive_university_contact'])
            points.append(dict(checkpoint, state=state))
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        events = driver.finish()
        points[-1]['state']['frequency_transaction'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                    encounter_record_sha256=hashlib.sha256(active.BASELINE.read_bytes()).hexdigest()), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive commlink frequency route')
    baseline = read_json(active.BASELINE)
    if baseline['repeat'] != 2 or baseline['reference']['adapter_sha256'] != first.fingerprint():
        raise ProtocolError('Original frequency route requires the verified first-contact prefix')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    metadata = None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        current, output = capture(args, case, directory)
        if metadata is not None and current != metadata:
            raise ProtocolError('Original commlink frequency runs have different provenance')
        metadata = current
        results.append(dict(id=case['id'], status='ok', output=output))
    if fingerprint() != initial:
        raise ProtocolError('Original Hive frequency recorder changed during execution')
    write_response(dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive frequency trace failed: {error}', file=sys.stderr)
        raise
