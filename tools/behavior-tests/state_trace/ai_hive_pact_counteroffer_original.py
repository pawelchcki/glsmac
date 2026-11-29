#!/usr/bin/env python3
"""Record the original Hive Pact counteroffer and the two actual reply choices."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_pact_counteroffer_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import hive_treaty_acceptance_original as acceptance, spatial
from ui.save_load_locations_original import text
from ui.vision import VisionError


hive, live, original = acceptance.refusal, acceptance.LIVE, acceptance.ORIGINAL


def fingerprint():
    digest = hashlib.sha256(acceptance.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.ACCEPTANCE_RECORD,
                 Path(text.__code__.co_filename)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def compact(value):
    return re.sub(r'[^A-Z0-9]', '', value.upper())


def blue(pixel):
    red, _, value = pixel
    return value > 80 and value > red + 20


def painted_text(image, reader, box, label, *, fragment=False):
    observed = live.text(image, reader, box)
    expected, measured = compact(label), compact(observed)
    if (fragment and expected not in measured) or (not fragment and expected != measured):
        raise VisionError(f'Original Hive Pact expected {label}, read {observed}')
    return {'label': label, 'bounds': spatial.measure_bounds(image, box, blue)}


def paint_choices(image, reader, choices):
    result = []
    for index, identity in enumerate(choices):
        label = contract.CHOICE_WORDS[identity]
        y = 305 + index * 22
        bounds = spatial.measure_bounds(image, (207, y - 1, 812, y + 21), spatial.CONTROL_FILL.__contains__)
        left, top, right, bottom = bounds
        region = (left + 2, top + 2, right - 2, bottom - 2)
        characters = text(image, region, (0, 0, 0), reader)
        if compact(label) not in compact(characters):
            raise VisionError(f'Original Hive Pact choice {identity} changed: {characters}')
        result.append({'id': identity, 'index': index, 'bounds': bounds, 'label': label,
                       'glyph_bounds': spatial.measure_bounds(image, region, lambda pixel: pixel == (0, 0, 0)),
                       'highlighted': image.getpixel((right - 8, top + 6)) in hive.SELECTION_FACE})
    return result


def phase_paint(image, reader, phase, geometry, state):
    if phase == 'returned-to-map':
        ui = live.read_ui(image, reader, 'map', state)
        return {'session': ui['stage'], 'choices': [], 'commlink_button': hive.map_paint(image, reader, 'map')['commlink_button']}
    spec = contract.PRESENTATION[phase]
    if (state['session'], state['modal'], state['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Hive Pact portrait modal is not ready')
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != expected:
        raise VisionError('Original Hive Pact choice focus disagrees with the measured input')
    title = painted_text(image, reader, (420, 111, 607, 129), spec['title'])
    topics = [painted_text(image, reader, (345, top, 815, top + 20), label, fragment=True) for top, label in spec['topics']]
    status = painted_text(image, reader, (340, 620, 424, 636), spec['status'])
    paint = hive.dialog_paint(image, reader, 'hive-greeting')
    choices = paint_choices(image, reader, spec['choices'])
    highlighted = [row['index'] for row in choices if row['highlighted']]
    if highlighted != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Hive Pact painted highlight disagrees with the native list')
    paint.update(session='dialog', title=title, topics=topics, status=status, choices=choices)
    return paint


def observe(driver, vision, identities, frame, phase):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        state = live.native_diplomacy(driver)
        try:
            geometry = hive.read_trees(driver)
            with vision.Image.open(frame) as capture:
                image = capture.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original Hive Pact requires the unscaled viewport')
                paint = phase_paint(image, vision.vision, phase, geometry, state)
        except VisionError as error:
            previous, last_error = None, error
        else:
            world = live.opening.opening_state(driver, original.native(driver), identities)
            world.update(diplomacy=state, pact_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                           'native_geometry': geometry, 'paint': paint})
            if previous == world:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Hive Pact {phase} did not settle: {last_error}')


def original_key(driver, control):
    original.base.raw_key(driver, control)


def before_pact(args, directory, cleanup):
    source = read_json(acceptance.CASES)
    old_case, = source['cases']
    scenario, reference_states, reference_geometry = acceptance.source_records(old_case)
    expected, = validate_observations(read_json(contract.ACCEPTANCE_RECORD), source).values()
    observer = original.base.FactionVision()
    cleanup.callback(observer.vision.close)
    vision = original.transport.base.ContextVision()
    cleanup.callback(vision.vision.close)
    driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
    cleanup.callback(driver.close)
    maps = driver.work / 'game/maps'
    for entry in maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    data = original.base.arid_map()
    (maps / 'PLANET.MP').write_bytes(data)
    fixture = scenario['fixture']
    world = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
    identities = original.Identity(world)
    live.stage_contact(driver, fixture['contact'])
    initial = None
    for action in scenario['actions'][:len(acceptance.contract.PREFIX)]:
        name = action['id']
        point = hive.point_for(driver, vision, identities, directory, action, reference_states[name])
        if point != reference_geometry[name]:
            raise ProtocolError(f'Original Pact route changed its frozen contact prefix at {name}')
        if initial is None:
            initial = live.opening.opening_state(driver, original.native(driver), identities)
            initial['diplomacy'] = live.native_diplomacy(driver)
            geo = {key: point[key] for key in ('popup_widgets', 'commlink_widgets', 'hud_controls', 'native_commlink_button',
                                             'focused_widget', 'native_list')}
            initial['pact_presentation'] = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'native_geometry': geo,
                                            'paint': {'session': 'map', 'choices': [], 'commlink_button': point['paint']['commlink_button']}}
    for action, name, prior in zip(old_case['input']['actions'][:3], acceptance.contract.STEPS[:3], expected['trace'][:3], strict=True):
        acceptance.advance(driver, action, point)
        point = acceptance.observe(driver, vision, identities, directory / f'{name}.png', name)
        if point != prior:
            raise ProtocolError(f'Original Pact route changed its frozen Treaty stage at {name}')
    return driver, vision, identities, initial, hashlib.sha256(data).hexdigest()


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    branch = fixture['offer']
    with ExitStack() as cleanup:
        driver, vision, identities, initial, map_sha256 = before_pact(args, directory, cleanup)
        confirmed = 'goodwill-further-business' if branch == 'goodwill' else 'threat-farewell'
        inputs = {
            'proposal-selected': ('Down',), 'proposal-menu': ('Return',), 'pact-selected': ('Down', 'Down'),
            'counteroffer-open': ('Return',), f'{branch}-selected': ('Down',) * (1 if branch == 'goodwill' else 3),
            f'{branch}-response': ('Return',), confirmed: ('Return',), 'returned-to-map': ('Return',),
        }
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'initial-known-contact':
                state = initial
            else:
                for control in inputs.get(phase, ()):
                    original_key(driver, control)
                state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['pact_counteroffer'] = contract.normalize(points, fixture)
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
        raise ProtocolError('Undeclared original Hive Pact counteroffer scenario')
    initial = fingerprint()
    accepted = read_json(contract.ACCEPTANCE_RECORD)
    if accepted['repeat'] != 2 or accepted['reference']['adapter_sha256'] != acceptance.fingerprint():
        raise ProtocolError('Original Hive Pact requires the verified Treaty acceptance prefix')
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Hive Pact pair changed its source map or runtime')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Pact recorder changed during execution')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Pact counteroffer failed: {error}', file=sys.stderr)
        raise
