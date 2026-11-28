#!/usr/bin/env python3
"""Record the original Preferences Win child tree and rendered button placement."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import audio_visual_locations_original as audio, native_widget_tree as native
from ui import preferences_widget_tree_contract as contract, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/preferences-widget-tree.json'
CONTRACT = DIRECTORY / 'preferences-widget-tree.md'
STARTUP = audio.STARTUP
PREFERENCES_MODAL = 0x009B7AE4


def fingerprint():
    digest = hashlib.sha256(audio.fingerprint().encode())
    for path in (Path(__file__), Path(native.__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def member_roles():
    roles = {0: contract.ROOT}
    for index, name in enumerate((*contract.TABS, 'gamma-correction')):
        roles[audio.TABS_OFFSET + index * audio.BUTTON_SIZE] = name
    for index, name in enumerate(contract.CHECKBOX_LISTS):
        roles[audio.CHECKS_OFFSET + index * audio.CHECK_GROUP_SIZE + 0x1C] = name
    for index, name in enumerate(contract.SLIDERS):
        base = audio.SCROLLS_OFFSET + index * audio.SCROLL_SIZE
        roles[base] = name
        roles[base + 0xAAC] = f'{name}-left'
        roles[base + 0xAAC + audio.BUTTON_SIZE] = f'{name}-right'
    buttons = ('main-toggle', 'sfx-toggle', 'voice-toggle', 'music-toggle', None,
               'restore-defaults', 'cancel', 'ok', 'more')
    for index, name in enumerate(buttons):
        if name is not None:
            roles[audio.BOTTOM_BUTTONS_OFFSET + index * audio.BUTTON_SIZE] = name
    return roles


def read_tree(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        root = memory.address(audio.PREF_WINDOW)
        roles = member_roles()

        def identify(address, _parent, _index):
            identity = roles.get(address - root)
            return (identity, contract.ROLES[identity]) if identity is not None else None

        return memory.image_word(PREFERENCES_MODAL), native.collect(memory, root, identify)
    finally:
        memory.close()


def painted_buttons(frame, vision):
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise VisionError('Original Preferences screenshot is outside its declared viewport')
        image = png.convert('RGB')
        pixels = image.load()
        left = audio.button_paint(image, pixels, vision.vision, (185, 148, 415, 536), 201)
        volume = audio.button_paint(image, pixels, vision.vision, (416, 435, 544, 528), 427)
    if set(left) != set(contract.TAB_LABELS | contract.ACTION_LABELS):
        raise VisionError('Original Preferences tab or action paint is incomplete')
    toggles = {}
    for label, button in volume.items():
        name, _, state = label.rpartition(' ')
        if name not in contract.VOLUME_LABELS or name in toggles or state not in ('ON', 'OFF'):
            raise VisionError('Unknown original Preferences volume toggle paint')
        toggles[name] = button
    if set(toggles) != set(contract.VOLUME_LABELS):
        raise VisionError('Original Preferences volume toggle paint is incomplete')
    return {contract.BUTTON_LABELS[label]: button['painted_bounds'] for label, button in (left | toggles).items()}


def observe(driver, frame, vision, action, world):
    is_open = action in contract.OPEN
    previous = None
    last_error = None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if STARTUP.native(driver) != world:
            raise ProtocolError('Original all-player world changed during Preferences widget traversal')
        modal, widgets = read_tree(driver)
        try:
            if modal != int(is_open) or widgets[0]['subtree_visible'] != is_open:
                raise VisionError('Original Preferences modal or root visibility has not settled')
            point = {'action': action, 'modal_state': modal, 'widgets': widgets,
                     'painted_button_bounds': painted_buttons(frame, vision) if is_open else {}}
            if point == previous:
                return point
            previous = point
        except VisionError as error:
            previous = None
            last_error = error
        time.sleep(.3)
    raise ProtocolError(f'Original Preferences widget tree did not settle after {action}: {last_error}')


def capture(case, args, directory):
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(STARTUP.base.arid_map())
        world = STARTUP.setup(driver, observer, vision, directory, case['input']['fixture']['reference_rng_seed'])
        trace = [observe(driver, directory / 'initial.png', vision, 'initial', world)]
        for action in case['input']['actions']:
            STARTUP.base.raw_key(driver, 'ctrl+i' if action in contract.OPEN else 'Escape')
            trace.append(observe(driver, directory / f'{action}.png', vision, action, world))
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
        contract.validate_output(output)
        return dict(driver.metadata, ocr_version=vision.vision.version,
                    ocr_model_sha256=vision.vision.model_sha256), output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Preferences widget tree input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='preferences-widget-tree-', dir=args.artifacts))
    print(f'Original Preferences widget tree artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Preferences widget reader changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Preferences child registry, native rectangles and button paint.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Preferences widget tree failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
