#!/usr/bin/env python3
"""Observe original AI production after a declared opening mineral input."""

import argparse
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
from state_trace import ai_opening_original as opening
from state_trace import original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/ai-opening-production.json'
CONTRACT = DIRECTORY / 'ai-opening-production-contract.md'
BASE_TABLE = 0x0097D040
BASE_STRIDE = 308
MINERAL_STORE_OFFSET = 64
UNIT_TABLE = 0x00952828
UNIT_STRIDE = 52
HOME_BASE_OFFSET = 46
SPARTANS = 5
SCOUT_PATROL = 2


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode())
    for path in (Path(__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def spartan_base(raw):
    matches = [base for base in raw['bases'] if base['owner'] == SPARTANS]
    if len(matches) != 1 or raw['turn'] != 1 or matches[0]['project_id'] != SCOUT_PATROL:
        raise ProtocolError('Original Scout Patrol production fixture failed its first-city guard')
    return matches[0]


def stage_minerals(driver, base, expected, new_value):
    address = BASE_TABLE + BASE_STRIDE * base['runtime_id'] + MINERAL_STORE_OFFSET
    memory = original.NativeMemory(driver)
    process = Path(memory.file.name).parent
    try:
        with open(memory.file.name, 'r+b', buffering=0) as writer:
            pid = int(process.name)
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    state = next(line for line in (process / 'status').read_text().splitlines()
                                 if line.startswith('State:'))
                    if state.split()[1] == 'T':
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError('Original process did not stop for fixture input')
                if memory.image_word(address, signed=True) != expected:
                    raise ProtocolError('Original mineral stock differed from declared initial value')
                data = struct.pack('<i', new_value)
                if os.pwrite(writer.fileno(), data, memory.address(address)) != len(data):
                    raise ProtocolError('Incomplete original mineral fixture input')
                if memory.image_word(address, signed=True) != new_value:
                    raise ProtocolError('Original mineral fixture input readback failed')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()


class ProductionIdentity(original.Identity):
    def __init__(self, initial):
        super().__init__(initial)
        self.city = spartan_base(initial)
        initial_spartan_units = [unit for unit in initial['units'] if unit['owner'] == SPARTANS]
        if (len(initial_spartan_units) != 1
                or original.token(initial_spartan_units[0]['prototype_name']) != 'scout-rover'):
            raise ProtocolError('Original Spartan starting unit must be the independently identified Scout Rover')

    def new_units(self, raw):
        return [unit for unit in raw['units'] if unit['runtime_id'] not in self.units]

    def state(self, raw, profile):
        new_units = self.new_units(raw)
        if not new_units:
            return super().state(raw, profile)
        if len(new_units) != 1 or raw['turn'] != 2:
            raise ProtocolError('Original production trace encountered out-of-scope unit births')
        birth = new_units[0]
        if (birth is not raw['units'][-1] or birth['owner'] != SPARTANS
                or birth['prototype_id'] != SCOUT_PATROL
                or original.token(birth['prototype_name']) != 'scout-patrol'
                or birth['home_base_id'] != self.city['runtime_id']):
            raise ProtocolError('Original produced unit identity or home base could not be established')
        state = super().state(dict(raw, units=raw['units'][:-1]), profile)
        state['units'].append({
            'id': 'unit:player:5:scout-patrol:opening-production',
            'owner': 'player:5', 'prototype': 'scout-patrol',
            'x': birth['x'], 'y': birth['y'],
            'home_base': self.bases[self.city['runtime_id']][0],
        })
        return state


def read_home_bases(driver, units):
    if not units:
        return
    memory = original.NativeMemory(driver)
    try:
        for unit in units:
            address = UNIT_TABLE + UNIT_STRIDE * unit['runtime_id'] + HOME_BASE_OFFSET
            data = memory.read(memory.address(address), 2)
            unit['home_base_id'] = struct.unpack('<h', data)[0]
    finally:
        memory.close()


def capture(case, args, directory):
    driver = None
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        fixture = case['input']['fixture']
        first = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        identities = ProductionIdentity(first)
        city = spartan_base(first)
        staged = fixture['spartan_minerals']
        stage_minerals(driver, city, staged['before'], staged['after'])
        changed = original.stable(driver, vision, directory / 'staged.png', 45, 1)
        city['raw_minerals'] = staged['after']
        if changed != first:
            raise ProtocolError('Original mineral fixture changed additional observed initial fields')
        points = []
        for action in case['input']['actions']:
            kind, identifier = action['kind'], action['id']
            frame = directory / f'{identifier}.png'
            if kind == 'hold-all-ready-human-units':
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, frame)
            if kind == 'end-turn':
                opening.next_turn(driver, vision, directory, identifier, 2)
            turn = 2 if kind == 'end-turn' else 1
            raw = original.stable(driver, vision, frame, 45, turn)
            read_home_bases(driver, identities.new_units(raw))
            (directory / f'{identifier}.native.json').write_text(json.dumps(raw, indent=2) + '\n')
            points.append({'id': identifier, 'after_action': identifier,
                           'state': opening.opening_state(driver, raw, identities)})
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return driver.metadata, output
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
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original opening AI production input')
    initial_hash = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI production artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial_hash:
        raise ProtocolError('Original AI opening production observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-opening-production-v1',
                        adapter_sha256=initial_hash,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        input_control='Seeded stock Gaians/Citizen opening; only the initial Spartan city mineral store is changed from 5 to 25 before the first checkpoint.',
                        observation='Read-only all-player opening and first-turn production, with a bounded Scout Patrol birth identity.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI production trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
