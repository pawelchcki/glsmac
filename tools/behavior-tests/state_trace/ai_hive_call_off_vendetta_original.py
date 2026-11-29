#!/usr/bin/env python3
"""Record the original Hive replies to the third-party Call Off Vendetta request."""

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

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_call_off_vendetta_contract as contract
from state_trace import ai_hive_joint_attack_original as joint
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


hive, original, live, pact, prefix = joint.hive, joint.original, joint.live, joint.pact, joint.prefix


def fingerprint():
    digest = hashlib.sha256(joint.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.TREATY_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_split_popup(driver, expected_lists):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(hive.PORTRAIT_POPUP)
        hud_root = memory.address(hive.lower.HUD_ROOT)
        if (memory.word(root) != memory.address(hive.PORTRAIT_CLASS)
                or memory.word(root + hive.native.WIN_PARENT) != memory.address(hive.map_gui.MAP_ROOT)
                or memory.word(hud_root) != memory.address(hive.lower.HUD_CLASS)
                or memory.word(hud_root + hive.native.WIN_PARENT)):
            raise ProtocolError('Original Call Off Vendetta popup has an unexpected portrait or lower HUD root')
        flat_type = memory.address(hive.lower.FLAT_BUTTON_CLASS)
        choices = {}

        def popup_role(address, parent, index):
            if address == root:
                return 'diplomacy-popup', 'portrait-popup'
            kind = memory.word(address)
            if parent == 'diplomacy-popup' and kind == memory.address(hive.DIALOG_CLASS):
                return f'dialog-{index}', 'modal-dialog'
            if parent.startswith('dialog-') and kind == memory.address(hive.LIST_CLASS):
                name = f'{parent}/choice-list'
                choices[name] = {'count': memory.word(address + hive.LIST_COUNT, signed=True),
                                 'selected': memory.word(address + hive.LIST_SELECTION, signed=True)}
                return name, 'choice-list'
            if parent.startswith('dialog-') and kind == flat_type:
                left, _, _, _ = struct.unpack('<iiii', memory.read(address + hive.native.WIN_RECT, 16))
                if left not in (33, 335):
                    raise ProtocolError('Original Call Off Vendetta popup has an unknown acknowledgment position')
                return f"{parent}/{'ok' if left == 33 else 'cancel'}", 'flat-button'
            return None

        hud_roles = {root + offset: name for name, offset in hive.DIPLOMACY_BUTTON_OFFSETS.items()}
        for slot, name in ((4, 'commlink'), (6, 'world-map-control'), (7, 'detail-map-control')):
            hud_roles[hud_root + hive.lower.FLAT_BUTTONS_OFFSET + slot * hive.lower.FLAT_BUTTON_SIZE] = name
        focus = memory.image_word(hive.faction_setup_native.FOCUSED_CONTROL)

        def hud_role(address, parent, index):
            if address == hud_root:
                return 'lower-hud', 'main-interface'
            if address in hud_roles:
                if memory.word(address) != flat_type:
                    raise ProtocolError('Original Call Off Vendetta popup lower HUD role has the wrong native class')
                return hud_roles[address], 'flat-button'
            return None

        nodes = hive.native.collect(memory, root, popup_role)
        hud = {row['id']: row for row in hive.native.collect(memory, hud_root, hud_role)}
        focused = hud.get(hud_roles.get(focus))
        active = [choices[row['id']] for row in nodes if row['subtree_visible'] and row['id'] in choices]
        if len(active) != expected_lists or focused is None or not focused['subtree_visible']:
            raise VisionError('Original Call Off Vendetta popup focus or native choices have not settled')
        controls = {name: hud[name]['viewport_bounds'] for name in hive.contract.HUD if hud[name]['subtree_visible']}
        return {'popup_widgets': nodes, 'commlink_widgets': [], 'hud_controls': controls,
                'native_commlink_button': hud['commlink']['viewport_bounds'],
                'focused_widget': {key: focused[key] for key in ('id', 'parent', 'viewport_bounds')},
                'native_list': active[0] if active else None}
    finally:
        memory.close()

def paint_phase(image, reader, phase, branch, geometry, native):
    if phase == 'returned-to-map':
        return joint.paint_phase(image, reader, phase, geometry, native)
    spec = contract.presentation(phase, branch)
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original Call Off Vendetta portrait session has not settled')
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != expected:
        raise VisionError('Original Call Off Vendetta native list has not settled')
    title = prefix.painted_text(image, reader, (414, 110, 615, 131), 'HIVE - NONCOMMITTAL')
    status = prefix.painted_text(image, reader, (340, 620, 424, 636), 'TREATY')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    paint = (joint.split_target_paint(image, reader) if phase == 'target-list'
             else hive.dialog_paint(image, reader, 'hive-greeting'))
    choices = joint.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Call Off Vendetta painted choice differs from native selection')
    paint.update(session='dialog', choices=choices, title=title, status=status, topics=topics)
    return paint


def observe(driver, vision, identities, frame, branch, phase):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            if (native['session'], native['modal']) != ((0, 0) if phase == 'returned-to-map' else (1, 1)):
                raise VisionError('Original Call Off Vendetta phase has not settled')
            if phase in ('target-list', 'hive-reply'):
                geometry = read_split_popup(driver, int(phase == 'target-list'))
            else:
                geometry = hive.read_trees(driver)
            with vision.Image.open(frame) as capture:
                image = capture.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original Call Off Vendetta requires its unscaled viewport')
                paint = paint_phase(image, vision.vision, phase, branch, geometry, native)
        except VisionError as error:
            previous, last_error = None, error
        else:
            raw = original.native(driver)
            world = live.opening.opening_state(driver, raw, identities)
            knowledge, mask = pact.capture_knowledge(driver, world, raw)
            world.update(diplomacy=native, map_knowledge=knowledge, ecology_ownership={'native_mask': mask},
                         call_off_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                'native_geometry': geometry, 'paint': paint})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Call Off Vendetta checkpoint {phase} did not settle: {last_error}')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    branch = fixture['variant']
    with ExitStack() as cleanup:
        driver, vision, identities, _, map_sha256 = prefix.before_pact(args, directory, cleanup)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'declared-third-party-readback':
                joint.stage_request(driver, fixture)
            for control in contract.INPUTS.get(phase, ()):
                prefix.original_key(driver, control)
            state = observe(driver, vision, identities, directory / f'{phase}.png', branch, phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['call_off_vendetta'] = contract.normalize(points, fixture)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        treaty_record_sha256=hashlib.sha256(contract.TREATY_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Call Off Vendetta alternatives')
    record = read_json(contract.TREATY_RECORD)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != prefix.acceptance.fingerprint():
        raise ProtocolError('Original Call Off Vendetta needs the verified original Treaty route')
    validate_observations(record, read_json(prefix.acceptance.CASES))
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Call Off Vendetta alternatives changed executable or source map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Call Off Vendetta recorder changed during execution')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Call Off Vendetta capture failed: {error}', file=sys.stderr)
        raise
