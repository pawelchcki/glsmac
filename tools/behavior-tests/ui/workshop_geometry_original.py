#!/usr/bin/env python3
"""Capture original Workshop native rectangles and independent painted bounds."""

import argparse
from collections import defaultdict, deque
import hashlib
from itertools import groupby, pairwise
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import workshop_geometry_contract as geometry
from ui import workshop_trace_original as stock
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/design-workshop-geometry.json'
CONTRACT = DIRECTORY / 'design-workshop-geometry.md'
STARTUP = stock.startup
WINDOW_CLIENT = 0x13C
WINDOW_SURFACE = 0x15C
CONTROL_OFFSETS = {
    'chassis': 0xAAC, 'weapon-slot': 0xABC, 'armor': 0xACC,
    'reactor': 0xADC, 'ability-1': 0xAEC, 'ability-2': 0xAFC,
    'retire': 0xB4C, 'apply': 0xB5C,
    'done': 0xB8C, 'rename': 0xB9C, 'obsolete': 0xBAC, 'upgrade': 0xBBC, 'cancel': 0xBCC,
}
CARD_BORDER = (35, 59, 34)
BUTTON_PAINT = {(103, 91, 181), (28, 80, 99)}


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode())
    for path in (Path(__file__), Path(geometry.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_bounds(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        window = memory.address(stock.DESIGN_WINDOW)
        if not memory.word(window + stock.WINDOW_STATE) & 1:
            raise ProtocolError('Original Workshop rectangle owner is no longer visible')

        def rect(offset):
            return list(struct.unpack('<iiii', memory.read(window + offset, 16)))

        bounds = {'client_bounds': rect(WINDOW_CLIENT), 'local_surface': rect(WINDOW_SURFACE)}
        return bounds, {role: rect(offset) for role, offset in CONTROL_OFFSETS.items()}
    finally:
        memory.close()


def painted_cards(pixels):
    rows = defaultdict(list)
    # Search a broad part of the rendered image, independent of the live native
    # coordinates. The horizontal segments omit two decorative corner pixels.
    for y in range(150, 470):
        for hit, segment in groupby(range(170, 860), key=lambda x: pixels[x, y] == CARD_BORDER):
            xs = list(segment)
            if hit and 100 <= len(xs) <= 108:
                rows[xs[0] - 1, xs[-1] + 1].append(y)
    cards = set()
    for (left, right), edges in rows.items():
        for top, bottom in pairwise(edges):
            if (70 <= bottom - top <= 100
                    and all(pixels[left, y] == pixels[right, y] == CARD_BORDER for y in range(top + 1, bottom))):
                cards.add((left, top, right + 1, bottom + 1))
    return cards


def painted_buttons(image, pixels, ocr):
    pending = {(x, y) for y in range(470, 540) for x in range(180, 845) if pixels[x, y] in BUTTON_PAINT}
    buttons = {}
    while pending:
        start = pending.pop()
        queue = deque([start])
        component = [start]
        while queue:
            x, y = queue.popleft()
            for point in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if point in pending:
                    pending.remove(point)
                    queue.append(point)
                    component.append(point)
        if len(component) <= 500:
            continue
        xs, ys = zip(*component, strict=True)
        left, top, right, bottom = min(xs), min(ys), max(xs) + 1, max(ys) + 1
        interior = (left + 3, top + 2, right - 3, bottom - 2)
        label = stock.read_label(stock.label_mask(image, interior, (0, 0, 0), ocr), ocr).lower()
        if label not in geometry.BUTTONS or label in buttons:
            raise VisionError(f'Unexpected painted Workshop action {label!r}')
        buttons[label] = [left, top, right, bottom]
    return buttons


def measure_open(driver, frame, vision):
    window, native = native_bounds(driver)
    x, y, _, _ = window['client_bounds']
    with vision.Image.open(frame) as source:
        image = source.convert('RGB')
        pixels = image.load()
        cards = painted_cards(pixels)
        buttons = painted_buttons(image, pixels, vision.vision)
    if len(cards) != len(geometry.CARDS) or buttons.keys() != geometry.BUTTONS:
        raise VisionError('Rendered Workshop is missing declared control bounds')
    observations = {}
    for role, local_bounds in native.items():
        client_bounds = geometry.translate_rect(local_bounds, x, y)
        if role in geometry.CARDS:
            frame_bounds = tuple(geometry.card_frame(client_bounds))
            if frame_bounds not in cards:
                raise VisionError(f'Native Workshop {role} does not align with a rendered border')
            cards.remove(frame_bounds)
            painted_bounds = list(frame_bounds)
        else:
            painted_bounds = buttons[role]
            if painted_bounds != client_bounds:
                raise VisionError(f'Native Workshop {role} does not align with the rendered button')
        observations[role] = {'local_bounds': local_bounds, 'client_bounds': client_bounds,
                              'painted_bounds': painted_bounds}
    return window, observations


def checkpoint(driver, frame, vision, action, world, prior=None):
    open_ = action in geometry.OPEN_STEPS
    deadline = time.monotonic() + 30
    previous_geometry = None
    last_error = None
    while time.monotonic() < deadline:
        current = stock.observe(driver, frame, int(open_), vision, previous_state=prior)
        if current['world'] != world:
            raise ProtocolError('Original all-player world changed during Workshop layout capture')
        if not open_:
            return current, {'action': action, 'window': None, 'controls': {}}
        try:
            window, controls = measure_open(driver, frame, vision)
        except VisionError as error:
            previous_geometry = None
            last_error = error
            continue
        point = {'action': action, 'window': window, 'controls': controls}
        if point == previous_geometry:
            return current, point
        previous_geometry = point
    raise ProtocolError(f'Original Workshop geometry did not settle at {action}: {last_error}')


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
        STARTUP.setup(driver, observer, vision, directory, case['input']['fixture']['reference_rng_seed'])
        frame = directory / 'initial.png'
        state = stock.observe(driver, frame, 0, vision)
        world = state['world']
        points = [{'action': 'initial', 'window': None, 'controls': {}}]
        for action in case['input']['actions']:
            if action == 'select-stock-formers':
                driver.click(*stock.contract.ACTIONS[action])
            else:
                key = 'u' if action in ('open', 'reopen') else 'Escape'
                STARTUP.base.raw_key(driver, key)
            state, point = checkpoint(driver, directory / f'{action}.png', vision, action, world, state)
            points.append(point)
        output = {'viewport': geometry.VIEWPORT, 'space': 'client-pixels', 'trace': points}
        geometry.validate_output(output)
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
        raise ProtocolError('Undeclared original Workshop geometry input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='workshop-bounds-', dir=args.artifacts))
    print(f'Original Workshop geometry artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Workshop geometry recorder changed during capture')
    write_response(dict(metadata, contract=geometry.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(STARTUP.base.arid_map()).hexdigest(),
                        observation='Native Workshop geometry checked against separately measured Xvfb pixels.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Workshop geometry trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
