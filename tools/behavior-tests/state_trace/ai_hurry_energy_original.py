#!/usr/bin/env python3
"""Record original rival hurry expenditures and all factions' energy balances."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_hurry_energy_contract as contract, ai_technology_original as technology
from state_trace import ai_later_opening_original as later, ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-hurry-energy-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_hurry_energy_win.py'
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC


def fingerprint():
    digest = hashlib.sha256(technology.fingerprint().encode('ascii'))
    digest.update(later.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class EnergyDriver(technology.TechnologyDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def balances(driver):
    memory = original.NativeMemory(driver)
    try:
        owners = range(1, 8)
        return {f'player:{owner}': memory.image_word(FACTION_ENERGY + owner * FACTION_STRIDE, signed=True)
                for owner in owners}
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = EnergyDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        seed = case['input']['fixture']['reference_rng_seed']
        first = original.setup(driver, observer, vision, directory, seed)
        identities = later.AdditiveOpeningIdentity(first)
        checkpoints = []
        previous = None
        turn = first['turn']
        for action in case['input']['actions']:
            kind, point = action['kind'], action['id']
            if kind == 'hold-human-and-end-turn':
                original.timing.hold_units(driver)
                if turn == 2:
                    opening.wait_turn_complete(driver, vision, directory / f'{point}-held.png')
                    driver.arm_after_hold(0)
                turn += 1
                opening.next_turn(driver, vision, directory, point, turn)
            raw = original.stable(driver, vision, directory / f'{point}.png', 45, turn)
            state = identities.observe(driver, raw, previous)
            state['energy_credits'] = balances(driver)
            checkpoints.append({'id': point, 'after_action': point, 'state': state})
            previous = raw
        before, after = (point['state'] for point in checkpoints[-2:])
        after['hurry_energy_trace'] = {'events': contract.normalize_events(driver.finish(), before, after)}
        output = {'checkpoints': checkpoints}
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
    if request['cases'] != json.loads(contract.CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original AI hurry energy input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI hurry energy artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI hurry energy observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-hurry-energy-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Native AI hurry call boundaries, paired mineral and energy writes, and all-player treasury settlement.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI hurry energy trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
