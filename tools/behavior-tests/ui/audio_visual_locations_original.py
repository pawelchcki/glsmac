#!/usr/bin/env python3
"""Record original Audio/Visual Preferences native controls and rendered bounds."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import audio_visual_locations_contract as contract, spatial
from ui import workshop_trace_original as stock
from ui.vision import VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/audio-visual-locations.json'
CONTRACT = DIRECTORY / 'audio-visual-locations.md'
STARTUP = stock.startup
PREF_WINDOW = 0x8578D8
WIN_VISIBLE = 0x9C
WIN_RECT = 0x13C
BUTTON_SIZE = 0xB4C
SCROLL_SIZE = 0x214C
CHECK_GROUP_SIZE = 0xB28
TABS_OFFSET = 0xA60
CHECKS_OFFSET = TABS_OFFSET + 7 * BUTTON_SIZE
SCROLLS_OFFSET = CHECKS_OFFSET + 7 * CHECK_GROUP_SIZE
BOTTOM_BUTTONS_OFFSET = SCROLLS_OFFSET + 5 * SCROLL_SIZE
AUDIO_CHECKBOX = CHECKS_OFFSET + 3 * CHECK_GROUP_SIZE + 0x1C
SELECTED_FACE = frozenset(((120, 164, 212), (104, 140, 196)))
TEXT = (120, 164, 212)
CHECKBOX_PAINT = SELECTED_FACE | {(53, 61, 115), (17, 50, 79), (92, 124, 188), (68, 100, 160), (76, 116, 176)}
THUMB_PAINT = frozenset(((53, 61, 115), (17, 50, 79)))


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), Path(spatial.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def translate(rect, xy):
    return [value + xy[i % 2] for i, value in enumerate(rect)]


def read_native(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        window = memory.address(PREF_WINDOW)
        if not memory.word(window + WIN_VISIBLE) & 1:
            return None
        if memory.image_word(0x009B7AE4) != 1:
            raise ProtocolError('Original Preferences window is outside the expected modal context')

        def rect(offset):
            return list(struct.unpack('<iiii', memory.read(window + offset, 16)))

        window_bounds = rect(WIN_RECT)
        origin = window_bounds[:2]

        def bounds(offset):
            if not memory.word(window + offset + WIN_VISIBLE) & 1:
                raise ProtocolError('Declared Audio/Visual preference control is hidden')
            return translate(rect(offset + WIN_RECT), origin)

        def button(offset):
            selected = memory.word(window + offset + 0xA18)
            if selected not in (0, 1):
                raise ProtocolError('Unknown original button selection state')
            return {'native_bounds': bounds(offset), 'selected': bool(selected)}

        buttons = {}
        for index, label in enumerate((*contract.TABS, 'GAMMA CORRECTION')):
            buttons[label] = button(TABS_OFFSET + index * BUTTON_SIZE)
        for index, label in enumerate(('MAIN', 'SFX', 'VOICE', 'MUSIC', None, 'RESTORE DEFAULTS', 'CANCEL', 'OK')):
            if label is not None:
                buttons[label] = button(BOTTOM_BUTTONS_OFFSET + index * BUTTON_SIZE)
        sliders = {}
        for index, label in enumerate(contract.VOLUMES):
            offset = SCROLLS_OFFSET + index * SCROLL_SIZE
            track = bounds(offset)
            minimum, maximum, _, value = struct.unpack('<iiii', memory.read(window + offset + 0xA20, 16))
            if not minimum <= value <= maximum:
                raise ProtocolError('Original audio slider value differs from its own native range')
            sliders[label] = {'native_bounds': track, 'range': [minimum, maximum], 'value': value,
                              'native_thumb_bounds': translate(rect(offset + 0xA4C), track[:2])}
        return {'native_window_bounds': window_bounds, 'buttons': buttons, 'sliders': sliders,
                'checkbox_list': {'native_bounds': bounds(AUDIO_CHECKBOX)}}
    finally:
        memory.close()


def bands(rows, predicate):
    for present, group in groupby(rows, key=predicate):
        if present:
            lines = list(group)
            yield lines[0], lines[-1] + 1


def text(image, box, color, ocr):
    mask = stock.label_mask(image, box, color, ocr)
    if mask is None:
        raise VisionError('Missing original Audio/Visual label ink')
    return consensus([ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                           ocr.Image.Resampling.LANCZOS)) for scale in (4, 7, 8)])


def button_paint(image, pixels, ocr, search, sample_x):
    left, top, right, bottom = search
    controls = {}
    for y1, y2 in bands(range(top, bottom), lambda y: pixels[sample_x, y] in spatial.CONTROL_FILL):
        if y2 - y1 < 10:
            continue
        observed = spatial.measure_bounds(image, (left, y1, right, y2), lambda p: p in spatial.CONTROL_FILL)
        x1, t1, x2, t2 = observed
        label = text(image, (x1 + 3, t1 + 2, x2 - 3, t2 - 2), (0, 0, 0), ocr)
        if label in controls:
            raise VisionError('Ambiguous painted Audio/Visual button label')
        controls[label] = {'painted_bounds': observed, 'highlighted': pixels[sample_x, t1 + 5] in SELECTED_FACE}
    return controls


def checkbox_paint(image, pixels, vision):
    rows = []
    for top, bottom in bands(range(160, 355), lambda y: any(pixels[x, y] == TEXT for x in range(440, 875))):
        box = (440, top, 875, bottom)
        middle = (top + bottom - 1) // 2
        rows.append({'label': text(image, box, TEXT, vision.vision),
                     'label_glyphs': spatial.measure_bounds(image, box, lambda pixel: pixel == TEXT),
                     'checkbox_paint': spatial.measure_bounds(image, (418, middle - 10, 437, middle + 11),
                                                             lambda pixel: pixel in CHECKBOX_PAINT),
                     'checked': vision.preference(image, middle)})
    return rows


def measure_panel(frame, panel, vision):
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise VisionError('Original screenshot is outside the declared Audio/Visual viewport')
        image = png.convert('RGB')
        pixels = image.load()
        left = button_paint(image, pixels, vision.vision, (185, 148, 415, 536), 201)
        volume = button_paint(image, pixels, vision.vision, (416, 435, 544, 528), 427)
        if set(left) != set(contract.TABS + contract.ACTIONS):
            raise VisionError('Incomplete original preferences tabs or actions')
        for key, observed in left.items():
            native = panel['buttons'][key]
            if key in contract.TABS and observed['highlighted'] != native['selected']:
                raise VisionError('Painted preferences tab and native selection disagree')
            native.update(observed)
        for key in contract.VOLUMES:
            native = panel['buttons'][key]
            label = key + (' ON' if native['selected'] else ' OFF')
            if label not in volume:
                raise VisionError(f'Original {key} audio toggle paint and native state disagree')
            observed = volume.pop(label)
            native.update(observed, label=label)
            top = observed['painted_bounds'][1] - 2
            panel['sliders'][key]['painted_thumb_bounds'] = spatial.measure_bounds(
                image, (565, top, 851, top + 20), lambda pixel: pixel in THUMB_PAINT)
        if volume:
            raise VisionError('Unexpected original audio toggle palette')
        panel['checkbox_list']['rows'] = checkbox_paint(image, pixels, vision)
    return panel


def observe(driver, frame, vision, action, world):
    deadline = time.monotonic() + 45
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if STARTUP.native(driver) != world:
            raise ProtocolError('Original all-faction world changed during Audio/Visual preferences')
        try:
            panel = read_native(driver)
            if bool(panel) != (action in contract.ACTIVE):
                raise VisionError('Original Audio/Visual window mount has not settled')
            if panel is not None:
                panel = measure_panel(frame, panel, vision)
                rows = panel['checkbox_list']['rows']
                if not rows or rows[-1]['checked'] != (action == 'toggle-blinks'):
                    raise VisionError('Original Whole Unit Blinks state has not settled')
            point = {'action': action, 'panel': panel}
            if point == previous:
                return point
            previous = point
        except VisionError as error:
            last_error = error
            previous = None
        time.sleep(.3)
    raise ProtocolError(f'Audio/Visual geometry did not settle after {action}: {last_error}')


def click_center(driver, rect):
    x1, y1, x2, y2 = rect
    driver.click((x1 + x2) // 2, (y1 + y2) // 2)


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
            if action in ('open', 'reopen'):
                STARTUP.base.raw_key(driver, 'ctrl+i')
            elif action == 'toggle-blinks':
                rows = trace[-1]['panel']['checkbox_list']['rows']
                target, = [row for row in rows if row['label'] == 'WHOLE UNIT BLINKS.']
                click_center(driver, target['checkbox_paint'])
            elif action == 'cancel':
                click_center(driver, trace[-1]['panel']['buttons']['CANCEL']['painted_bounds'])
            else:
                STARTUP.base.raw_key(driver, 'Escape')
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
        raise ProtocolError('Undeclared original Audio/Visual location input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='audio-visual-', dir=args.artifacts))
    print(f'Original Audio/Visual location artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Audio/Visual observer changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Preferences native bounds, visible control pixels and pending checkbox state.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Audio/Visual geometry failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
