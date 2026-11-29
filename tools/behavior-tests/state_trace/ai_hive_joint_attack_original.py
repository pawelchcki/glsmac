#!/usr/bin/env python3
"""Observe an original Hive request targeting a third faction."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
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
from state_trace import ai_hive_gift_pact_original as pact
from state_trace import ai_hive_joint_attack_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


hive, live, original, prefix = pact.hive, pact.live, pact.original, pact.prefix


def fingerprint():
    digest = hashlib.sha256(pact.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.TREATY_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_target_tree(driver):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(hive.PORTRAIT_POPUP)
        hud_root = memory.address(hive.lower.HUD_ROOT)
        if (memory.word(root) != memory.address(hive.PORTRAIT_CLASS)
                or memory.word(root + hive.native.WIN_PARENT) != memory.address(hive.map_gui.MAP_ROOT)
                or memory.word(hud_root) != memory.address(hive.lower.HUD_CLASS)
                or memory.word(hud_root + hive.native.WIN_PARENT)):
            raise ProtocolError('Original Hive target list has an unexpected portrait or lower HUD root')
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
                    raise ProtocolError('Original Hive target list has an unknown acknowledgment position')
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
                    raise ProtocolError('Original Hive target list lower HUD role has the wrong native class')
                return hud_roles[address], 'flat-button'
            return None

        nodes = hive.native.collect(memory, root, popup_role)
        hud = {row['id']: row for row in hive.native.collect(memory, hud_root, hud_role)}
        focused = hud.get(hud_roles.get(focus))
        active = [choices[row['id']] for row in nodes if row['subtree_visible'] and row['id'] in choices]
        if len(active) != 1 or focused is None or not focused['subtree_visible']:
            raise VisionError('Original Hive target list focus or native choices have not settled')
        controls = {name: hud[name]['viewport_bounds'] for name in hive.contract.HUD if hud[name]['subtree_visible']}
        return {'popup_widgets': nodes, 'commlink_widgets': [], 'hud_controls': controls,
                'native_commlink_button': hud['commlink']['viewport_bounds'],
                'focused_widget': {key: focused[key] for key in ('id', 'parent', 'viewport_bounds')},
                'native_list': active[0]}
    finally:
        memory.close()


def paint_choices(image, reader, choices):
    measured = []
    for index, (identity, phrase) in enumerate(choices):
        y = 305 + 22 * index
        bounds = spatial.measure_bounds(image, (207, y - 1, 812, y + 21), spatial.CONTROL_FILL.__contains__)
        mask = hive.black_label(image, bounds, reader)
        if mask is None:
            raise VisionError('Original Hive target choice has no painted text')
        values = [prefix.compact(reader.text(mask.resize((mask.width * scale, mask.height * scale),
                                                       reader.Image.Resampling.NEAREST)))
                  for scale in (3, 4, 5)]
        if sum(prefix.compact(phrase) in value for value in values) < 2:
            raise VisionError(f'Original Hive target choice differs at row {index}: {values}')
        left, top, right, bottom = bounds
        measured.append({'id': identity, 'index': index, 'bounds': bounds, 'label': phrase,
                         'glyph_bounds': spatial.measure_bounds(image, (left + 2, top + 2, right - 2, bottom - 2),
                                                                  lambda pixel: pixel == (0, 0, 0)),
                         'highlighted': image.getpixel((right - 8, top + 6)) in hive.SELECTION_FACE})
    return measured


def split_target_paint(image, reader):
    frames = {'top-frame-stroke': hive.line_span(image)}
    for name, region in (('header-frame', (200, 107, 823, 134)), ('message-frame', (337, 134, 820, 247))):
        frames[name] = spatial.measure_bounds(image, region, lambda pixel: pixel == (49, 78, 44))
    frames['portrait-frame'] = spatial.measure_bounds(image, (205, 135, 339, 295),
                                                       {(30, 53, 30), (26, 47, 27)}.__contains__)
    buttons = {}
    for role, region in (('ok', (207, 501, 511, 528)), ('cancel', (511, 501, 814, 528))):
        bounds = spatial.measure_bounds(image, region, spatial.CONTROL_FILL.__contains__)
        if hive.labels.read_label(hive.black_label(image, bounds, reader), reader) != role.upper():
            raise VisionError(f'Original Hive target list did not paint {role}')
        buttons[role] = bounds
    controls = {}
    for name, bounds in (
        ('datalinks', (264, 716, 512, 742)), ('profile', (513, 716, 759, 742)), ('hqinfo', (782, 721, 901, 758)),
        ('world-map-control', (902, 722, 959, 761)), ('detail-map-control', (960, 721, 1019, 762)),
    ):
        colors = hive.lower.MAP_PALETTE if name.endswith('map-control') else spatial.CONTROL_FILL
        controls[name] = spatial.measure_bounds(image, bounds, colors.__contains__)
    return {'frames': frames, 'hud_controls': controls, **buttons}


def paint_phase(image, reader, phase, geometry, native):
    if phase == 'returned-to-map':
        return pact.phase_paint(image, reader, phase, geometry, native)
    spec = contract.PRESENTATION[phase]
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, spec['peer_slot']):
        raise VisionError('Original Hive attack request modal has not settled')
    expected = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != expected:
        raise VisionError('Original Hive attack request native selection has not settled')
    title = prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status = prefix.painted_text(image, reader, (340, 620, 424, 636), 'TREATY')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    paint = split_target_paint(image, reader) if phase == 'target-list' else hive.dialog_paint(image, reader, 'hive-greeting')
    choices = paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([] if not choices else [spec['selected']]):
        raise VisionError('Original Hive attack request painted highlight differs from native')
    paint.update(session='dialog', title=title, status=status, topics=topics, choices=choices)
    return paint


def observe(driver, vision, identities, frame, phase):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            if (native['session'], native['modal']) != ((0, 0) if phase == 'returned-to-map' else (1, 1)):
                raise VisionError('Original Hive attack request phase is not active')
            geometry = read_target_tree(driver) if phase == 'target-list' else hive.read_trees(driver)
            with vision.Image.open(frame) as capture:
                image = capture.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original Hive attack request requires its unscaled viewport')
                paint = paint_phase(image, vision.vision, phase, geometry, native)
        except VisionError as error:
            previous, last_error = None, error
        else:
            raw = original.native(driver)
            world = live.opening.opening_state(driver, raw, identities)
            knowledge, owner_mask = pact.capture_knowledge(driver, world, raw)
            world.update(diplomacy=native, map_knowledge=knowledge, ecology_ownership={'native_mask': owner_mask},
                         attack_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                              'native_geometry': geometry, 'paint': paint})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original Hive attack request {phase} did not settle: {last_error}')


def stage_request(driver, fixture):
    expected = deepcopy(live.native_diplomacy(driver))
    live.stage_contact(driver, fixture['third_party_relations'])
    for entry in fixture['third_party_relations']:
        expected['relationships'][f"player:{entry['from']}"]['status'][entry['to']] = entry['initial_status']
    if live.native_diplomacy(driver) != expected:
        raise ProtocolError('Original Hive attack request staged an unrelated directed relation')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        driver, vision, identities, _, map_sha256 = prefix.before_pact(args, directory, cleanup)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'third-party-readback':
                stage_request(driver, fixture)
            for control in contract.INPUTS.get(phase, ()):
                prefix.original_key(driver, control)
            state = observe(driver, vision, identities, directory / f'{phase}.png', phase)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['hive_joint_attack'] = contract.normalize(points, fixture)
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
        raise ProtocolError('Undeclared original Hive joint attack scenario')
    record = read_json(contract.TREATY_RECORD)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != prefix.acceptance.fingerprint():
        raise ProtocolError('Original Hive joint attack needs the verified Treaty negotiation')
    validate_observations(record, read_json(prefix.acceptance.CASES))
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request['cases']
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture_case(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive joint attack recorder changed during execution')
    reference = dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial)
    write_response(reference, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive joint attack capture failed: {error}', file=sys.stderr)
        raise
