#!/usr/bin/env python3
"""Record original base upkeep, project choice and queue commit during one round."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_base_decisions_contract as contract
from state_trace import ai_opening_original as opening, ai_turn_order_original as turn_order, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-base-decisions-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_base_decisions_win.py'


def fingerprint():
    digest = hashlib.sha256(turn_order.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ProductionDriver(turn_order.DebugDriver):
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
            raise ProtocolError('Original AI production observer did not finish cleanly')
        return read_events(self.events)


def read_events(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if (len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}]
            or rows[-1] != {'kind': 'finished'}):
        raise ProtocolError('Incomplete original AI production hardware capture')
    return rows[2:-1]


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = ProductionDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        seed = case['input']['fixture']['reference_rng_seed']
        first = original.setup(driver, observer, vision, directory, seed)
        identities = original.Identity(first)
        held_id, advance_id = [action['id'] for action in case['input']['actions']]
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / f'{held_id}.png')
        before = original.stable(driver, vision, directory / f'{held_id}.png', 30, 1)
        before_state = opening.opening_state(driver, before, identities)
        driver.arm_after_hold(0)
        opening.next_turn(driver, vision, directory, advance_id, 2)
        after = original.stable(driver, vision, directory / f'{advance_id}.png', 30, 2)
        after_state = opening.opening_state(driver, after, identities)
        after_state['production_trace'] = {'events': contract.normalize_events(driver.finish(), before_state, after_state)}
        output = {'checkpoints': [{'id': point, 'after_action': point, 'state': state}
                                  for point, state in ((held_id, before_state), (advance_id, after_state))]}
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
        raise ProtocolError('Undeclared original AI base production input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI base production artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI base production observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-base-decisions-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Original base-upkeep production, rival project selection and queue commit with all-player state at both endpoints.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI base production trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
