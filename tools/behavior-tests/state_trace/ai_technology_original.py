#!/usr/bin/env python3
"""Record the original University's startup grants and first research selection."""

import argparse
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening, ai_technology_contract as contract
from state_trace import ai_turn_order_original as turn_order, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-technology-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_technology_win.py'
TECH_DEFINITIONS = 0x0094F358
TECH_STRIDE = 44


def fingerprint():
    digest = hashlib.sha256(turn_order.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class TechnologyDriver(turn_order.DebugDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def arm_before_confirmation(self):
        try:
            self.arm_after_hold(0)
        except ProtocolError as error:
            raise ProtocolError('Original technology observer did not arm before confirming the leader') from error

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError('Original AI technology observer did not finish cleanly')
        rows = [json.loads(line) for line in self.events.read_text(encoding='utf-8').splitlines()]
        if (len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}]
                or rows[-1] != {'kind': 'finished'}):
            raise ProtocolError('Incomplete original AI technology capture')
        return rows[2:-1]


def setup(driver, observer, vision, directory, seed):
    # Extend the frozen seeded opening at its existing pre-confirmation seam.
    source = inspect.getsource(original.base.setup)
    confirmation = ("    driver.key('Enter')\n"
                    "    vision.wait(driver, lambda image: opening_dialog(observer, image), "
                    "directory / 'opening.png', timeout); driver.key('Enter')")
    if source.count(confirmation) != 1:
        raise ProtocolError('Original technology leader-confirmation setup shape changed')

    def arm_before_confirmation():
        original.seed_control(driver, seed)
        driver.arm_before_confirmation()

    source = source.replace(confirmation, '    arm_before_confirmation()\n' + confirmation)
    namespace = dict(vars(original.base), arm_before_confirmation=arm_before_confirmation, settled=original.stable)
    exec(compile(source, '<declared-original-technology-setup>', 'exec'), namespace)
    return namespace['setup'](driver, observer, vision, directory, 45)


def native_names(driver):
    memory = original.NativeMemory(driver)
    try:
        return {tech: memory.text(memory.image_word(TECH_DEFINITIONS + tech * TECH_STRIDE + 4))
                for tech in contract.TECH_IDS}
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = TechnologyDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        seed = case['input']['fixture']['reference_rng_seed']
        first = setup(driver, observer, vision, directory, seed)
        identities = original.Identity(first)
        history = {}
        year = first['turn']
        for action in case['input']['actions']:
            kind, point = action['kind'], action['id']
            frame = directory / f'{point}.png'
            if kind == 'hold-all-ready-human-units':
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, frame)
            elif kind == 'end-turn':
                year += 1
                opening.next_turn(driver, vision, directory, point, year)
            current = original.stable(driver, vision, frame, 45, year)
            history[point] = opening.opening_state(driver, current, identities)
        names = native_names(driver)
        events = contract.normalize_events(driver.finish(), history, names)
        history['year-2103']['university_research_trace'] = {'events': events}
        output = {'checkpoints': [{'id': point, 'after_action': point, 'state': state}
                                  for point, state in history.items()]}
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
        raise ProtocolError('Undeclared original AI technology input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI technology artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI technology observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-technology-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Original University technology call boundaries and verified ownership writes across startup and two rounds.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI technology trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
