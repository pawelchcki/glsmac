#!/usr/bin/env python3
"""Record original sea fall beneath a loaded Transport and its Scout's release."""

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
from state_trace import cargo_sea_fall_contract as contract, original, sea_level_fall_original as falling
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import workshop_production_original as selection, workshop_transport_cargo_original as cargo
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'cargo_sea_fall_win.py'
rising = falling.rising
guest, bloom = falling.guest, falling.bloom


def fingerprint():
    digest = hashlib.sha256((falling.fingerprint() + cargo.fingerprint() + selection.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, DIRECTORY / 'cargo-sea-fall-contract.md'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CargoFallDriver(rising.SeaLevelDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage(driver, fixture):
    memory = original.NativeMemory(driver)
    try:
        x, y = contract.SHORE
        tile = memory.image_word(guest.MAP_POINTER) + guest.MAP_STRIDE * (20 * y + x // 2)
        original_contour, prepared_contour = fixture['contour_before'], fixture['contour_prepared']
        altitude = bytes((72,))
        if memory.read(tile, 2) != altitude + bytes((original_contour,)):
            raise ProtocolError('Original loaded-shelf fixture missed its guarded water-band tile')
        payload = bytes((prepared_contour,))
        with Path(memory.file.name).open('r+b', buffering=0) as file:
            if os.pwrite(file.fileno(), payload, tile + 1) != 1 or memory.read(tile, 2) != altitude + payload:
                raise ProtocolError('Original loaded-shelf contour input did not read back exactly')
    finally:
        memory.close()
    falling.stage(driver, fixture['initial_progress'])


def snapshot(driver):
    state, tiles = rising.snapshot(driver)
    memory = original.NativeMemory(driver)
    try:
        actors = []
        for unit in state['units']:
            if unit['owner'] != contract.GAIANS:
                continue
            slot = unit['native_slot']
            row = memory.read(memory.address(cargo.UNIT_TABLE + slot * cargo.UNIT_STRIDE), cargo.UNIT_STRIDE)
            prototype, = struct.unpack_from('<h', row, 10)
            link, = struct.unpack_from('<h', row, cargo.BOARDING_WORD_OFFSET)
            if row[14] != 1:
                raise ProtocolError('Original cargo vehicle row changed owner during its snapshot')
            actors.append(dict(slot=slot, tile=list(struct.unpack_from('<hh', row)), prototype=prototype,
                               order=row[17], transport_link=link, spent=row[40], damage=row[16]))
        mode, slot = [memory.image_word(flag, signed=True) for flag in (selection.MAP_MODE, selection.MAP_SELECTION)]
        camera = rising.camera
        view = struct.unpack('<3i', memory.read(memory.address(camera.MAP_CONSOLE + camera.CAMERA_FIELDS), 12))
    finally:
        memory.close()
    state['cargo_native'] = {'actors': actors, 'selection': [mode, slot], 'camera': list(view)}
    return state, tiles


def launched_hud(point):
    records = cargo.contract.elements_by_id(point)
    elements = {name: {key: records[name][key] for key in ('label', 'bounds', 'measurement')}
                for name in ('selected-unit', 'cargo', 'tile-terrain', 'tile-coordinates', 'year')}
    return rising.viewport(elements)


def picked_hud(image, vision, lowers):
    glyph = bloom.glyph
    elements = {
        'mission-year': glyph(image, vision, 'MISSION YEAR 2103', (784, 726, 900, 741), bloom.TEAL),
        'coordinates': glyph(image, vision, '(21,67)', (185, 676, 236, 697), bloom.GREEN, compact=True),
        'unit-name': glyph(image, vision, 'SCOUT PATROL', (12, 637, 136, 656), bloom.GREEN),
    }
    for name, label, region, color in contract.HUD[lowers]:
        if name == 'scout-order' and not lowers:
            # The joined RY strokes can read as N in the whole phrase.
            glyph(image, vision, 'SENTRY', (12, 709, 47, 725), color)
            glyph(image, vision, 'BOARD', (51, 709, 98, 725), color)
            observed = glyph(image, vision, 'SENTN/BOARD', region, color)
            elements[name] = dict(observed, label=label)
        else:
            elements[name] = glyph(image, vision, label, region, color)
    return rising.viewport(elements)


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    lowers = fixture['initial_progress'] == 19
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    menu = cargo.menus.glyphs.IngameMenuVision()
    driver = None
    try:
        driver = CargoFallDriver(args.assets, args.wine, directory)
        source = cargo.launch.coastal.prepare_source(driver)
        map_data, _ = cargo.prepare_dock(driver, observer, vision, directory)
        previous = None
        for step in cargo.contract.STEPS[:6]:
            cargo.drive(driver, step, previous)
            previous = cargo.observe(driver, directory / f'{step.action}.png', vision, menu, step)
        launched, initial_tiles = snapshot(driver)
        launched['sea_level_presentation'] = launched_hud(previous)
        frames = {'launch-loaded': (launched, initial_tiles)}

        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        frames['hold-loaded'] = snapshot(driver)
        stage(driver, fixture)
        frames['prepared'] = snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        if lowers:
            notice = rising.frame(driver, vision, directory / 'warning.png', lambda image: falling.warning(image, vision))
            state, tiles = snapshot(driver)
            state['sea_level_presentation'] = notice
            frames['sea-fall-warning'] = state, tiles
            driver.click(510, 430)
        bloom.capture.settled_round(driver, vision, directory, 2103)
        frames['settled-map'] = snapshot(driver)
        driver.click(624, 312)
        paint = rising.frame(driver, vision, directory / 'picked.png', lambda image: picked_hud(image, vision, lowers))
        state, tiles = snapshot(driver)
        state['sea_level_presentation'] = paint
        frames['picked-shore'] = state, tiles

        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = falling.contract.terrain(initial_tiles, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['cargo_sea_fall_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
        menu.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original cargo sea-fall input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original loaded-Transport pair changed its runtime or map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original cargo sea-fall recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original cargo sea-fall capture failed: {error}', file=sys.stderr)
        raise
