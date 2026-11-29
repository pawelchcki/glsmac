#!/usr/bin/env python3
"""Extend the original Hive capital guard comparison by one ordinary round."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_capital_guard_original as prior, ai_hive_guard_second_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_guard_second_win.py'
original, rendering, bloom = prior.original, prior.rendering, prior.bloom


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SecondGuardDriver(prior.GuardDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def view(driver, vision, directory, year):
    return rendering.frame(driver, vision, directory / f'paint-{year}.png', lambda image: prior.paint(image, vision, year))


def next_year(driver, vision, directory, year):
    driver.click(890, 584)
    bloom.capture.settled_round(driver, vision, directory, year)
    presentation = view(driver, vision, directory, year)
    state, tiles = prior.snapshot(driver, original.native(driver))
    state['capital_guard_presentation'] = presentation
    return state, tiles


def capture_case(args, case, manifest, prior_output, directory):
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = SecondGuardDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(data)
        original.setup(driver, observer, vision, directory, manifest['input']['fixture']['reference_rng_seed'])
        original.timing.hold_units(driver)
        presentation = view(driver, vision, directory, 2101)
        before = original.native(driver)
        held, entry = prior.snapshot(driver, before)
        held['capital_guard_presentation'] = presentation
        prepared, staged = prior.snapshot(driver, prior.stage(driver, before, manifest['input']['fixture']))
        driver.arm_after_hold(0)
        first, first_tiles = next_year(driver, vision, directory, 2102)
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'ready-2103.png')
        second, second_tiles = next_year(driver, vision, directory, 2103)
        frames = ((held, entry), (prepared, staged), (first, first_tiles))
        prefix = []
        for spec, (state, tiles) in zip(manifest['input']['checkpoints'], frames, strict=True):
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            prefix.append({**spec, 'state': state})
        second['terrain'] = rendering.contract.terrain(entry, second_tiles)
        second['second_round_terrain'] = rendering.contract.terrain(first_tiles, second_tiles)
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'prefix': prefix, 'second': second, 'events': events},
                                                            indent=2) + '\n')
        old_events = prior_output['checkpoints'][-1]['state']['capital_guard_trace']['events']
        first['capital_guard_trace'] = prior.contract.normalize(prefix, manifest['input']['fixture'], events[:len(old_events)])
        if {'checkpoints': prefix} != prior_output:
            raise ProtocolError('Original second-round Hive trace differs from its frozen first-round prefix')
        points = [{**spec, 'state': state} for spec, state in zip(case['input']['checkpoints'], (first, second), strict=True)]
        second['second_guard_trace'] = contract.normalize(points, case['input']['fixture'], events[len(old_events):])
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prefix_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        return metadata, output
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
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive guard second-round case')
    initial = fingerprint()
    manifests = read_json(prior.contract.CASES)
    previous = read_json(contract.PREFIX_RECORD)
    if previous['repeat'] != 2 or previous['reference']['adapter_sha256'] != prior.fingerprint():
        raise ProtocolError('Original Hive second round requires the exact frozen first turn')
    expected = validate_observations(previous, manifests)
    prior_cases = {case['id']: case for case in manifests['cases']}
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        prefix = case['input']['fixture']['prefix_case']
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, prior_cases[prefix], expected[prefix], directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Hive second-round pair changed source, map or runtime')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive second-round recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive second-round case failed: {error}', file=sys.stderr)
        raise
