#!/usr/bin/env python3
"""Measure original Workshop roster, preset and nested weapon-picker pixels."""

import argparse
import hashlib
from itertools import groupby, pairwise
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from ui import spatial, workshop_nested_locations_contract as contract
from ui import workshop_trace_original as stock
from ui.vision import VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/design-workshop-nested-locations.json'
CONTRACT = DIRECTORY / 'design-workshop-nested-locations.md'
STARTUP = stock.startup
FRAME = frozenset(((35, 59, 34), (73, 108, 61)))
PRESET_FILL = frozenset(((103, 91, 181), (28, 80, 99)))
ROSTER_GLYPH = (77, 156, 176)


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), Path(spatial.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def runs(values, foreground, length):
    for hit, group in groupby(values, key=foreground):
        segment = list(group)
        if hit and length[0] <= len(segment) <= length[1]:
            yield segment[0], segment[-1] + 1


def first_row(pixels, x_range, y_range, colors, width, columns):
    for y in y_range:
        spans = list(runs(x_range, lambda x: pixels[x, y] in colors, width))
        if len(spans) == columns:
            return y, spans
    raise VisionError('Original Workshop row has no complete painted column runs')


def measure_glyph(image, box, color):
    left, top, right, bottom = box
    pixels = image.load()
    if not any(pixels[x, y] == color for y in range(top, bottom) for x in range(left, right)):
        return None
    return spatial.measure_bounds(image, box, lambda pixel: pixel == color)


def element(row, column, bounds, measurement, glyph, **extra):
    return {'row': row, 'column': column, 'bounds': bounds, 'measurement': measurement,
            'glyph_bounds': glyph, 'glyph_measurement': 'glyph-pixels' if glyph else None, **extra}


def roster_cells(image, pixels):
    top, columns = first_row(pixels, range(20, 748), range(702, 715), FRAME, (66, 70), 10)
    cells = []
    for column, (left, right) in enumerate(columns):
        bounds = spatial.measure_bounds(image, (left - 1, top, right + 1, 757), lambda pixel: pixel in FRAME)
        glyph = measure_glyph(image, (left, top + 1, right, top + 24), ROSTER_GLYPH)
        cells.append(element(0, column, bounds, 'painted-frame', glyph,
                             highlighted=pixels[left, top] == spatial.FRAME_GREEN))
    return cells


def preset_buttons(image, pixels, ocr):
    top, columns = first_row(pixels, range(783, 1015), range(580, 610), PRESET_FILL, (108, 114), 2)
    buttons = []
    for column, (left, right) in enumerate(columns):
        segments = runs(range(top, 760), lambda y: pixels[left + 1, y] in PRESET_FILL, (12, 25))
        for row, (upper, lower) in enumerate(segments):
            bounds = spatial.measure_bounds(image, (left - 2, upper, right + 2, lower),
                                            lambda pixel: pixel in PRESET_FILL)
            x1, y1, x2, y2 = bounds
            label_box = (x1 + 3, y1 + 2, x2 - 3, y2 - 2)
            glyph = measure_glyph(image, label_box, (0, 0, 0))
            mask = stock.label_mask(image, label_box, (0, 0, 0), ocr)
            if mask is None:
                raise VisionError('Original Workshop preset label has no glyphs')
            label = consensus([ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                                   ocr.Image.Resampling.LANCZOS)) for scale in (3, 4, 5)])
            buttons.append(element(row, column, bounds, 'painted-control', glyph, label=label))
    return sorted(buttons, key=lambda item: (item['row'], item['column']))


def picker_cells(image, pixels, rendered):
    earliest, columns = first_row(pixels, range(235, 785), range(165, 180), FRAME, (100, 108), 5)
    tops = [y for y in range(earliest, 520) if all(
        sum(pixels[x, y] in FRAME for x in range(left, right)) >= right - left - 5
        and pixels[left - 1, y + 1] in FRAME and pixels[right, y + 1] in FRAME
        for left, right in columns
    )]
    if len(tops) != 4:
        raise VisionError('Original Weapon picker lacks its observed 4-by-5 frame layout')
    cells = []
    labelled = {(cell['row'], cell['column']) for cell in rendered['labelled_picker_cells']}
    for row, (top, next_top) in enumerate(pairwise([*tops, 546])):
        for column, (left, right) in enumerate(columns):
            # The bottom HUD overlays some frame pixels in the last row. Use
            # actual surviving side pixels or long horizontal border fragments.
            edge_rows = [y for y in range(top + 1, next_top) if (
                pixels[left - 1, y] in FRAME or pixels[right, y] in FRAME
                or any(runs(range(left, right), lambda x: pixels[x, y] in FRAME, (24, right - left)))
            )]
            if not edge_rows:
                raise VisionError('Original Weapon picker cell has no painted edges')
            bounds = [left - 1, top, right + 1, edge_rows[-1] + 1]
            glyph = measure_glyph(image, (left + 3, top + 1, right - 3, top + 24), stock.PICKER_LABEL)
            if bool(glyph) != ((row, column) in labelled):
                raise VisionError('Original Weapon picker label occupancy changed before geometry read')
            cells.append(element(row, column, bounds, 'visible-painted-frame', glyph,
                                 highlighted=pixels[left, top] == spatial.FRAME_GREEN))
    return cells


def locate(frame, state, vision, action):
    modal = state['modal_state']
    record = {'action': action, 'modal_state': modal, 'roster': [], 'presets': [], 'weapon_picker': []}
    if not modal:
        return record
    with vision.Image.open(frame) as png:
        image = png.convert('RGB')
        pixels = image.load()
        record['roster'] = roster_cells(image, pixels)
        record['presets'] = preset_buttons(image, pixels, vision.vision)
        if modal == 2:
            record['weapon_picker'] = picker_cells(image, pixels, state['render'])
    return record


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
        previous = stock.observe(driver, frame, 0, vision)
        world = previous['world']
        points = [locate(frame, previous, vision, 'initial')]
        for action, modal in zip(contract.STEPS[1:], contract.PANELS[1:], strict=True):
            control = 'Escape' if action == 'close' else stock.contract.ACTIONS[action]
            if isinstance(control, str):
                STARTUP.base.raw_key(driver, control)
            else:
                driver.click(*control)
            frame = directory / f'{action}.png'
            current = stock.observe(driver, frame, modal, vision, previous_state=previous)
            if current['world'] != world:
                raise ProtocolError('Original all-player world changed during Workshop locations')
            points.append(locate(frame, current, vision, action))
            previous = current
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': points}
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
        raise ProtocolError('Undeclared original Workshop nested location input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='workshop-nested-', dir=args.artifacts))
    print(f'Original Workshop nested location artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original nested Workshop observer changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(STARTUP.base.arid_map()).hexdigest(),
                        observation='Original screenshot pixel bounds and highlights with native Workshop modal and world guards.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original nested Workshop trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
