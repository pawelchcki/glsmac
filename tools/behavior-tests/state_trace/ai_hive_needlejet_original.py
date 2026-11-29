#!/usr/bin/env python3
"""Trace a stock original Hive Gun Penetrator beside the vacant Gaian capital."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_hive_chopper_original as air
from state_trace import ai_hive_needlejet_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_needlejet_win.py'
ORIGINAL, LOCATIONS, UNITS = air.ORIGINAL, air.LOCATIONS, air.UNITS
LIVE, MAPS = air.LIVE, air.map_census


def fingerprint():
    digest = hashlib.sha256(air.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class NeedlejetDriver(air.ChopperDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def scenario_source(game, bonus):
    if bonus != contract.BONUS:
        raise ProtocolError('Undeclared original Needlejet source bonus')
    path, = [item for item in game.iterdir() if item.is_file() and item.name.lower() == 'hive.txt']
    lines, rows = air.sources.block_rows(path.read_bytes(), bonus['faction'])
    row = rows[1]
    raw = lines[row]
    text = raw.rstrip('\r\n')
    marker = 'TECH, DocLoy,'
    if text.count(marker) != 1 or 'UNIT' in {field.strip() for field in text.split(',')}:
        raise ProtocolError('Original Hive source does not have the expected stock starting row')
    updated = text.replace(marker, f"TECH, DocLoy, TECH, {bonus['starting_technology']},")
    lines[row] = f"{updated.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}" + raw[len(text):]
    data = ''.join(lines).encode('latin1')
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def generated_design(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        candidates = []
        for slot in range(128, 192):
            address = memory.address(air.psi.opening.UNIT_DEFINITIONS + air.psi.PROTOTYPE_STRIDE * slot)
            data = memory.read(address, air.psi.PROTOTYPE_STRIDE)
            if data[0] and tuple(data[36:40]) == contract.RECIPE and struct.unpack_from('<I', data, 32)[0] == 0:
                candidates.append((slot, address))
        if len(candidates) != 1 or candidates[0][0] != contract.DESIGN_SLOT:
            raise ProtocolError('Original Hive does not own one matching engine-generated stock Needlejet recipe')
        slot, address = candidates[0]
        name = memory.text(address)
        model = memory.address(air.designs.CHASSIS_TABLE + air.designs.CHASSIS_STRIDE * contract.RECIPE[0])
        speed, domain = memory.read(model + 72, 2)
        return {'id': slot, 'name': name, 'components': list(contract.RECIPE), 'abilities': 0,
                'chassis_speed': speed, 'domain': domain}
    finally:
        memory.close()


def stage(driver, raw, design):
    if raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7:
        raise ProtocolError('Original Needlejet requires the stock seven-faction opening and extra Hive Scout')
    scout, garrison, carrier = raw['units'][:3]
    if ((scout['runtime_id'], scout['owner'], scout['prototype_id'], [scout['x'], scout['y']], scout['movement_spent'])
            != (0, 1, 2, contract.SITES['scout'], 3)
            or any((unit['owner'], unit['prototype_id'], [unit['x'], unit['y']]) != (2, 2, contract.SITES['hive'])
                   for unit in (garrison, carrier))
            or [unit['runtime_id'] for unit in (garrison, carrier)] != [1, 2]):
        raise ProtocolError('Original Needlejet placement changed the opening actors or actual Scout movement')
    prepared = deepcopy(raw)
    prepared['units'][2].update(x=19, y=69, prototype_id=design['id'], prototype_name=design['name'])
    known = LIVE.native_diplomacy(driver)
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        grid = memory.image_word(LOCATIONS.MAP_TILE_POINTER)
        columns = raw['map']['width'] // 2

        def address(x, y):
            return grid + LOCATIONS.MAP_RECORD_BYTES * (columns * y + x // 2)

        tiles = {label: address(*point) for label, point in contract.SITES.items()}
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                air.placement.wait_private_stop(process)

                def put(where, data):
                    memory.read(where, len(data))
                    if os.pwrite(writer.fileno(), data, where) != len(data) or memory.read(where, len(data)) != data:
                        raise ProtocolError('Original Needlejet fixture failed exact native readback')

                air_tile = memory.read(tiles['air'], LOCATIONS.MAP_RECORD_BYTES)
                city = memory.read(tiles['gaia'], LOCATIONS.MAP_RECORD_BYTES)
                empty = (air_tile[0] >> 5, air_tile[7], air_tile[8] & 3) == (3, 1, 0)
                if (not empty or city[8] & 3 != 1 or memory.read(tiles['scout'] + 8, 1)[0] & 3 != 2
                        or memory.read(tiles['hive'] + 8, 1)[0] & 3 != 3):
                    raise ProtocolError('Original Needlejet vicinity has different land, vacancy or occupancy')
                put(tiles['air'] + 8, struct.pack('<I', memory.word(tiles['air'] + 8) | LOCATIONS.VEHICLE_PRESENT))
                put(tiles['air'] + 2, bytes([(air_tile[2] & 0xF0) | 2]))
                place = memory.address(UNITS.UNIT_TABLE + 2 * UNITS.UNIT_STRIDE)
                put(place, struct.pack('<hh', *contract.SITES['air']))
                put(place + 10, struct.pack('<h', design['id']))
                for label in contract.KNOWN_SITES:
                    flag = tiles[label] + 4
                    if memory.read(flag, 1) != b'\x02':
                        raise ProtocolError('Original Needlejet local tile already has an unexpected visibility mark')
                    put(flag, b'\x06')
                city_visibility = memory.address(UNITS.BASE_TABLE) + MAPS.BASE_VISIBILITY
                scout_visibility = memory.address(UNITS.UNIT_TABLE) + air.ACTOR_VISIBILITY_BYTE
                if (memory.read(city_visibility, 1), memory.read(scout_visibility, 1)) != (b'\x02', b'\x00'):
                    raise ProtocolError('Original Needlejet city or Scout visibility differs before the declared fixture')
                put(city_visibility, b'\x06')
                put(scout_visibility, b'\x04')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    pairs = ((1, 2), (2, 1))
    LIVE.stage_contact(driver, [{'from': a, 'to': b, 'prior_status': 0, 'initial_status': 24} for a, b in pairs])
    for a, b in pairs:
        known['relationships'][f'player:{a}']['status'][b] = 24
    if ORIGINAL.native(driver) != prepared or LIVE.native_diplomacy(driver) != known:
        raise ProtocolError('Original Needlejet fixture changed unrelated native state')
    return carrier['runtime_id']


def snapshot(driver, raw, diplomacy):
    state = MAPS.FIRST.stock.colony_state(driver, deepcopy(raw))
    memory = ORIGINAL.NativeMemory(driver)
    try:
        for actor in state['units']:
            base = memory.address(UNITS.UNIT_TABLE + actor['native_slot'] * UNITS.UNIT_STRIDE)
            actor['visibility_mask'] = memory.read(base + air.ACTOR_VISIBILITY_BYTE, 1)[0]
    finally:
        memory.close()
    grid = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
    index = {tuple(row[1:3]): row for row in grid}
    local = {tuple(xy) for xy in contract.SITES.values()}
    digest = hashlib.sha256(canonical([row for row in grid if tuple(row[1:3]) not in local]).encode()).hexdigest()
    census = MAPS.capture_map(driver, state)
    state.update(design=generated_design(driver), diplomacy=diplomacy,
                 terrain={'tile_count': len(grid), 'outside_sites_sha256': digest,
                          'sites': {key: index[tuple(xy)] for key, xy in contract.SITES.items()},
                          'base_visibility': census['base_visibility']})
    return state


def observe(driver, vision, directory, phase):
    previous, failure = None, None
    timeout = time.monotonic() + 38
    frame = directory / f'{phase}.png'
    turn = 2 if phase == 'settled' else 1
    while time.monotonic() < timeout:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != turn or diplomacy['modal'] or diplomacy['session']:
                raise VisionError('Original Needlejet route has not settled on the expected map')
            with vision.Image.open(frame) as capture:
                paint = air.map_ui.paint(capture.convert('RGB'), vision, 2100 + turn)
            state = snapshot(driver, raw, diplomacy)
            state['presentation'] = {'paint': paint, 'native': air.combat_ui.native_presentation(driver)}
            if state == previous:
                return raw, state
            previous = state
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original Needlejet {phase} did not settle: {failure}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = NeedlejetDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        source = scenario_source(game, fixture['source_bonus'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        ORIGINAL.base.raw_key(driver, 'KP_Right')
        ORIGINAL.timing.hold_units(driver)
        air.COMBAT.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
        points = []
        raw, state, slot = None, None, None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'prepared':
                slot = stage(driver, raw, state['design'])
            elif phase == 'settled':
                driver.arm_after_hold(slot)
                driver.click(*contract.TURN_CONTROL)
            raw, state = observe(driver, vision, directory, phase)
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['needlejet_route'] = contract.normalize(points, fixture, events)
        record = {'checkpoints': points}
        validate_reference_output(record, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), hive_source_sha256=source,
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Needlejet encounter')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='hive-needlejet-', dir=args.artifacts))
    case, = request['cases']
    metadata, output = capture(args, case, folder)
    if fingerprint() != initial:
        raise ProtocolError('Original Needlejet recorder changed during its capture')
    write_response(dict(metadata, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Needlejet route failed: {error}', file=sys.stderr)
        raise
