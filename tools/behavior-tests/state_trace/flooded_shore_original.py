#!/usr/bin/env python3
"""Record original farm, road and Scout Patrol outcomes during a sea rise."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import flooded_shore_contract as contract, original, sea_level_turn_original as rising
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import workshop_production_original as selection
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'flooded_shore_win.py'
bloom = rising.bloom


def fingerprint():
    digest = hashlib.sha256((rising.fingerprint() + selection.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, DIRECTORY / 'flooded-shore-contract.md'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ShoreDriver(rising.SeaLevelDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def shoreline_map():
    data = bytearray(original.base.arid_map())
    x, y = contract.SHORE
    offset = rising.maps.MAP_RECORD_START + rising.guest.MAP_STRIDE * (20 * y + x // 2)
    if data[offset + 1] != 64:
        raise ProtocolError('Original occupied shore source contour differs')
    data[offset + 1] = 60
    item_flags = struct.unpack_from('<I', data, offset + 8)[0]
    struct.pack_into('<I', data, offset + 8, item_flags | contract.FARM_AND_ROAD)
    return bytes(data)


def move_scout(driver):
    original.base.raw_key(driver, 'KP_Right')
    end = time.monotonic() + 20
    while time.monotonic() < end and driver.process.poll() is None:
        raw = original.native(driver)
        owned = [unit for unit in raw['units'] if unit['owner'] == 1]
        if (raw['turn'] == 1 and len(owned) == 1
                and [owned[0]['x'], owned[0]['y']] == contract.SHORE and owned[0]['prototype_id'] == 2):
            return
        time.sleep(.2)
    raise ProtocolError('Original east move did not place the Scout Patrol on the declared shore')


def hud(image, vision, flooded):
    glyph = bloom.glyph
    elements = {
        'mission-year': glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), bloom.TEAL),
    }
    for key, label, region, color, compact in contract.HUD[flooded]:
        elements[key] = glyph(image, vision, label, region, color, compact=compact)
    return rising.viewport(elements)


def selected_shore(driver, flooded):
    state, tiles = rising.snapshot(driver, selected=flooded)
    memory = original.NativeMemory(driver)
    try:
        mode = memory.image_word(selection.MAP_MODE, signed=True)
        native_slot = memory.image_word(selection.MAP_SELECTION, signed=True)
    finally:
        memory.close()
    if flooded:
        if (mode, native_slot) != (0, -1):
            raise ProtocolError('Original flooded shore did not enter empty tile view')
        state['shore_selection'] = {'tile': contract.SHORE, 'view': 'tile', 'unit_slot': None}
    else:
        scout, = [unit for unit in state['units'] if unit['owner'] == 'player:1']
        if (mode, native_slot, scout['x'], scout['y']) != (1, scout['native_slot'], *contract.SHORE):
            raise ProtocolError('Original occupied shore did not select the retained Scout Patrol')
        state['shore_selection'] = {'tile': contract.SHORE, 'view': 'unit', 'unit_slot': native_slot}
    return state, tiles


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    progress = fixture['initial_progress']
    flooded = progress == 19
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = ShoreDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = shoreline_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        stock, initial_tiles = rising.snapshot(driver)
        frames = {'first-city': (stock, initial_tiles)}
        move_scout(driver)
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        frames['held-on-shore'] = rising.snapshot(driver)
        rising.stage(driver, progress)
        frames['prepared'] = rising.snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        if flooded:
            paint = rising.frame(driver, vision, directory / 'sea-rise-warning.png', lambda image: rising.warning(image, vision))
            state, tiles = rising.snapshot(driver)
            state['sea_level_presentation'] = paint
            frames['sea-rise-warning'] = state, tiles
            driver.click(510, 430)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        frames['settled-map'] = rising.snapshot(driver)
        driver.click(624, 312)
        paint = rising.frame(driver, vision, directory / 'picked.png', lambda image: hud(image, vision, flooded))
        state, tiles = selected_shore(driver, flooded)
        state['sea_level_presentation'] = paint
        frames['selected-shore'] = state, tiles
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = rising.contract.terrain(initial_tiles, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['flooded_shore_trace'] = contract.normalize(points, fixture, events)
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
        raise ProtocolError('Undeclared original occupied-shore sea-rise input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original occupied-shore pair changed its runtime or map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original occupied-shore recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original occupied-shore capture failed: {error}', file=sys.stderr)
        raise
