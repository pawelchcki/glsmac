#!/usr/bin/env python3
"""Record the Hive's original Chopper evaluating a land target and returning to its capital."""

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
from state_trace import ai_hive_capital_guard_original as map_ui
from state_trace import ai_hive_chopper_contract as contract
from state_trace import ai_hive_probe_theft_original as placement
from state_trace import ai_hive_psi_attack_original as psi
from state_trace import ai_hive_psi_presentation_original as combat_ui
from state_trace import ai_pirate_naval_original as designs
from state_trace import first_contact_maps_original as map_census
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as sources
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_chopper_win.py'
ORIGINAL, LOCATIONS = psi.original, psi.locations
UNITS, COMBAT = psi.units, psi.combat
LIVE = map_census.FIRST.live
ACTOR_VISIBILITY_BYTE = map_census.FIRST.VEHICLE_VISIBILITY_OFFSET


def fingerprint():
    digest = hashlib.sha256((combat_ui.fingerprint() + designs.fingerprint() + map_census.fingerprint()
                             + map_ui.fingerprint() + placement.fingerprint()).encode())
    for source in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT,
                   DIRECTORY / 'ai_rival_movement_win.py', Path(sources.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class ChopperDriver(psi.PsiDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def source_chopper(game, bonus):
    if bonus != contract.BONUS:
        raise ProtocolError('Original Chopper trace requires the declared stock faction bonus')
    path, = [file for file in game.iterdir() if file.is_file() and file.name.lower() == 'hive.txt']
    lines, rows = sources.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    row = raw.rstrip('\r\n')
    if ';' in row or 'UNIT' in {field.strip() for field in row.split(',')}:
        raise ProtocolError('Original Hive source already grants a starting unit')
    lines[index] = f"{row.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}" + raw[len(row):]
    data = ''.join(lines).encode('latin1')
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def stage(driver, raw, fixture):
    expected = deepcopy(raw)
    scout, chopper = (expected['units'][slot] for slot in (0, 2))
    if (raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7
            or (scout['owner'], scout['prototype_id'], scout['order_code'], scout['damage'], [scout['x'], scout['y']])
                != (1, 2, 2, 0, contract.GAIA)
            or (chopper['owner'], chopper['prototype_id'], chopper['damage'], [chopper['x'], chopper['y']])
                != (2, 12, 0, contract.HIVE)
            or raw['units'][1]['owner'] != 2 or [raw['units'][1]['x'], raw['units'][1]['y']] != contract.HIVE):
        raise ProtocolError('Original Chopper staging requires the exact held stock Scout and source-granted air unit')
    locations = ((scout, fixture['defender_tile']), (chopper, fixture['attacker_tile']))
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        map_base = memory.image_word(LOCATIONS.MAP_TILE_POINTER)

        def tile(x, y):
            return map_base + LOCATIONS.MAP_RECORD_BYTES * (y * (raw['map']['width'] // 2) + x // 2)

        with Path(memory.file.name).open('r+b', buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                placement.wait_private_stop(process)
                after = COMBAT.relations(memory)

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writable.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original Chopper fixture failed exact readback')

                for actor, dest in locations:
                    origin_items = tile(actor['x'], actor['y']) + 8
                    address = tile(*dest)
                    land = memory.read(address, LOCATIONS.MAP_RECORD_BYTES)
                    items = struct.unpack_from('<I', land, 8)[0]
                    if (items & 3 or (land[0] >> 5, land[7]) != (3, 2) or not land[4] & 4
                            or not memory.word(origin_items) & LOCATIONS.VEHICLE_PRESENT):
                        raise ProtocolError('Original target and air tile must begin as available Hive-visible land')
                    if actor is scout:
                        put(origin_items, struct.pack('<I', memory.word(origin_items) & ~LOCATIONS.VEHICLE_PRESENT))
                    put(address + 8, struct.pack('<I', items | LOCATIONS.VEHICLE_PRESENT))
                    put(address + 2, bytes([(land[2] & 0xf0) | actor['owner']]))
                    unit = memory.address(UNITS.UNIT_TABLE + UNITS.UNIT_STRIDE * actor['runtime_id'])
                    put(unit, struct.pack('<hh', *dest))
                    actor.update(x=dest[0], y=dest[1])
                    if actor is scout:
                        marker = unit + ACTOR_VISIBILITY_BYTE
                        if memory.read(marker, 1) != b'\x00':
                            raise ProtocolError('Original Scout actor already had a visibility mark before the fixture')
                        put(marker, bytes([fixture['target_actor_visibility_mask']]))
                        actor['damage'] = fixture['defender_damage']
                        put(unit + 16, bytes([actor['damage']]))
                for owner, peer in ((1, 2), (2, 1)):
                    if after[owner, peer] != 0:
                        raise ProtocolError('Original Chopper fixture requires previously unknown rival relations')
                    after[owner, peer] = fixture['bilateral_status_word']
                    address = COMBAT.relation_address(memory, owner, peer)
                    put(address, struct.pack('<I', after[owner, peer]))
                if COMBAT.relations(memory) != after:
                    raise ProtocolError('Original Chopper fixture changed an unrelated directed relation')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    if ORIGINAL.native(driver) != expected:
        raise ProtocolError('Original Chopper stage changed an undeclared native actor or world field')
    return chopper['runtime_id']


def native_designs(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        results = {}
        for prototype in (2, 12):
            address = memory.address(psi.opening.UNIT_DEFINITIONS + psi.PROTOTYPE_STRIDE * prototype)
            chassis, weapon, armor, reactor = memory.read(address + 36, 4)
            if chassis >= 9:
                raise ProtocolError('Original Chopper or Scout definition has an invalid chassis')
            model = memory.address(designs.CHASSIS_TABLE + designs.CHASSIS_STRIDE * chassis)
            speed, domain = memory.read(model + 72, 2)
            results[str(prototype)] = {'name': memory.text(address), 'chassis_id': chassis, 'weapon_id': weapon,
                                      'armor_id': armor, 'reactor_id': reactor, 'chassis_speed': speed, 'domain': domain}
    finally:
        memory.close()
    return results


def snapshot(driver, raw, fixture, native):
    state = psi.snapshot(driver, raw, fixture)
    memory = ORIGINAL.NativeMemory(driver)
    try:
        for actor in state['units']:
            slot = actor['native_slot']
            address = memory.address(UNITS.UNIT_TABLE + UNITS.UNIT_STRIDE * slot)
            actor['visibility_mask'] = memory.read(address + ACTOR_VISIBILITY_BYTE, 1)[0]
    finally:
        memory.close()
    grid = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
    indices = {tuple(row[1:3]): row for row in grid}
    sites = {'gaia': contract.GAIA, 'hive': contract.HIVE, 'air-start': contract.AIR_START, 'scout': contract.TARGET}
    changed_sites = {tuple(site) for site in sites.values()}
    remainder = [row for row in grid if tuple(row[1:3]) not in changed_sites]
    state['terrain'] = {'anchors': {name: indices[tuple(xy)] for name, xy in sites.items()},
                        'tile_count': len(grid),
                        'outside_anchors_sha256': hashlib.sha256(canonical(remainder).encode()).hexdigest()}
    state.update(diplomacy=native, design_definitions=native_designs(driver))
    return state


def observe(driver, vision, directory, fixture, phase):
    previous, last = None, None
    expected_turn = 2 if phase == 'settled' else 1
    frame = directory / f'{phase}.png'
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        native = LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != expected_turn or native['modal'] or native['session']:
                raise VisionError('Original Chopper map checkpoint has not settled')
            with vision.Image.open(frame) as file:
                painted = map_ui.paint(file.convert('RGB'), vision, expected_turn + 2100)
            state = snapshot(driver, raw, fixture, native)
            state['presentation'] = {'paint': painted, 'native': combat_ui.native_presentation(driver)}
            if state == previous:
                return raw, state
            previous = state
        except VisionError as error:
            previous, last = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original Chopper checkpoint {phase} did not settle: {last}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ChopperDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        for path in (game / 'maps').iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        terrain = ORIGINAL.base.arid_map()
        (game / 'maps' / 'PLANET.MP').write_bytes(terrain)
        hive_source = source_chopper(game, fixture['source_bonus'])
        ORIGINAL.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        ORIGINAL.timing.hold_units(driver)
        COMBAT.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
        points = []
        raw, slot = None, None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'prepared':
                slot = stage(driver, raw, fixture)
            elif phase == 'settled':
                driver.arm_after_hold(slot)
                driver.click(*contract.TURN_CONTROL)
            raw, state = observe(driver, vision, directory, fixture, phase)
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['chopper_route'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), hive_source_sha256=hive_source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Chopper route fixture')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='hive-chopper-', dir=args.artifacts))
    case, = request['cases']
    metadata, output = capture(args, case, folder)
    if fingerprint() != initial:
        raise ProtocolError('Original Chopper observer changed during capture')
    write_response(dict(metadata, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Chopper turn trace failed: {error}', file=sys.stderr)
        raise
