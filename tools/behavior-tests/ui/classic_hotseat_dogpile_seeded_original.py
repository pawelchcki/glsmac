#!/usr/bin/env python3
"""Observe the original Dogpile Believer turn under declared RNG inputs."""

import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_dogpile_world_original as dogpile


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile-seeded.json'
PRIOR = HERE / 'observations/smac-gog-classic-hotseat-dogpile-world.json'
HELPER = HERE / 'classic_dogpile_seed_win.py'
CONFIRMATION = 'spartan-warning-yes'


def win_path(path):
    return 'Z:' + str(path.resolve()).replace('/', '\\')


class SeededDogpileDriver(dogpile.DogpileWorldDriver):
    def __init__(self, assets, wine, directory, windows_python, seed, confirm_bounds):
        super().__init__(assets, wine, directory)
        self.directory_path = directory
        self.windows_python = windows_python
        self.seed = seed
        self.confirm_bounds = confirm_bounds
        self.seed_pending = False
        self.seed_readback = None

    def snapshot(self, location):
        super().snapshot(location)
        if location.stem == CONFIRMATION and self.seed_readback is None:
            self.seed_pending = True

    def click(self, x, y):
        if self.seed_pending:
            left, top, right, bottom = self.confirm_bounds
            if not (left <= x < right and top <= y < bottom):
                raise ProtocolError('original Classic RNG fixture requires the actual Spartan confirmation')
            self.seed_before_continuing()
            self.seed_pending = False
        super().click(x, y)

    def seed_before_continuing(self):
        memory = dogpile.ClassicMemory(self)
        try:
            before = dogpile.read_locations(memory)
            receipt = self.directory_path / 'rng-fixture-input.json'
            subprocess.run([str(self.wine), str(self.windows_python), win_path(HELPER), win_path(receipt), str(self.seed)],
                           env=self.env, stdout=self.log, stderr=self.log, check=True, timeout=20)
            seeded = read_json(receipt)
            if seeded.get('seed') != self.seed or seeded.get('readback') != {'crt': self.seed, 'game': self.seed}:
                raise ProtocolError('original Classic RNG fixture failed its readback')
            if dogpile.read_locations(memory) != before:
                raise ProtocolError('original Classic RNG input changed the collected world before turn confirmation')
        finally:
            memory.close()
        self.seed_readback = seeded['readback']


def capture(args, windows_python, directory, config):
    suite = read_json(dogpile.CASES)
    previous, = suite['cases']
    prefix = validate_observations(read_json(PRIOR), suite)[config['prefix']]
    round_suite = read_json(dogpile.round_probe.CASES)
    known_round, = validate_observations(read_json(dogpile.PRIOR), round_suite).values()
    confirmation, = [entry['locations']['ok']['bounds'] for entry in known_round['trace']
                     if entry['id'] == CONFIRMATION]
    with ExitStack() as close:
        ocr = dogpile.round_probe.MenuVision()
        close.callback(ocr.close)
        driver = SeededDogpileDriver(args.assets, args.wine, directory, windows_python, config['seed'], confirmation)
        close.callback(driver.close)
        observed = dogpile.capture(driver, ocr, directory, previous['input'])
        if canonical(observed) != canonical(prefix) or driver.seed_readback is None:
            raise ProtocolError('seeded replay differs from the verified original world and visible handoff prefix')
        state = driver.worlds[dogpile.LATER_POINT]
        metadata = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
        return metadata, {
            'prefix': config['prefix'],
            'prefix_native_checkpoints': len(observed['checkpoints']),
            'seed_input_readback': driver.seed_readback,
            'scenario_sha256': observed['scenario_sha256'],
            'checkpoints': [{'id': dogpile.LATER_POINT, 'state': state}],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original seeded Dogpile cases')
    windows_python = Path(os.environ['SMAC_UI_WINDOWS_PYTHON_ROOT']).resolve() / 'pythonw.exe'
    args.artifacts.mkdir(parents=True, exist_ok=True)
    sources = (Path(__file__), CASES, PRIOR, HELPER, Path(dogpile.__file__), dogpile.PRIOR)
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    reference = None
    results = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        driver_metadata, observed = capture(args, windows_python, directory, case['input'])
        metadata = dict(driver_metadata, contract=case['algorithm'], adapter_sha256=fingerprint)
        if reference is not None and reference != metadata:
            raise ProtocolError('original seeded Dogpile runtime varies between cases')
        reference = metadata
        (directory / 'native-observation.json').write_text(canonical(observed) + '\n')
        results.append({'id': case['id'], 'status': 'ok', 'output': observed})
    write_response(reference, results)


if __name__ == '__main__':
    main()
