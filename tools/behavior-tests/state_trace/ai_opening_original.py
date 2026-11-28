#!/usr/bin/env python3
"""Observe all seven original factions across consecutive ordinary opening turns."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/ai-opening-turns.json'
CONTRACT = DIRECTORY / 'ai-opening-contract.md'
TURN_BOX = (785, 572, 1013, 598)
UNIT_DEFINITIONS = 0x009AB868
FACILITY_DEFINITIONS = 0x009A4B68
ROSTER = {
    1: 'GAIANS', 2: 'HIVE', 3: 'UNIV', 4: 'MORGAN',
    5: 'SPARTANS', 6: 'BELIEVE', 7: 'PEACE',
}


def fingerprint():
    digest = hashlib.sha256(original.fingerprint().encode())
    for path in (Path(__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def project_name(memory, project_id):
    if 0 <= project_id < 512:
        address = memory.address(UNIT_DEFINITIONS + project_id * 52)
    elif -133 <= project_id < 0:
        address = memory.image_word(FACILITY_DEFINITIONS - project_id * 48)
    else:
        raise ProtocolError(f'Original opening project ID out of bounds: {project_id}')
    return original.token(memory.text(address))


def opening_state(driver, raw, identities):
    players = raw['players']
    if ({player['id']: player['faction_filename'] for player in players if player['alive']} != ROSTER
            or [player['id'] for player in players if player['is_human']] != [1]):
        raise ProtocolError('Original opening AI trace requires the complete declared roster')
    state = identities.state(raw, 'core')
    state['research'] = {}
    for player, native in zip(state['players'], players, strict=True):
        player['is_human'] = native['is_human']
        state['research'][player['id']] = {
            'owned_tech_ids': native['owned_tech_ids'],
            'target_id': native['research_target'],
            'accumulated': native['research_accumulated'],
        }
    for unit, native in zip(state['units'], raw['units'], strict=True):
        unit['order_code'] = native['order_code']
        unit['movement_spent_thirds'] = native['movement_spent']
        unit['damage'] = native['damage']
    memory = original.NativeMemory(driver)
    try:
        for base, native in zip(state['bases'], raw['bases'], strict=True):
            codes = native['doctor_codes']
            if codes is None or any(code != 1 for code in codes):
                raise ProtocolError('Original opening city has a specialist outside the declared profile')
            project_id = native['project_id']
            base['project'] = {'id': project_id, 'name': project_name(memory, project_id)}
            base['resources'] = {'minerals': native['raw_minerals']}
            base['jobs'] = {'workers': native['workers'], 'doctors': native['specialists']}
            base['worked_tile_mask'] = native['worked_mask']
    finally:
        memory.close()
    return state


def wait_turn_complete(driver, vision, frame):
    vision.wait(driver, lambda image: vision.require_text(image, TURN_BOX, 'TURN COMPLETE'), frame, 30)


def next_turn(driver, vision, directory, label, expected_turn):
    wait_turn_complete(driver, vision, directory / f'{label}-before.png')
    driver.click(890, 584)
    frame = directory / f'{label}.png'
    deadline = time.monotonic() + 90
    previous = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        with vision.Image.open(frame) as image:
            if original.base.dismiss_research(driver, vision, image):
                previous = None
                continue
        current = original.native(driver)
        if current['turn'] > expected_turn:
            raise ProtocolError('Original advanced past requested AI turn checkpoint')
        if current['turn'] == expected_turn:
            if current == previous:
                return current
            previous = current
        time.sleep(.4)
    raise ProtocolError(f'Original AI turn {expected_turn} did not settle: {frame}')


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
        identities = original.Identity(first)
        turn = first['turn']
        history = {}
        for action in case['input']['actions']:
            kind, identifier = action['kind'], action['id']
            frame = directory / f'{identifier}.png'
            if kind == 'hold-all-ready-human-units':
                original.timing.hold_units(driver)
                wait_turn_complete(driver, vision, frame)
            if kind == 'end-turn':
                turn += 1
                next_turn(driver, vision, directory, identifier, turn)
            current = original.stable(driver, vision, frame, 45, turn)
            (directory / f'{identifier}.native.json').write_text(json.dumps(current, indent=2) + '\n')
            history[identifier] = opening_state(driver, current, identities)
        points = [{'id': identifier, 'after_action': identifier, 'state': state}
                  for identifier, state in history.items()]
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
    cases = load_request()['cases']
    declared = json.loads(CASES.read_text())['cases']
    if any(case not in declared for case in cases):
        raise ProtocolError('Undeclared original opening AI trace input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original opening AI trace artifacts: {work}', file=sys.stderr, flush=True)
    results = []
    metadata = None
    for case in cases:
        directory = work / case['id']
        directory.mkdir()
        actual, output = capture(case, args, directory)
        if metadata is not None and actual != metadata:
            raise ProtocolError('Original executable or assets changed across opening AI cases')
        metadata = actual
        results.append({'id': case['id'], 'status': 'ok', 'output': output})
        print(f'Captured original opening AI trace: {case["id"]}', file=sys.stderr, flush=True)
    if fingerprint() != initial:
        raise ProtocolError('Original opening AI adapter changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-opening-turns-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        input_control='Stock seven-faction Gaian Citizen start on a 40x80 flat-arid map with original CRT and game PRNG input seeds set before leader confirmation.',
                        observation='Read-only all-player startup and post-round movement, order, damage, working tiles, production and research state.'), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original opening AI trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
