#!/usr/bin/env python3
"""Record named faction calls and one unit's position writes in an original round."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/ai-first-round-order.json'
CONTRACT = DIRECTORY / 'ai-first-round-order-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_turn_order_win.py'
CALL_FIELDS = {
    'turn-upkeep': set(),
    'faction-upkeep': {'faction'},
    'enemy-turn': {'faction'},
    'position-write': {'x', 'y'},
}


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode())
    for path in (Path(__file__), CASES, CONTRACT, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class DebugDriver(original.transport.base.ContextDriver):
    def __init__(self, assets, wine, work):
        self.events = work / 'turn-hardware.private.jsonl'
        self.arm = work / 'arm-watches'
        self.stop = work / 'finish-watches'
        super().__init__(assets, wine, work)

    def reset(self):
        game = self.work / 'game'
        # Use the stock isolated driver's launch preferences and delegate process
        # creation to the debugger. Attach-after-launch is unreliable in Wine.
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        winpath = original.transport.winpath
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(winpath, (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def arm_after_hold(self, slot):
        pending = self.arm.with_suffix('.tmp')
        pending.write_text(str(slot))
        pending.replace(self.arm)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise ProtocolError('Original AI observer exited before its register readback')
            if self.events.is_file() and '{"kind": "ready"}' in self.events.read_text():
                return
            time.sleep(.2)
        raise ProtocolError('Original AI observer did not arm in the post-Hold state')

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError('Original AI observer did not finish cleanly')
        return read_named_events(self.events)


def read_named_events(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if (len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}]
            or rows[-1] != {'kind': 'finished'}):
        raise ProtocolError('Incomplete or unexpectedly interrupted original AI hardware capture')
    events = rows[2:-1]
    for row in events:
        kind = row.get('kind')
        extras = CALL_FIELDS.get(kind)
        if (extras is None or set(row) != extras | {'kind', 'turn', 'active'}
                or any(type(value) is not int for key, value in row.items() if key != 'kind')
                or row['turn'] not in (1, 2) or not 0 <= row['active'] <= 7):
            raise ProtocolError('Unknown or malformed original AI hardware event')
        if 'faction' in row and row['faction'] != row['active']:
            raise ProtocolError('Original AI routine faction differed from its active slot')
    if set(CALL_FIELDS) - {event['kind'] for event in events}:
        raise ProtocolError('Original AI hardware capture missed a declared event category')
    return events


def watch_unit(raw):
    matches = [unit for unit in raw['units'] if unit['owner'] == 5]
    if len(matches) != 1 or original.token(matches[0]['prototype_name']) != 'scout-rover':
        raise ProtocolError('Original AI hardware fixture lacks one unambiguous Spartan Scout Rover')
    return matches[0]


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = DebugDriver(args.assets, args.wine, directory)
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
        initial_unit = watch_unit(before)
        before_state = opening.opening_state(driver, before, identities)
        driver.arm_after_hold(initial_unit['runtime_id'])
        opening.next_turn(driver, vision, directory, advance_id, 2)
        after = original.stable(driver, vision, directory / f'{advance_id}.png', 30, 2)
        final_unit = watch_unit(after)
        after_state = opening.opening_state(driver, after, identities)
        events = driver.finish()
        writes = [event for event in events if event['kind'] == 'position-write']
        if (any(event['active'] != 5 for event in writes)
                or (writes[-1]['x'], writes[-1]['y']) != (final_unit['x'], final_unit['y'])):
            raise ProtocolError('Original AI position watch conflicted with the settled unit state')
        after_state['turn_trace'] = {
            'watched_unit': identities.units[initial_unit['runtime_id']][0],
            'events': events,
        }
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
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original AI execution-order input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI execution-order artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI execution-order observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-first-round-order-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Ordered original guest hardware hits on three named routine entries and one unit position; all-player state at both endpoints.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI execution-order trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
