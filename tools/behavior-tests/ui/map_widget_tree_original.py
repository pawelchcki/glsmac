#!/usr/bin/env python3
"""Trace the original map GUI child registry across three named dialogs."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import base_operations_locations_original as report, original
from ui import audio_visual_locations_original as audio, map_widget_tree_contract as contract
from ui import native_widget_tree as native, preferences_widget_tree_original as preferences, spatial
from ui import workshop_trace_original as stock, workshop_widget_tree_original as workshop
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/map-widget-tree.json'
CONTRACT = DIRECTORY / 'map-widget-tree.md'
MAP_ROOT = 0x00939444
MAP_ROOT_CLASS = 0x0066EC18
WINDOWS = {'preferences': audio.PREF_WINDOW, 'workshop': stock.DESIGN_WINDOW,
           'base-operations': report.REPORT_WINDOW}
REPORT_ROUTE = ((60, 540), (25, 376), (280, 570))
ACTION_KEYS = {'preferences-open': 'ctrl+i', 'workshop-open': 'u'}


def fingerprint():
    digest = hashlib.sha256()
    for dependency in (preferences, report, workshop):
        digest.update(dependency.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_tree(driver, active, identities):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(MAP_ROOT)
        if memory.word(root + native.WIN_PARENT) or memory.word(root) != memory.address(MAP_ROOT_CLASS):
            raise ProtocolError('Original map GUI root has an unexpected native class or owner')
        windows = {name: memory.address(virtual) for name, virtual in WINDOWS.items()}
        if any(memory.word(address + native.WIN_PARENT) != root for address in windows.values()):
            raise ProtocolError('Original named dialog lost its pinned map GUI owner')
        modal = memory.image_word(stock.MODAL_STATE)
        shown = {name for name, address in windows.items() if memory.word(address + native.WIN_VISIBLE) & 1}
        if modal != int(active is not None) or shown != ({active} if active else set()):
            raise VisionError('Original map modal bits have not settled')

        roles = {root: (contract.ROOT, 'map-main-window')}
        roles.update({address: (name, contract.KNOWN_WINDOWS[name]) for name, address in windows.items()})
        for offset, name in preferences.member_roles().items():
            if offset:
                roles[windows['preferences'] + offset] = (f'preferences/{name}', preferences.contract.ROLES[name])
        button_type = memory.address(workshop.FLAT_BUTTON_TYPE)
        for member, name in enumerate(workshop.ACTION_MEMBERS):
            address = windows['workshop'] + workshop.FLAT_BUTTONS_OFFSET + member * workshop.FLAT_BUTTON_SIZE
            if memory.word(address) != button_type:
                raise ProtocolError('Original Workshop embedded native button class differs')
            roles[address] = (f'workshop/{name}' if name else None, 'flat-button')

        def identify(address, parent, index):
            if address not in identities:
                name, kind = roles.get(address, (None, 'native-win'))
                identities[address] = (name or f'{parent}/child-{index}', kind)
            return identities[address]

        return modal, native.collect(memory, root, identify)
    finally:
        memory.close()


def rendered_checks(frame, vision, active):
    if active == 'preferences':
        bounds = preferences.painted_buttons(frame, vision)
        return {f'preferences/{name}': rect for name, rect in bounds.items()}
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise VisionError('Original map screenshot is outside the declared viewport')
        image = png.convert('RGB')
    if active == 'workshop':
        bounds = workshop.geometry.painted_buttons(image, image.load(), vision.vision)
        return {f'workshop/{name}': rect for name, rect in bounds.items()}
    if active == 'base-operations':
        label = report.text_geometry(image, vision.vision, report.TITLE_REGION, report.TEXT_BLUE)
        expected = 'GAIAN BASE OPERATIONS'
    else:
        label = report.text_geometry(image, vision.vision, report.MAP_TURN_REGION, report.TURN_TEXT)
        expected = 'TURN COMPLETE'
    if label['text'] != expected:
        raise VisionError('Original map screen label has not settled')
    return {'screen-label': label}


def observe(driver, frame, vision, action, world, identities, expected_count):
    active = action.removesuffix('-open') if action.endswith('-open') else None
    previous = None
    last_error = None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if original.native(driver) != world:
            raise ProtocolError('Original all-player world changed during map registry capture')
        current_ids = dict(identities)
        try:
            modal, nodes = read_tree(driver, active, current_ids)
            if len(nodes) != expected_count:
                raise VisionError('Original map child registrations have not settled')
            paint = rendered_checks(frame, vision, active)
            current = (modal, nodes, paint, current_ids)
            if current == previous:
                identities.update(current_ids)
                return modal, nodes, paint
            previous = current
        except VisionError as error:
            previous = None
            last_error = error
        time.sleep(.3)
    raise ProtocolError(f'Original map registry did not settle after {action}: {last_error}')


def capture(case, args, directory):
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        world = original.setup(driver, observer, vision, directory, case['input']['fixture']['reference_rng_seed'])
        identities = {}
        layout = {}
        trace = []
        actions = ('initial', *case['input']['actions'])
        for action, count in zip(actions, contract.COUNTS, strict=True):
            if action == 'base-operations-open':
                for xy in REPORT_ROUTE:
                    driver.click(*xy)
                    time.sleep(.75)
            elif action != 'initial':
                original.base.raw_key(driver, ACTION_KEYS.get(action, 'Escape'))
            modal, nodes, paint = observe(driver, directory / f'{action}.png', vision, action, world, identities, count)
            for node in nodes:
                entry = {key: value for key, value in node.items() if key in contract.LAYOUT_FIELDS}
                if layout.setdefault(node['id'], entry) != entry:
                    raise ProtocolError('Original map widget moved or changed parent in the observed fixture')
            trace.append({'action': action, 'modal_state': modal,
                          'registry_order': [node['id'] for node in nodes],
                          'locally_visible': [node['id'] for node in nodes if node['local_visible']],
                          'subtree_visible': [node['id'] for node in nodes if node['subtree_visible']],
                          'render_checks': paint})
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'widgets': list(layout.values()), 'trace': trace}
        contract.validate_output(output)
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original map registry input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='map-widget-tree-', dir=args.artifacts))
    print(f'Original map widget tree artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original map registry observer changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original map widget registration, native visibility, logical bounds and spot paint.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original map registry trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
