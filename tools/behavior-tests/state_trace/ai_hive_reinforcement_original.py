#!/usr/bin/env python3
"""Record the original Hive capital Scout birth and autonomous same-round dispatch."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_reinforcement_contract as contract, ai_university_physics_completion_original as prior
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_reinforcement_win.py'
original, bloom, rendering = prior.original, prior.bloom, prior.rendering
variant, guard = prior.prior, prior.prior.guard


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD,
                 DIRECTORY / 'ai_pirate_naval_win.py'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ReinforcementDriver(prior.PhysicsDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def coordinates(state, tiles):
    by_xy = {tuple(row[1:3]): row for row in tiles}
    return {
        domain: {row['id']: {'tile': [row['x'], row['y']], 'visibility_mask': by_xy[row['x'], row['y']][6]}
                 for row in state[domain]} for domain in ('bases', 'units')
    }


def capture(args, case, baseline, guard_fixture, directory):
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = ReinforcementDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(data)
        fixture = case['input']['fixture']
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        paint = variant.prior.view(driver, vision, directory, 2101)
        raw = original.native(driver)
        held, entry = guard.snapshot(driver, raw)
        held['capital_guard_presentation'] = paint
        prepared, staged = guard.snapshot(driver, guard.stage(driver, raw, guard_fixture))
        prefix = {'held': (held, entry), 'prepared': (prepared, staged)}
        previous_tiles = None
        for year in range(2102, 2106):
            original.timing.hold_units(driver)
            bloom.opening.wait_turn_complete(driver, vision, directory / f'ready-{year}.png')
            if year == 2105:
                driver.arm_after_hold(0)
            state, tiles = variant.prior.next_year(driver, vision, directory, year)
            if year == 2103:
                state['second_round_terrain'] = rendering.contract.terrain(previous_tiles, tiles)
            prefix[f'resolved-{year}'] = state, tiles
            previous_tiles = tiles
        points = []
        for reference in baseline:
            identity = reference['id']
            state, tiles = prefix[identity]
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            state['university_locations'] = variant.view_university(state, tiles)
            if state != reference['state']:
                raise ProtocolError(f'Original Hive reinforcement world differs from its frozen prefix at {identity}')
        for spec in case['input']['checkpoints']:
            state, tiles = prefix[spec['id']]
            state['reinforcement_locations'] = coordinates(state, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['hive_reinforcement'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prior_physics_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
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
        raise ProtocolError('Undeclared original Hive reinforcement case')
    initial = fingerprint()
    case, = request['cases']
    previous, manifests = read_json(contract.PREFIX_RECORD), read_json(prior.contract.CASES)
    if previous['repeat'] != 2 or previous['reference']['adapter_sha256'] != prior.fingerprint():
        raise ProtocolError('Original Hive reinforcement needs the exact frozen original campaign')
    outputs = validate_observations(previous, manifests)
    prefix = outputs[contract.PREFIX_CASE]['checkpoints'][:6]
    guard_cases = read_json(guard.contract.CASES)['cases']
    fixture = next(item['input']['fixture'] for item in guard_cases if item['input']['fixture']['bilateral_flags'] == 24)
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='hive-reinforcement-', dir=args.artifacts))
    metadata, output = capture(args, case, prefix, fixture, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive reinforcement recorder changed during capture')
    write_response(dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive reinforcement failed: {error}', file=sys.stderr)
        raise
