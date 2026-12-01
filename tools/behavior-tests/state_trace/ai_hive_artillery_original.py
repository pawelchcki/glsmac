#!/usr/bin/env python3
"""Record an original Hive artillery encounter during an ordinary rival turn."""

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
from state_trace import ai_hive_artillery_contract as contract
from state_trace import ai_hive_chopper_original as shared
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_artillery_win.py'
ORIGINAL, LOCATIONS, UNITS = shared.ORIGINAL, shared.LOCATIONS, shared.UNITS
LIVE, MAPS = shared.LIVE, shared.map_census


def fingerprint():
    digest = hashlib.sha256(shared.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ArtilleryDriver(shared.ChopperDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def scenario_source(game, fixture):
    if (fixture['source_bonus'], fixture['source_unit']) != (contract.BONUS, contract.SOURCE_UNIT):
        raise ProtocolError('Undeclared original artillery scenario source')
    hive, = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'hive.txt']
    lines, rows = shared.sources.block_rows(hive.read_bytes(), 'HIVE')
    index = rows[1]
    raw = lines[index]
    row = raw.rstrip('\r\n')
    if 'UNIT' in {field.strip() for field in row.split(',')}:
        raise ProtocolError('Original Hive source already grants a starting unit')
    lines[index] = f"{row.rstrip().rstrip(',')}, UNIT, {contract.DESIGN['id']}" + raw[len(row):]
    hive_source = ''.join(lines).encode('latin1')
    hive.write_bytes(hive_source)

    rules, = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'alphax.txt']
    original = rules.read_bytes()
    counts = [line for line in (b'#UNITS\r\n23\r\n', b'#UNITS\n23\n') if original.count(line) == 1]
    if len(counts) != 1:
        raise ProtocolError('Original rules do not have the declared 23 stock basic units')
    count, = counts
    lines = original.replace(count, count.replace(b'23', b'24')).splitlines(keepends=True)
    indices = [index for index, line in enumerate(lines) if line.startswith(b'Unity Gunship,')]
    if len(indices) != 1:
        raise ProtocolError('Original rules do not have the expected last stock basic unit')
    index, = indices
    ending = lines[index][len(lines[index].rstrip(b'\r\n')):]
    lines.insert(index + 1, contract.SOURCE_UNIT.encode('ascii') + ending)
    alpha_source = b''.join(lines)
    rules.write_bytes(alpha_source)
    return {'hive_source_sha256': hashlib.sha256(hive_source).hexdigest(),
            'alpha_source_sha256': hashlib.sha256(alpha_source).hexdigest()}


