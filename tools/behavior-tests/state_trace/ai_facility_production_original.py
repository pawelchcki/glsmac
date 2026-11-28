#!/usr/bin/env python3
"""Record original University Recycling Tanks selection and later replacement."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_base_decisions_original as base_trace
from state_trace import ai_facility_production_contract as contract
from state_trace import ai_rival_expansion_stock_original as stock
from state_trace import ai_rival_pods_original as pods, ai_production_original as production
from state_trace import ai_opening_original as opening, ai_turn_order_original as tracing, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-facility-production-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_facility_production_win.py'
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
FACILITY_BYTE_OFFSET = 140


def fingerprint():
    digest = hashlib.sha256(pods.fingerprint().encode('ascii') + base_trace.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class FacilityDriver(tracing.DebugDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError('Original facility observer did not finish cleanly')
        rows = [json.loads(line) for line in self.events.read_text(encoding='utf-8').splitlines()]
        if len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}] or rows[-1] != {'kind': 'finished'}:
            raise ProtocolError('Incomplete original facility capture')
        return rows[2:-1]


def add_native_facility_state(driver, world):
    city = contract.university_city(world)
    memory = original.NativeMemory(driver)
    try:
        location = production.BASE_TABLE + production.BASE_STRIDE * city['native_slot']
        raw = memory.read(memory.address(location), FACILITY_BYTE_OFFSET + 1)
        facility_bits = raw[FACILITY_BYTE_OFFSET]
        if (struct.unpack_from('<hhB', raw) != (*contract.LOCATION, 3)
                or struct.unpack_from('<i', raw, 64)[0] != city['resources']['minerals']
                or struct.unpack_from('<i', raw, 80)[0] != city['project']['id']
                or opening.project_name(memory, -contract.TANKS) != 'recycling-tanks'):
            raise ProtocolError('Original facility checkpoint disagreed with the native city or facility definitions')
        world['energy_credits'] = {f'player:{i}': memory.image_word(FACTION_ENERGY + i * FACTION_STRIDE, signed=True)
                                   for i in range(1, 8)}
        world['university_facility'] = {'id': contract.TANKS, 'name': 'recycling-tanks', 'base': city['id'],
                                        'facility_bits_0_7': facility_bits, 'installed': bool(facility_bits & contract.TANKS_MASK)}
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = FacilityDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        mineral_sites = {tuple(site) for site in fixture['mineral_resource_sites']}
        map_data = pods.farm_resource_map(mineral_sites)
        (maps / 'PLANET.MP').write_bytes(map_data)
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        census = pods.read_initial_census(driver, raw, mineral_sites)
        turn = raw['turn']
        declared = {point['after_action']: point['id'] for point in case['input']['checkpoints']}
        checkpoints = []
        for action in case['input']['actions']:
            label = action['id']
            if action['kind'] == 'hold-human-and-end-turn':
                if turn == fixture['watch']['from_turn']:
                    stock.prepare_round(driver, vision, directory, label)
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
                    driver.arm_after_hold(contract.SLOT)
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            if label in declared:
                raw = original.stable(driver, vision, directory / f'{label}-settled.png', 45, turn)
                world = stock.colony_state(driver, raw)
                add_native_facility_state(driver, world)
                if turn == 1:
                    world['initial_tile_census'] = census
                checkpoints.append({'id': declared[label], 'after_action': label, 'state': world})
        if turn != fixture['watch']['to_turn']:
            raise ProtocolError('Original facility capture missed the declared final turn')
        checkpoints[-1]['state']['university_facility_trace'] = contract.normalize_events(driver.finish(), checkpoints)
        result = {'checkpoints': checkpoints}
        validate_reference_output(result, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest()), result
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
        raise ProtocolError('Undeclared original AI facility production input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI facility production artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI facility observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-facility-production-v1', adapter_sha256=initial,
                        observation='Original University Base queue, mineral and treasury events for Recycling Tanks selection and replacement.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI facility production trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
