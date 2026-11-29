#!/usr/bin/env python3
"""Record an original flooded city with and without a preinstalled Pressure Dome."""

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
from state_trace import flooded_city_contract as contract, flooded_city_win as guest
from state_trace import ecology_compute_original as ecology, original, sea_level_turn_original as rising
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'flooded_city_win.py'
bloom = rising.bloom


def fingerprint():
    digest = hashlib.sha256((rising.fingerprint() + ecology.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, DIRECTORY / 'flooded-city-contract.md'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class FloodDriver(rising.SeaLevelDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_city(driver, fixture):
    memory = original.NativeMemory(driver)
    try:
        city = memory.address(guest.CITY)
        x, y = fixture['city_tile']
        map_ptr = memory.image_word(rising.guest.MAP_POINTER)
        tile = map_ptr + rising.guest.MAP_STRIDE * (20 * y + x // 2)
        facility = city + guest.FACILITY_OFFSET + guest.DOME // 8
        if (struct.unpack('<hhBxB', memory.read(city, 7)) != (19, 67, 1, 1)
                or memory.read(city + 60, 4) != bytes(4)
                or memory.read(city + guest.FACILITY_OFFSET, 12) != bytes([2]) + bytes(11)
                or memory.read(tile, 2) != bytes((96, 64))):
            raise ProtocolError('Original coastal city fixture missed its stock first city')
        fields = [(city + 6, bytes([fixture['population']])), (city + 60, struct.pack('<i', fixture['nutrients'])),
                  (tile + 1, bytes([fixture['city_contour']]))]
        if fixture['pressure_dome_preinstalled']:
            fields.append((facility, bytes([1 << (guest.DOME % 8)])))
        with Path(memory.file.name).open('r+b', buffering=0) as file:
            for address, payload in fields:
                if os.pwrite(file.fileno(), payload, address) != len(payload) or memory.read(address, len(payload)) != payload:
                    raise ProtocolError('Original coastal city fixture failed exact native readback')
    finally:
        memory.close()


def settled_hud(image, vision):
    glyph = bloom.glyph
    return rising.viewport({
        'mission-year': glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), bloom.TEAL),
        'city-tile': glyph(image, vision, '(19,67)', (185, 676, 236, 697), bloom.GREEN, compact=True),
        'terrain': glyph(image, vision, 'OCEAN SHELF', (145, 621, 236, 639), bloom.GREEN),
        'depth': glyph(image, vision, 'DEPTH: 13M', (145, 637, 238, 652), bloom.GREEN),
    })


def city_paint(image, vision, population):
    region = (396, 585, 633, 618)
    title = text(image, region, (16, 228, 0), vision.vision).replace('’', "'")
    if title != "GAIA'S LANDING":
        raise VisionError('Original flooded city title differs from the native selected city')
    glyph = bloom.glyph
    elements = {
        'city-name': {'label': title, 'bounds': bounds(image, region, {(16, 228, 0)}), 'measurement': 'glyph-pixels'},
        'pressure-dome': glyph(image, vision, 'PRESSURE DOME', (718, 123, 845, 138), (59, 111, 128)),
        'nutrient-intake-and-consumption': glyph(image, vision, {3: '003-006', 6: '003-012'}[population],
                                               (452, 331, 511, 347), bloom.GREEN, compact=True),
    }
    rim = (235, 235, 216)
    portraits = []
    for index in range(7):
        left = 266 + 48 * index
        region = (left, 626, left + 44, 679)
        if rim in set(image.crop(region).getdata()):
            portraits.append({'ordinal': index, 'bounds': bounds(image, region, {rim}),
                              'measurement': 'painted-portrait-border'})
    if [portrait['ordinal'] for portrait in portraits] != list(range(population)):
        raise VisionError('Original flooded city portraits do not match the settled native population')
    return dict(rising.viewport(elements), portraits=portraits)


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = FloodDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held, initial_tiles = rising.snapshot(driver)
        frames = {'held': (held, initial_tiles)}
        stage_city(driver, fixture)
        rising.stage(driver, fixture['initial_progress'])
        frames['prepared'] = rising.snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        paint = rising.frame(driver, vision, directory / 'sea-rise-warning.png', lambda image: rising.warning(image, vision))
        warned, warning_tiles = rising.snapshot(driver)
        warned['sea_level_presentation'] = paint
        frames['sea-rise-warning'] = warned, warning_tiles
        driver.click(510, 430)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        paint = rising.frame(driver, vision, directory / 'settled-map.png', lambda image: settled_hud(image, vision))
        settled, settled_tiles = rising.snapshot(driver)
        settled['sea_level_presentation'] = paint
        frames['settled-map'] = settled, settled_tiles
        population = contract.city(settled)['population']
        for control in ((60, 540), (25, 376), (280, 570)):
            driver.click(*control)
        rising.frame(driver, vision, directory / 'operations.png',
                     lambda image: vision.require_text(image, (190, 5, 834, 30), 'BASE OPERATIONS') or True)
        ecology.ui.double_click(driver, 300, 75)
        painted = rising.frame(driver, vision, directory / 'city.png', lambda image: city_paint(image, vision, population))
        city, city_tiles = rising.snapshot(driver)
        city['city_presentation'] = painted
        frames['city-open'] = city, city_tiles
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = rising.contract.terrain(initial_tiles, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['flooded_city_trace'] = contract.normalize(points, fixture, events)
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
        raise ProtocolError('Undeclared original flooded-city turn input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original flooded-city pair changed its runtime or map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original flooded-city recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original flooded-city capture failed: {error}', file=sys.stderr)
        raise
