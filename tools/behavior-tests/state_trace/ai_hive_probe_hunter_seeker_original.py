#!/usr/bin/env python3
"""Trace the original project-editor assignment and following ordinary Hive Probe turn."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_probe_guard_original as guard
from state_trace import ai_hive_probe_hunter_seeker_contract as contract
from state_trace import ai_hive_probe_theft_original as prior
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import planetary_supreme_leader_success_original as editor, spatial
from ui.save_load_locations_original import text as read_label
from ui.vision import VisionError


PROJECT_LOCATIONS = 0x009A6514
# The pinned original initializes 64 words here and serializes 256 bytes.
CAPACITY = 64
ORIGINAL = prior.original
FIRST = prior.first
LIVE = FIRST.live
BLUE = (92, 124, 188)
SELECTED = {(104, 140, 196), (120, 164, 212)}


def fingerprint():
    digest = hashlib.sha256((guard.fingerprint() + editor.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.GUARDED_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def reference():
    record = read_json(contract.GUARDED_RECORD)
    if (record['repeat'] != 2 or record['reference']['adapter_sha256'] != guard.fingerprint()
            or hashlib.sha256(contract.GUARDED_RECORD.read_bytes()).hexdigest() != contract.GUARDED_SHA256):
        raise ProtocolError('Original Hunter-Seeker trace needs the frozen held-Scout reference')
    output, = validate_observations(record, read_json(guard.contract.CASES)).values()
    return output['checkpoints'], record['reference']


def native_projects(driver, state):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        slots = struct.unpack(f'<{CAPACITY}i', memory.read(memory.address(PROJECT_LOCATIONS), CAPACITY * 4))
    finally:
        memory.close()
    cities = {base['native_slot']: base for base in state['bases']}
    rows = []
    for index, slot in enumerate(slots):
        if slot == -1:
            continue
        if index != contract.PROJECT_INDEX or slot not in cities:
            raise ProtocolError('Original controlled opening contains an unexpected Secret Project assignment')
        city = cities[slot]
        rows.append({'project_index': index, 'base_slot': slot, 'owner': city['owner'], 'tile': [city['x'], city['y']]})
    return {'slot_count': CAPACITY, 'installed': rows}


def label(image, ocr, region, expected, color=(0, 0, 0)):
    actual = read_label(image, region, color, ocr)
    if actual.replace('’', "'") != expected:
        raise VisionError(f'Original project dialog expects {expected}, read {actual}')
    ink = spatial.measure_bounds(image, region, {color}.__contains__)
    return {'label': expected, 'glyph_bounds': ink}


def picker_paint(vision, image, phase):
    location = phase in ('location-picker', 'gaia-focused')
    selected = {'project-picker': 0, 'hunter-seeker-focused': 11,
                'location-picker': 0, 'gaia-focused': 2}[phase]
    if location:
        title_box, title_text = (225, 265, 802, 288), 'SELECT LOC/STATUS OF PROJECT (THE HUNTER-SEEKER ALGORITHM)'
        start, count, left, right = 298, 9, 136, 886
        lower, upper = 478, 504
        picked = 'RESET TO UNBUILT' if selected == 0 else "GAIA'S LANDING"
    else:
        title_box, title_text = (350, 234, 686, 257), 'SELECT A PROJECT'
        start, count, left, right = 270, 12, 201, 801
        lower, upper = 507, 533
        picked = 'THE HUMAN GENOME PROJECT' if selected == 0 else 'THE HUNTER-SEEKER ALGORITHM'
    rows = []
    for index in range(count):
        top = start + index * 19
        bounds = spatial.measure_bounds(image, (left - 3, top - 1, right + 3, top + 16),
                                        spatial.CONTROL_FILL.__contains__)
        active = image.getpixel((610, top + 5)) in SELECTED
        if active != (index == selected):
            raise VisionError('Original project picker highlight differs from the declared selection')
        rows.append(dict(index=index, bounds=bounds, selected=active))
    pick_top = start + selected * 19
    rows[selected].update(label(image, vision.vision, (left + 3, pick_top + 1, 615, pick_top + 15), picked))
    if phase == 'hunter-seeker-focused':
        rows[selected]['status'] = label(image, vision.vision, (635, pick_top + 1, 800, pick_top + 15), 'NOT AVAILABLE')
    return {'title': label(image, vision.vision, title_box, title_text, BLUE), 'rows': rows,
            'ok': prior.probe.dark_control(vision, image, (left, lower, 511, upper), 'OK'),
            'cancel': prior.probe.dark_control(vision, image, (512, lower, right, upper), 'CANCEL')}


def presentation(vision, image, phase, native):
    if phase in ('editor-warning', 'editor-consent'):
        return editor.editor_warning(image, vision, phase == 'editor-consent')
    if phase in ('editor-city', 'project-installed'):
        return editor.city_paint(image, vision.vision, 1)
    if phase == 'edit-project-menu':
        region = (488, 526, 781, 546)
        menu = spatial.measure_bounds(image, region, editor.MENU_FACE.__contains__)
        return {'edit-secret-projects': dict(label(image, vision.vision, (495, 527, 778, 546),
                                                  'EDIT SECRET PROJECTS', editor.MENU_INK), bounds=menu)}
    if phase in ('project-picker', 'hunter-seeker-focused', 'location-picker', 'gaia-focused'):
        return picker_paint(vision, image, phase)
    if phase in contract.CALL:
        return FIRST.contact_paint(vision, image, {'view': 'incoming', 'selection': int(phase == 'close-channel-focused')},
                                   native, {'visible': False})
    if phase == 'settled':
        glyph = prior.guard.bloom.glyph
        elements = {
            'mission-year': glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), prior.guard.bloom.TEAL),
            'turn-complete': glyph(image, vision, 'TURN COMPLETE', (835, 576, 966, 592), (228, 104, 24)),
        }
        return dict(view='map', **prior.guard.rendering.viewport(elements))
    return prior.map_paint(vision, image, 2101)


def observe(driver, vision, directory, phase):
    previous, failure = None, None
    deadline = time.monotonic() + 38
    frame = directory / f'{phase}.png'
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        native = LIVE.native_diplomacy(driver)
        try:
            if (raw['turn'], native['modal']) != (2 if phase == 'settled' else 1, int(phase in contract.MODAL)):
                raise VisionError('Original editor / Probe phase has not settled on its declared turn')
            with vision.Image.open(frame) as picture:
                image = picture.convert('RGB')
                if image.size != (1024, 768):
                    raise VisionError('Original Hunter-Seeker trace needs the unscaled viewport')
                paint = presentation(vision, image, phase, native)
            state = prior.snapshot(driver, raw, contract.TILES, native)
            state.update(projects=native_projects(driver, state), editor=editor.editor.native(driver)['editor'],
                         presentation=paint)
            if state == previous:
                return raw, state
            previous = state
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.2)
    raise ProtocolError(f'Original Hunter-Seeker phase {phase} did not settle: {failure}')


def capture(args, case, directory, paired):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = prior.TheftDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        for file in (game / 'maps').iterdir():
            if file.is_file() and file.suffix.lower() == '.mp':
                file.unlink()
        data = ORIGINAL.base.arid_map()
        (game / 'maps' / 'PLANET.MP').write_bytes(data)
        source = prior.source_probe(game, fixture['hive_source_bonus'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        points = []
        raw, slot = None, None
        for action, spec in zip(case['input']['actions'], case['input']['checkpoints'], strict=True):
            phase = action['id']
            if phase == 'probe-prepared':
                slot = guard.place_probe(driver, raw, contract.TILES)
            elif phase == 'incoming-call':
                driver.arm_after_hold(slot)
            for control in action.get('args', {}).get('controls', []):
                if isinstance(control, str):
                    ORIGINAL.base.raw_key(driver, control)
                else:
                    driver.click(*control)
                time.sleep(.15)
            if phase == 'protected-held':
                ORIGINAL.timing.hold_units(driver)
                prior.attack.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
            raw, state = observe(driver, vision, directory, phase)
            points.append(dict(spec, state=state))
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        events = driver.finish()
        points[-1]['state']['hunter_seeker_boundary'] = contract.normalize(points, fixture, events, paired)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(), hive_source_sha256=source,
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                    guarded_record_sha256=contract.GUARDED_SHA256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hunter-Seeker boundary scenario')
    paired, metadata = reference()
    frozen = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='hunter-seeker-', dir=args.artifacts))
    case, = request['cases']
    actual, output = capture(args, case, folder, paired)
    if any(metadata[key] != actual[key] for key in ('executable_sha256', 'map_sha256', 'hive_source_sha256',
                                                   'ocr_version', 'ocr_model_sha256')):
        raise ProtocolError('Original Hunter-Seeker boundary changed the frozen executable, map, Hive source or OCR')
    if fingerprint() != frozen:
        raise ProtocolError('Original Hunter-Seeker recorder changed during its session')
    write_response(dict(actual, adapter_sha256=frozen, contract=ALGORITHM, profile=contract.PROFILE),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hunter-Seeker trace failed: {error}', file=sys.stderr)
        raise
