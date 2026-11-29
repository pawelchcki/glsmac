#!/usr/bin/env python3
"""Record original sea-level fall and the emergence of three shelf tiles."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original, sea_level_fall_contract as contract, sea_level_turn_original as rising
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import bounds
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'sea_level_fall_win.py'
guest, bloom = rising.guest, rising.bloom


def fingerprint():
    digest = hashlib.sha256(rising.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, DIRECTORY / 'sea-level-fall-contract.md'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SeaFallDriver(rising.SeaLevelDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        launch = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        launch.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(launch, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def shelf_map():
    data = bytearray(original.base.arid_map())
    for x, y in guest.TILES[:3]:
        position = rising.maps.MAP_RECORD_START + guest.MAP_STRIDE * (20 * y + x // 2)
        if data[position + 1] != 64:
            raise ProtocolError('Original shelf fixture source contour differs')
        data[position:position + 2] = bytes((64, 59))
    return bytes(data)


def stage(driver, progress):
    memory = original.NativeMemory(driver)
    try:
        start = memory.address(guest.CLIMATE_BASE)
        if (memory.read(start, 16) != bytes(16) or memory.image_word(guest.SEA_LEVEL, signed=True) != 0
                or memory.image_word(guest.SHORE_THRESHOLD) != 60 or progress not in (18, 19)):
            raise ProtocolError('Original falling-sea input missed the stock idle schedule')
        payload = struct.pack('<4i', 1, 20, progress, -1)
        with Path(memory.file.name).open('r+b', buffering=0) as file:
            if os.pwrite(file.fileno(), payload, start) != len(payload) or memory.read(start, len(payload)) != payload:
                raise ProtocolError('Original falling-sea schedule input did not read back exactly')
    finally:
        memory.close()


def warning(image, vision):
    glyph = bloom.glyph
    return rising.viewport({
        'caption': glyph(image, vision, 'CHIEF PLANETOLOGIST', (397, 260, 625, 282), bloom.BLUE),
        'message': glyph(image, vision, contract.WARNING, (383, 286, 781, 310), bloom.BLUE),
        'ok': {'label': 'OK', 'bounds': bounds(image, (175, 416, 852, 449), spatial.CONTROL_FILL),
               'glyph_bounds': glyph(image, vision, 'OK', (491, 423, 529, 441), (0, 0, 0))['bounds'],
               'measurement': 'painted-control'},
        'illustration': {'bounds': bounds(image, (175, 284, 379, 410), {(30, 53, 30)}),
                         'measurement': 'painted-illustration-frame'},
    })


def hud(image, vision, falling):
    glyph = bloom.glyph
    elements = {
        'mission-year': glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), bloom.TEAL),
        'tile-coordinates': glyph(image, vision, '(21,67)', (185, 676, 236, 697), bloom.GREEN, compact=True),
    }
    for identity, label, region, color in contract.HUD[falling]:
        elements[identity] = glyph(image, vision, label, region, color)
    return rising.viewport(elements)


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    progress = fixture['initial_progress']
    falling = progress == 19
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = SeaFallDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = shelf_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held, initial_tiles = rising.snapshot(driver)
        frames = {'held': (held, initial_tiles)}
        stage(driver, progress)
        frames['prepared'] = rising.snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        if falling:
            paint = rising.frame(driver, vision, directory / 'sea-fall-warning.png', lambda image: warning(image, vision))
            state, tiles = rising.snapshot(driver)
            state['sea_level_presentation'] = paint
            frames['sea-fall-warning'] = state, tiles
            driver.click(510, 430)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        frames['settled-map'] = rising.snapshot(driver)
        driver.click(624, 312)
        paint = rising.frame(driver, vision, directory / 'picked.png', lambda image: hud(image, vision, falling))
        state, tiles = rising.snapshot(driver, selected=True)
        state['sea_level_presentation'] = paint
        frames['selected-lowland'] = state, tiles
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = contract.terrain(initial_tiles, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['sea_level_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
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
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original falling-sea turn input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original falling-sea pair changed its runtime or shelf map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original falling-sea recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original falling-sea capture failed: {error}', file=sys.stderr)
        raise
