#!/usr/bin/env python3
"""Record original worked-tile mineral production and ecological damage computation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_city_growth_contract as growth_contract, ai_city_growth_original as growth
from state_trace import ai_facility_maintenance_original as facilities, ai_opening_original as opening
from state_trace import ai_rival_expansion_stock_original as stock, ecology_bloom_original as bloom
from state_trace import ecology_compute_contract as contract, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import production_stock_original as ui, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ecology_compute_win.py'
CONTRACT_DOC = DIRECTORY / 'ecology-compute-contract.md'
CITY, GAIANS = bloom.production.BASE_TABLE, 'player:1'


def fingerprint():
    digest = hashlib.sha256((bloom.fingerprint() + growth.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, CONTRACT_DOC, contract.SOURCE, contract.CASES, Path(ui.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ComputeDriver(bloom.EcologyDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage(driver, fixture):
    memory = original.NativeMemory(driver)
    try:
        address = memory.address(CITY)
        offsets = growth.read_tile_offsets(memory)
        loaded = memory.image_word(bloom.locations.MAP_TILE_POINTER)
        base = memory.read(address, growth.BASE_STRIDE)
        facility_slice = slice(facilities.FACILITY_OFFSET, facilities.FACILITY_OFFSET + facilities.FACILITY_LENGTH)
        if (growth_contract.decode_base(base)['population'] != 1 or struct.unpack_from('<hhB', base) != (19, 67, 1)
                or base[facility_slice] != b'\x02' + bytes(11)
                or struct.unpack_from('<i', base, bloom.DAMAGE_OFFSET)[0] != 0
                or offsets[0] != (0, 0) or len(set(offsets)) != growth.CITY_TILE_COUNT):
            raise ProtocolError('Original mineral production fixture missed the settled original first city')
        installed = contract.installed(fixture)
        facility_bits = sum(1 << facility for facility in installed).to_bytes(facilities.FACILITY_LENGTH, 'little')
        writes = [(address + 6, bytes([fixture['population']])), (address + facility_slice.start, facility_bits)]
        for bit, (dx, dy) in enumerate(offsets):
            x, y = 19 + dx, 67 + dy
            tile = loaded + bloom.locations.MAP_RECORD_BYTES * (20 * y + x // 2)
            climate, owner, items = struct.unpack('<B6xbI', memory.read(tile, 12))
            if climate not in (96, 97) or owner != 1 or items & contract.TERRAIN_BITS:
                raise ProtocolError('Original prepared region differs from the stock Gaian radius')
            if bit in fixture['farm_bits']:
                writes.append((tile, bytes([contract.RAINY_CLIMATE])))
                items |= contract.FARM_ITEMS
            else:
                items |= contract.BOREHOLE_ITEMS
            writes.append((tile + 8, struct.pack('<I', items)))
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            for field, value in writes:
                if os.pwrite(writer.fileno(), value, field) != len(value) or memory.read(field, len(value)) != value:
                    raise ProtocolError('Original mineral production fixture did not read back exactly')
    finally:
        memory.close()


def snapshot(driver):
    raw = original.native(driver)
    world, census = bloom.state_snapshot(driver, raw)
    memory = original.NativeMemory(driver)
    try:
        city = growth_contract.decode_base(memory.read(memory.address(CITY), growth.BASE_STRIDE))
        offsets = growth.read_tile_offsets(memory)
    finally:
        memory.close()
    own, = [row for row in world['bases'] if row['owner'] == GAIANS]
    if ((city['x'], city['y'], city['owner'], city['population'], city['mask'])
            != (own['x'], own['y'], 1, own['population'], own['worked_tile_mask'])):
        raise ProtocolError('Original city resource sample does not match the all-player world')
    if len(offsets) != 21 or len(set(offsets)) != len(offsets):
        raise ProtocolError('Original city work radius changed')
    by_tile = {tuple(tile[1:3]): tile for tile in census}
    radius = [by_tile[(city['x'] + dx, city['y'] + dy)] for dx, dy in offsets]
    world['mineral_ecology_city'] = {
        'base': own['id'], 'resources': city,
        'tiles': [{'bit': bit, 'tile': row[1:3], 'climate': row[3], 'items': row[9],
                   'worked': bool(city['mask'] & (1 << bit))} for bit, row in enumerate(radius)],
    }
    return world, census


def rendered_city(driver, vision, directory, world):
    for control in ((60, 540), (25, 376), (280, 570)):
        driver.click(*control)
    vision.wait(driver, lambda image: vision.require_text(image, (190, 5, 834, 30), 'BASE OPERATIONS') or True,
                directory / 'base-operations.png', 45)
    ui.double_click(driver, 300, 75)
    frame = directory / 'city.png'
    deadline = time.monotonic() + 25
    error = None
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        try:
            with vision.Image.open(frame) as shot:
                if shot.size != (1024, 768):
                    raise VisionError('Original city damage requires the unscaled viewport')
                image = shot.convert('RGB')
            return paint(image, vision, world)
        except VisionError as caught:
            error = caught
            time.sleep(.2)
    raise VisionError(f'Original Eco-Damage display did not settle: {error}')


def paint(image, vision, world):
    own = world['mineral_ecology_city']
    damage = world['ecology']['cities'][own['base']]['damage']
    city_name = (396, 585, 633, 618)
    title = text(image, city_name, (16, 228, 0), vision.vision).replace('’', "'")
    if title != "GAIA'S LANDING":
        raise VisionError('Original displayed city does not match its native identity')
    elements = {
        'city-name': {'label': title, 'bounds': bounds(image, city_name, {(16, 228, 0)}), 'measurement': 'glyph-pixels'},
        'damage-caption': bloom.glyph(image, vision, 'ECO-DAMAGE:', (181, 486, 262, 501), (88, 140, 44)),
        'damage-value': bloom.glyph(image, vision, str(damage), (262, 486, 283, 501), (88, 140, 44)),
        'mineral-caption': bloom.glyph(image, vision, 'MINERALS', (348, 351, 428, 368), (144, 184, 228)),
    }
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = ComputeDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        stock_state, stock_census = snapshot(driver)
        stage(driver, fixture)
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held, held_census = snapshot(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        settled, final_census = snapshot(driver)
        city_paint = rendered_city(driver, vision, directory, settled)
        opened, opened_census = snapshot(driver)
        opened['ecology_presentation'] = city_paint
        frames = {'stock-city': (stock_state, stock_census), 'prepared': (held, held_census),
                  'settled-2102': (settled, final_census), 'city-eco-damage': (opened, opened_census)}
        checkpoints = []
        for spec in case['input']['checkpoints']:
            state, census = frames[spec['id']]
            state['ecology']['terrain'] = bloom.contract.terrain(stock_census, census)
            checkpoints.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': checkpoints, 'events': events}, indent=2) + '\n')
        opened['ecology_computation_trace'] = contract.normalize(checkpoints, fixture, events)
        output = {'checkpoints': checkpoints}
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
        raise ProtocolError('Undeclared original Eco Damage computation input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    rows = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original ecology computation environments differ')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Eco Damage observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Eco Damage computation capture failed: {error}', file=sys.stderr)
        raise
