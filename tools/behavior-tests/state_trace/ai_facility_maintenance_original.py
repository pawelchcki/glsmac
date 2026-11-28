#!/usr/bin/env python3
"""Record original rival facility fees for stock and declared installation cases."""

import argparse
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

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_facility_maintenance_contract as contract
from state_trace import ai_production_original as production, ai_facility_completion_original as completion
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_pods_original as pods
from state_trace import ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-facility-maintenance-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_facility_maintenance_win.py'
FACILITY_OFFSET = 140
FACILITY_LENGTH = 12
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
MAINTENANCE_LEDGER_OFFSET = 0xE0
FACILITY_STRIDE = 48
FACTION_BONUS_COUNT = 0x00946F5C
FACTION_BONUS_STRIDE = 0x59C


def fingerprint():
    digest = hashlib.sha256(completion.fingerprint().encode('ascii') + pods.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class MaintenanceDriver(completion.CompletionDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_installed_facility(driver, held, declared):
    base = contract.base(held, contract.HIVE)
    if ((base['native_slot'], base['x'], base['y']) != (1, *declared['base'])
            or declared['owner'] != 2 or declared['facility_id'] != 6):
        raise ProtocolError('Original maintenance input did not identify the declared Hive base')
    memory = original.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        address = memory.address(production.BASE_TABLE + production.BASE_STRIDE * base['native_slot'] + FACILITY_OFFSET)
        with open(memory.file.name, 'r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    state = next(row for row in (process / 'status').read_text().splitlines() if row.startswith('State:'))
                    if state.split()[1] == 'T':
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError('Original maintenance fixture did not stop before its declared input')
                if memory.read(address, 1) != b'\x12':
                    raise ProtocolError('Original maintenance input expected the stock Hive facility bits')
                staged = b'\x52'
                if os.pwrite(writer.fileno(), staged, address) != 1 or memory.read(address, 1) != staged:
                    raise ProtocolError('Original maintenance input did not read back its single installation bit')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()


def read_maintenance_state(driver, world):
    memory = original.NativeMemory(driver)
    try:
        treasuries = {}
        for owner in range(1, 8):
            treasury = FACTION_ENERGY + owner * FACTION_STRIDE
            treasuries[f'player:{owner}'] = {'credits': memory.image_word(treasury, signed=True),
                                            'facility_maintenance': memory.image_word(treasury + MAINTENANCE_LEDGER_OFFSET, signed=True)}
        installed = {}
        for city in world['bases']:
            location = production.BASE_TABLE + production.BASE_STRIDE * city['native_slot'] + FACILITY_OFFSET
            raw = memory.read(memory.address(location), FACILITY_LENGTH)
            installed[city['id']] = [facility for facility in range(70) if raw[facility // 8] & (1 << (facility % 8))]
        return {'treasuries': treasuries, 'installed_facilities': installed}
    finally:
        memory.close()


def read_definitions(driver):
    memory = original.NativeMemory(driver)
    try:
        definitions = {}
        for identifier in (1, 4, 6, 8):
            address = opening.FACILITY_DEFINITIONS + FACILITY_STRIDE * identifier
            definitions[str(identifier)] = {'name': memory.text(memory.image_word(address)),
                                            'nominal_maintenance': memory.image_word(address + 16, signed=True)}
        bonuses = {}
        for owner in (2, 3):
            address = FACTION_BONUS_COUNT + owner * FACTION_BONUS_STRIDE
            data = struct.unpack('<17i', memory.read(memory.address(address), 68))
            count = data[0]
            if not 0 <= count <= 8:
                raise ProtocolError('Original maintenance faction bonus list was out of bounds')
            bonuses[f'player:{owner}'] = [data[9 + slot] for slot in range(count) if data[1 + slot] == 2]
        return {'facility_definitions': definitions, 'faction_granted_facilities': bonuses}
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = MaintenanceDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for p in maps.iterdir():
            if p.is_file() and p.suffix.lower() == '.mp':
                p.unlink()
        terrain = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        fixture = case['input']['fixture']
        declared = fixture['hive_facility_input']
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        turn = raw['turn']
        points = []
        for action in case['input']['actions']:
            label, kind = action['id'], action['kind']
            if kind == 'hold-human-units':
                stock.prepare_round(driver, vision, directory, label)
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, directory / f'{label}.png')
            elif kind == 'read-declared-installation':
                if declared['installed']:
                    stage_installed_facility(driver, points[-1]['state'], declared)
                driver.arm_after_hold(declared['facility_id'] if declared['installed'] else 0)
            elif kind == 'hold-human-and-end-turn':
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            raw = original.stable(driver, vision, directory / f'{label}.png', 45, turn)
            world = stock.colony_state(driver, raw)
            world['maintenance_state'] = read_maintenance_state(driver, world)
            points.append({'id': label, 'after_action': label, 'state': world})
        definitions = read_definitions(driver)
        points[-1]['state']['facility_maintenance_trace'] = contract.normalize(driver.finish(), points, definitions, declared['installed'])
        result = {'checkpoints': points}
        validate_reference_output(result, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest()), result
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
    if request['cases'] != json.loads(contract.CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original AI facility maintenance inputs')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI maintenance artifacts: {work}', file=sys.stderr, flush=True)
    rows = []
    shared_metadata = None
    for case in request['cases']:
        directory = work / case['id']
        directory.mkdir()
        metadata, output = capture(case, args, directory)
        if shared_metadata is not None and shared_metadata != metadata:
            raise ProtocolError('Original AI maintenance cases used different runtimes')
        shared_metadata = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original AI facility maintenance observer changed during recording')
    write_response(dict(shared_metadata, contract=ALGORITHM, profile='ai-facility-maintenance-v1', adapter_sha256=initial,
                        observation='Original first eligible installed facility costs, exact treasury writes and paid ledger.'), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI facility maintenance trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
