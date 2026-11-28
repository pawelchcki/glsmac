#!/usr/bin/env python3
"""Capture the original seven-player first round under declared difficulty."""

import argparse
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/ai-difficulty-opening.json'
CONTRACT = DIRECTORY / 'ai-difficulty-opening-contract.md'
DIFFICULTY = 0x009A64C4
TRANSCEND = 5


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode())
    for path in (Path(__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def setup(driver, observer, vision, directory, fixture):
    source = inspect.getsource(original.base.setup)
    choose = "choose(driver, observer, 'CITIZEN',"
    leader_confirmation = (
        "    driver.key('Enter')\n"
        "    vision.wait(driver, lambda image: opening_dialog(observer, image), "
        "directory / 'opening.png', timeout); driver.key('Enter')"
    )
    if source.count(choose) != 1 or source.count(leader_confirmation) != 1:
        raise ProtocolError('Original difficulty or seed fixture control shape changed')
    source = source.replace(choose, 'choose(driver, observer, difficulty,')
    source = source.replace(leader_confirmation, '    apply_seed(driver)\n' + leader_confirmation)
    namespace = dict(vars(original.base), difficulty=fixture['difficulty'].upper(), settled=original.stable,
                     apply_seed=lambda game: original.seed_control(game, fixture['reference_rng_seed']))
    exec(compile(source, '<declared-seeded-difficulty-setup>', 'exec'), namespace)
    return namespace['setup'](driver, observer, vision, directory, 45)


def difficulty_code(driver):
    memory = original.NativeMemory(driver)
    try:
        code = memory.image_word(DIFFICULTY)
        if code != TRANSCEND:
            raise ProtocolError(f'Original difficulty readback was {code}, expected Transcend (5)')
        return code
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        first = setup(driver, observer, vision, directory, case['input']['fixture'])
        identities = original.Identity(first)
        points = []
        turn = first['turn']
        for action in case['input']['actions']:
            kind, identifier = action['kind'], action['id']
            frame = directory / f'{identifier}.png'
            if kind == 'hold-all-ready-human-units':
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, frame)
            if kind == 'end-turn':
                turn += 1
                opening.next_turn(driver, vision, directory, identifier, turn)
            raw = original.stable(driver, vision, frame, 45, turn)
            code = difficulty_code(driver)
            (directory / f'{identifier}.native.json').write_text(json.dumps(raw, indent=2) + '\n')
            state = opening.opening_state(driver, raw, identities)
            state['rules'] = {'difficulty_code': code}
            points.append({'id': identifier, 'after_action': identifier, 'state': state})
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
        raise ProtocolError('Undeclared original AI difficulty input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI difficulty artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI difficulty observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-difficulty-opening-v1',
                        adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Actual original Transcend difficulty, all-player first-city and first-round movement, production and research.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI difficulty trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
