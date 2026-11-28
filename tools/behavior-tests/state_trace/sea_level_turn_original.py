#!/usr/bin/env python3
"""Record original sea-level scheduling, map refresh and lowland readout."""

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
from state_trace import ai_rival_pods_original as maps, ecology_bloom_original as bloom, original
from state_trace import rendered_world_original as camera
from state_trace import sea_level_turn_contract as contract, sea_level_turn_win as guest
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import bounds
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'sea_level_turn_win.py'


def fingerprint():
    digest = hashlib.sha256((bloom.fingerprint() + maps.fingerprint() + camera.fingerprint()).encode())
    for path in (Path(__file__), contract.CASES, contract.SOURCE, WINDOWS_HELPER, DIRECTORY / 'sea-level-turn-contract.md'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SeaLevelDriver(bloom.EcologyDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def lowland_map():
    data = bytearray(original.base.arid_map())
    for x, y in guest.TILES[:3]:
        address = maps.MAP_RECORD_START + guest.MAP_STRIDE * (20 * y + x // 2)
        if data[address + 1] != 64:
            raise ProtocolError('Original lowland fixture source contour differs')
        data[address + 1] = 60
    return bytes(data)


def stage(driver, progress):
    memory = original.NativeMemory(driver)
    try:
        start = memory.address(guest.CLIMATE_BASE)
        if (memory.read(start, 16) != bytes(16) or memory.image_word(guest.SEA_LEVEL, signed=True) != 0
                or memory.image_word(guest.SHORE_THRESHOLD) != 60 or progress not in (18, 19)):
            raise ProtocolError('Original scheduled sea-level input missed its idle climate state')
        payload = struct.pack('<4i', 1, 20, progress, 1)
        with Path(memory.file.name).open('r+b', buffering=0) as file:
            if os.pwrite(file.fileno(), payload, start) != len(payload) or memory.read(start, len(payload)) != payload:
                raise ProtocolError('Original sea-level schedule input did not read back exactly')
    finally:
        memory.close()


def snapshot(driver, selected=False):
    state, tiles = bloom.state_snapshot(driver, original.native(driver))
    memory = original.NativeMemory(driver)
    try:
        start = memory.address(guest.CLIMATE_BASE)
        schedule = struct.unpack('<4i', memory.read(start, 16))
        sea_level = memory.image_word(guest.SEA_LEVEL, signed=True)
        climate_level = memory.image_word(guest.CLIMATE_LEVEL, signed=True)
        shoreline = memory.image_word(guest.SHORE_THRESHOLD, signed=True)
        if selected:
            zoom, x, y = struct.unpack('<3i', memory.read(memory.address(camera.MAP_CONSOLE + camera.CAMERA_FIELDS), 12))
            if (zoom, x, y) != (0, *contract.PICKED_TILE):
                raise ProtocolError('Original picked lowland location differs from the native camera target')
            state['picked_tile'] = {'tile': [x, y], 'zoom_factor': zoom}
    finally:
        memory.close()
    by_xy = {tuple(row[1:3]): row for row in tiles}
    state['sea_level'] = dict(zip(guest.CLIMATE_FIELDS, (*schedule, sea_level, climate_level), strict=True))
    state['sea_level']['shoreline_contour_at_zero'] = shoreline
    state['lowland_tiles'] = {'records': [by_xy[xy] for xy in guest.TILES]}
    return state, tiles


def viewport(elements):
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def frame(driver, vision, path, observer):
    def read(image):
        if image.size != (1024, 768):
            raise VisionError('Original sea-level paint needs the unscaled viewport')
        return observer(image.convert('RGB'))
    return vision.wait(driver, read, path, 30)


def warning(image, vision):
    glyph = bloom.glyph
    return viewport({
        'caption': glyph(image, vision, 'CHIEF PLANETOLOGIST', (397, 260, 625, 282), bloom.BLUE),
        'message': glyph(image, vision, contract.WARNING, (383, 286, 781, 310), bloom.BLUE),
        'ok': {'label': 'OK',
               'bounds': bounds(image, (175, 416, 852, 449), spatial.CONTROL_FILL),
               'glyph_bounds': glyph(image, vision, 'OK', (491, 423, 529, 441), (0, 0, 0))['bounds'],
               'measurement': 'painted-control'},
        'illustration': {'bounds': bounds(image, (175, 284, 379, 410), {(30, 53, 30)}),
                         'measurement': 'painted-illustration-frame'},
    })


def hud(image, vision, positive):
    glyph = bloom.glyph
    elements = {
        'mission-year': glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), bloom.TEAL),
        'tile-coordinates': glyph(image, vision, '(21,67)', (185, 676, 236, 697), bloom.GREEN, compact=True),
    }
    for identity, label, region, color in contract.HUD[positive]:
        elements[identity] = glyph(image, vision, label, region, color)
    return viewport(elements)


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    progress = fixture['initial_progress']
    positive = progress == 19
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = SeaLevelDriver(args.assets, args.wine, directory)
        map_dir = driver.work / 'game/maps'
        for entry in map_dir.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = lowland_map()
        (map_dir / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held, initial_tiles = snapshot(driver)
        frames = {'held': (held, initial_tiles)}
        stage(driver, progress)
        frames['prepared'] = snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        if positive:
            paint = frame(driver, vision, directory / 'sea-rise-warning.png', lambda image: warning(image, vision))
            state, tiles = snapshot(driver)
            state['sea_level_presentation'] = paint
            frames['sea-rise-warning'] = state, tiles
            driver.click(510, 430)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        frames['settled-map'] = snapshot(driver)
        driver.click(624, 312)
        paint = frame(driver, vision, directory / 'picked.png', lambda image: hud(image, vision, positive))
        state, tiles = snapshot(driver, selected=True)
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
        raise ProtocolError('Undeclared original sea-level turn input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original sea-level pair changed its runtime or map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original sea-level recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original sea-level capture failed: {error}', file=sys.stderr)
        raise
