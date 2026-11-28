#!/usr/bin/env python3
"""Record the original Hive Mine assignment and completion on a farm tile."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_rival_mine_contract as contract
from state_trace import ai_rival_former_original as former, ai_rival_pods_original as pods
from state_trace import ai_rival_infrastructure_original as infrastructure
from state_trace import ai_rival_expansion_stock_original as stock
from state_trace import ai_opening_original as opening, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-rival-mine-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_rival_mine_win.py'


def fingerprint():
    digest = hashlib.sha256(infrastructure.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class MineDriver(former.FormerDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = MineDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        mineral_sites = {tuple(site) for site in fixture['mineral_resource_sites']}
        terrain = pods.farm_resource_map(mineral_sites)
        (maps / 'PLANET.MP').write_bytes(terrain)
        bonus = former.stage_source_bonus(game, fixture)
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        census = pods.read_initial_census(driver, raw, mineral_sites)
        turn = raw['turn']
        points = []
        for action in case['input']['actions']:
            label, kind = action['id'], action['kind']
            if kind == 'hold-human-and-end-turn':
                if turn == fixture['watch']['from_turn']:
                    stock.prepare_round(driver, vision, directory, label)
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
                    driver.arm_after_hold(contract.pick_former(raw['units'])['runtime_id'])
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            raw = original.stable(driver, vision, directory / f'{label}.png', 45, turn)
            world = stock.colony_state(driver, raw)
            by_slot = {unit['runtime_id']: unit['work'] for unit in raw['units']}
            for unit in world['units']:
                unit['work_counter'] = by_slot[unit['native_slot']]
            world['former_work_tile'] = infrastructure.map_sample(driver, raw, fixture['watch']['tile'])
            if turn == 1:
                world['initial_tile_census'] = census
            points.append({'id': label, 'after_action': label, 'state': world})
        definition = former.work_definition(driver, fixture['watch']['action'])
        points[-1]['state']['rival_mine'] = contract.normalize(driver.finish(), points, definition)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, hive_input_sha256=bonus, map_sha256=hashlib.sha256(terrain).hexdigest()), output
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
        raise ProtocolError('Undeclared original AI Mine input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI Mine artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI Mine observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-rival-mine-v1', adapter_sha256=initial,
                        observation='Original Hive Mine order, work progress and native tile completion.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI Mine trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