def parsed_design(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        slot = contract.DESIGN['id']
        address = memory.address(shared.psi.opening.UNIT_DEFINITIONS + shared.psi.PROTOTYPE_STRIDE * slot)
        data = memory.read(address, shared.psi.PROTOTYPE_STRIDE)
        components = list(data[36:40])
        model = memory.address(shared.designs.CHASSIS_TABLE + shared.designs.CHASSIS_STRIDE * components[0])
        speed, domain = memory.read(model + 72, 2)
        return {'id': slot, 'name': memory.text(address), 'components': components,
                'abilities': struct.unpack_from('<I', data, 32)[0], 'chassis_speed': speed, 'domain': domain}
    finally:
        memory.close()


def stage(driver, raw, sites):
    prepared = deepcopy(raw)
    scout, garrison, gun = prepared['units'][:3]
    if (raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7
            or ([scout['x'], scout['y']], scout['owner'], scout['prototype_id'], scout['order_code'], scout['damage'])
               != (sites['gaia'], 1, 2, 2, 0)
            or ([garrison['x'], garrison['y']], garrison['owner'], garrison['prototype_id']) != (sites['hive'], 2, 2)
            or ([gun['x'], gun['y']], gun['owner'], gun['prototype_id'], gun['damage'])
               != (sites['hive'], 2, contract.DESIGN['id'], 0)
            or [row['runtime_id'] for row in (scout, garrison, gun)] != [0, 1, 2]):
        raise ProtocolError('Original artillery fixture requires the verified seven-faction opening')
    expected_diplomacy = LIVE.native_diplomacy(driver)
    memory = ORIGINAL.NativeMemory(driver)
    proc = Path(memory.file.name).parent
    pid = int(proc.name)
    try:
        grid = memory.image_word(LOCATIONS.MAP_TILE_POINTER)
        half_width = raw['map']['width'] // 2

        def tile(x, y):
            return grid + LOCATIONS.MAP_RECORD_BYTES * (half_width * y + x // 2)

        tiles = {label: tile(*xy) for label, xy in sites.items()}
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                shared.placement.wait_private_stop(proc)

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original artillery fixture failed exact native readback')

                if any(memory.read(tiles[label] + 8, 1)[0] & 3 != 3 for label in ('gaia', 'hive')):
                    raise ProtocolError('Original artillery fixture city occupancy differs')
                put(tiles['gaia'] + 8, struct.pack('<I', memory.word(tiles['gaia'] + 8) & ~LOCATIONS.VEHICLE_PRESENT))
                for label, actor in (('artillery', gun), ('scout', scout)):
                    address = tiles[label]
                    dest = memory.read(address, LOCATIONS.MAP_RECORD_BYTES)
                    if (dest[0] >> 5, dest[4] & 4, dest[7], dest[8] & 3) != (3, 4, 2, 0):
                        raise ProtocolError('Original artillery and target need unoccupied Hive-visible land')
                    put(address + 8, struct.pack('<I', memory.word(address + 8) | LOCATIONS.VEHICLE_PRESENT))
                    put(address + 2, bytes([(dest[2] & 0xF0) | actor['owner']]))
                    unit = memory.address(UNITS.UNIT_TABLE + actor['runtime_id'] * UNITS.UNIT_STRIDE)
                    put(unit, struct.pack('<hh', *sites[label]))
                    actor['x'], actor['y'] = sites[label]
                visibility = memory.address(UNITS.UNIT_TABLE) + shared.ACTOR_VISIBILITY_BYTE
                if memory.read(visibility, 1) != b'\0':
                    raise ProtocolError('Original artillery target starts with an unexpected visibility mark')
                put(visibility, b'\x04')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    pairs = ((1, 2), (2, 1))
    LIVE.stage_contact(driver, [{'from': a, 'to': b, 'prior_status': 0, 'initial_status': 24} for a, b in pairs])
    for owner, peer in pairs:
        expected_diplomacy['relationships'][f'player:{owner}']['status'][peer] = 24
    if ORIGINAL.native(driver) != prepared or LIVE.native_diplomacy(driver) != expected_diplomacy:
        raise ProtocolError('Original artillery fixture changed unrelated all-player state')
    return gun['runtime_id']


def world(driver, raw, diplomacy, sites):
    state = MAPS.FIRST.stock.colony_state(driver, deepcopy(raw))
    memory = ORIGINAL.NativeMemory(driver)
    try:
        for actor in state['units']:
            address = memory.address(UNITS.UNIT_TABLE + actor['native_slot'] * UNITS.UNIT_STRIDE)
            actor['visibility_mask'] = memory.read(address + shared.ACTOR_VISIBILITY_BYTE, 1)[0]
    finally:
        memory.close()
    grid = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
    index = {tuple(row[1:3]): row for row in grid}
    local = {tuple(xy) for xy in sites.values()}
    digest = hashlib.sha256(canonical([row for row in grid if tuple(row[1:3]) not in local]).encode()).hexdigest()
    census = MAPS.capture_map(driver, state)
    state.update(design=parsed_design(driver), diplomacy=diplomacy,
                 terrain={'tile_count': len(grid), 'outside_sites_sha256': digest,
                          'sites': {key: index[tuple(xy)] for key, xy in sites.items()},
                          'base_visibility': census['base_visibility']})
    return state


def observe(driver, vision, directory, phase, sites):
    previous, failure = None, None
    deadline = time.monotonic() + 38
    frame = directory / f'{phase}.png'
    turn = 2 if phase == 'settled' else 1
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != turn or diplomacy['modal'] or diplomacy['session']:
                raise VisionError('Original artillery map has not settled')
            with vision.Image.open(frame) as capture:
                paint = shared.map_ui.paint(capture.convert('RGB'), vision, 2100 + turn)
            state = world(driver, raw, diplomacy, sites)
            state['presentation'] = {'paint': paint, 'native': shared.combat_ui.native_presentation(driver)}
            if state == previous:
                return raw, state
            previous = state
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original artillery {phase} did not settle: {failure}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    sites = fixture['sites']
    contract.check_input(fixture)
    with ExitStack() as cleanup:
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ArtilleryDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        source = scenario_source(game, fixture)
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        ORIGINAL.timing.hold_units(driver)
        shared.COMBAT.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
        raw, points, slot = None, [], None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'prepared':
                slot = stage(driver, raw, sites)
            elif phase == 'settled':
                driver.arm_after_hold(slot)
                driver.click(*contract.TURN_CONTROL)
            raw, state = observe(driver, vision, directory, phase, sites)
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['artillery_route'] = contract.normalize(points, fixture, events)
        record = {'checkpoints': points}
        validate_reference_output(record, case['input'])
        return dict(driver.metadata, **source, map_sha256=hashlib.sha256(terrain).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original artillery scenario')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request['cases']:
        folder = Path(tempfile.mkdtemp(prefix=case['id'] + '-', dir=args.artifacts))
        metadata, output = capture(args, case, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original artillery variants used different executable, source or runtime properties')
        reference = metadata
        results.append(dict(id=case['id'], status='ok', output=output))
    if fingerprint() != initial:
        raise ProtocolError('Original artillery recorder changed during its capture')
    write_response(dict(reference, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original artillery route failed: {error}', file=sys.stderr)
        raise
