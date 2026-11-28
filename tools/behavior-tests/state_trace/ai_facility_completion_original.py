#!/usr/bin/env python3
"""Record the original Recycling Tanks installation after a declared mineral input."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_facility_completion_contract as contract
from state_trace import ai_facility_production_original as facility
from state_trace import ai_rival_pods_original as pods, ai_production_original as production
from state_trace import ai_rival_expansion_stock_original as stock
from state_trace import ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-facility-completion-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_facility_completion_win.py'


def fingerprint():
    digest = hashlib.sha256(facility.fingerprint().encode('ascii') + production.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CompletionDriver(facility.FacilityDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def add_native_intake(driver, state):
    city = contract.previous.university_city(state)
    memory = original.NativeMemory(driver)
    try:
        address = memory.address(production.BASE_TABLE + production.BASE_STRIDE * city['native_slot'])
        state['university_intake'] = dict(zip(('nutrients', 'minerals', 'energy'),
                                             struct.unpack('<iii', memory.read(address + 176, 12)), strict=True))
    finally:
        memory.close()


def stage_input(driver, vision, directory, label, raw, declared):
    before = original.stable(driver, vision, directory / f'{label}-before.png', 45, raw['turn'])
    cities = [city for city in before['bases'] if city['runtime_id'] == contract.previous.SLOT]
    if len(cities) != 1:
        raise ProtocolError('Original mineral input lacked its declared University Base')
    city = cities[0]
    if ((city['owner'], city['x'], city['y'], city['project_id'], city['raw_minerals'], before['turn']) !=
            (3, *declared['base'], declared['project_id'], declared['before'], declared['turn'])):
        raise ProtocolError('Original mineral input differed from the natural University queue and stock')
    production.stage_minerals(driver, city, declared['before'], declared['after'])
    readback = original.stable(driver, vision, directory / f'{label}.png', 45, before['turn'])
    city['raw_minerals'] = declared['after']
    if readback != before:
        raise ProtocolError('Original mineral input altered other observed native fields')
    driver.arm_after_hold(contract.previous.SLOT)
    return readback


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = CompletionDriver(args.assets, args.wine, directory)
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
        plan = {point['after_action']: point['id'] for point in case['input']['checkpoints']}
        checkpoints = []
        for action in case['input']['actions']:
            label, kind = action['id'], action['kind']
            if kind == 'hold-human-and-end-turn':
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            elif kind == 'hold-human-units':
                stock.prepare_round(driver, vision, directory, label)
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
            elif kind == 'stage-university-base-minerals':
                raw = stage_input(driver, vision, directory, label, raw, fixture['university_minerals'])
            if label in plan:
                raw = original.stable(driver, vision, directory / f'{label}-settled.png', 45, turn)
                world = stock.colony_state(driver, raw)
                facility.add_native_facility_state(driver, world)
                add_native_intake(driver, world)
                if turn == 1:
                    world['initial_tile_census'] = census
                checkpoints.append({'id': plan[label], 'after_action': label, 'state': world})
        checkpoints[-1]['state']['university_facility_installation'] = contract.normalize_events(driver.finish(), checkpoints)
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
        raise ProtocolError('Undeclared original AI facility completion input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI facility completion artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI facility completion observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-facility-completion-v1', adapter_sha256=initial,
                        observation='Original University Recycling Tanks cost, debit, and bit install after a declared mineral input.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI facility completion trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
