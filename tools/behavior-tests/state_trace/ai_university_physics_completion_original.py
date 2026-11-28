#!/usr/bin/env python3
"""Record the original University's ordinary Applied Physics completion."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_research_completion_original as completion, ai_university_research_variant_original as prior
from state_trace import ai_university_physics_completion_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_university_physics_completion_win.py'
original, rendering, bloom = prior.original, prior.rendering, prior.bloom


def fingerprint():
    digest = hashlib.sha256((prior.fingerprint() + completion.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class PhysicsDriver(completion.CompletionDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def names(driver):
    memory = original.NativeMemory(driver)
    technology = prior.technology
    try:
        return {identity: memory.text(memory.image_word(technology.TECH_DEFINITIONS + identity * technology.TECH_STRIDE + 4))
                for identity in contract.TECH_NAMES}
    finally:
        memory.close()


def check_prefix(points, previous):
    for observed, frozen in zip(points[:len(previous)], previous, strict=True):
        base = prior.contract.prior_world(frozen['state'])
        if observed['id'] != frozen['id'] or prior.contract.prior_world(observed['state']) != base:
            raise ProtocolError(f"Original University Applied Physics route diverged from the frozen research prefix at {observed['id']}")


def capture(args, case, guard_fixture, prefix, directory):
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = PhysicsDriver(args.assets, args.wine, directory)
        game_maps = driver.work / 'game/maps'
        for path in game_maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (game_maps / 'PLANET.MP').write_bytes(data)
        fixture = case['input']['fixture']
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        held_paint = prior.prior.view(driver, vision, directory, 2101)
        raw = original.native(driver)
        held, entry = prior.guard.snapshot(driver, raw)
        held['capital_guard_presentation'] = held_paint
        staged, prepared = prior.guard.snapshot(driver, prior.guard.stage(driver, raw, guard_fixture))
        frames = {'held': (held, entry), 'prepared': (staged, prepared)}
        prior_tiles = None
        for turn in range(2, fixture['completion_turn'] + 1):
            year = 2100 + turn
            original.timing.hold_units(driver)
            bloom.opening.wait_turn_complete(driver, vision, directory / f'ready-{year}.png')
            if turn == fixture['completion_turn']:
                driver.arm_after_hold(0)
            state, tiles = prior.prior.next_year(driver, vision, directory, year)
            if turn == 3:
                state['second_round_terrain'] = rendering.contract.terrain(prior_tiles, tiles)
            frames[f'resolved-{year}'] = state, tiles
            prior_tiles = tiles
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            state['university_locations'] = prior.view_university(state, tiles)
            points.append({**spec, 'state': state})
        definitions = names(driver)
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'points': points, 'events': events, 'definitions': definitions},
                                                            indent=2) + '\n')
        check_prefix(points, prefix)
        points[-1]['state']['university_physics_completion'] = contract.normalize(points, fixture, events, definitions)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prior_research_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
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
        raise ProtocolError('Undeclared original University Applied Physics completion input')
    initial = fingerprint()
    case, = request['cases']
    prefix_record, prefix_cases = read_json(contract.PREFIX_RECORD), read_json(prior.contract.CASES)
    if prefix_record['repeat'] != 2 or prefix_record['reference']['adapter_sha256'] != prior.fingerprint():
        raise ProtocolError('Original University Applied Physics case needs the exact earlier research variant')
    outputs = validate_observations(prefix_record, prefix_cases)
    parent = next(item for item in prefix_cases['cases'] if item['id'] == contract.PREFIX_CASE)
    guard_cases = read_json(prior.guard.contract.CASES)['cases']
    guard_id = parent['input']['fixture']['guard_first_case']
    guard_fixture = next(item['input']['fixture'] for item in guard_cases if item['id'] == guard_id)
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='physics-completion-', dir=args.artifacts))
    metadata, output = capture(args, case, guard_fixture, outputs[parent['id']]['checkpoints'], directory)
    if fingerprint() != initial:
        raise ProtocolError('Original University Applied Physics recorder changed during capture')
    write_response(dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original University Applied Physics case failed: {error}', file=sys.stderr)
        raise
