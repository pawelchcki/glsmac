#!/usr/bin/env python3
"""Record the original Pirates Sea Escape Pod's first sea-base founding."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_pirate_sea_founding_contract as contract, ai_pirate_naval_original as naval
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_pods_original as pods
from state_trace import ai_rival_founding_original as coast, ai_opening_original as opening
from state_trace import original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-pirate-sea-founding-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_pirate_sea_founding_win.py'


def fingerprint():
    digest = hashlib.sha256(naval.fingerprint().encode('ascii') + coast.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SeaFoundingDriver(coast.FoundingDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def snapshot(driver, raw):
    world = naval.census(driver, raw)
    tiles = locations.tiles_at_checkpoint(driver, raw['map'])['tiles']
    by_xy = {(row[1], row[2]): row for row in tiles}
    sea_units = [u for u in world['units'] if u['owner'] == contract.OWNER and u['prototype_id'] in contract.naval.DESIGNS]
    bases = [b for b in world['bases'] if b['owner'] == contract.OWNER]
    world['pirate_sites'] = {name: [naval.tile_state(by_xy[row['x'], row['y']]) for row in entities]
                              for name, entities in (('bases', bases), ('sea_units', sea_units))}
    if world['turn'] == 1:
        world['terrain_census'] = coast.terrain_census(tiles)
    return world, {xy: dict(naval.tile_state(row), items=row[9]) for xy, row in by_xy.items()}


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = SeaFoundingDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        terrain = coast.coastal_ridge_map({tuple(site) for site in fixture['mineral_resource_input_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        source_hash = naval.stage_roster(game, fixture['roster_substitution'])
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        points, tile_reads = [], []
        turn = raw['turn']
        for action in case['input']['actions']:
            label = action['id']
            if action['kind'] == 'hold-human-and-end-turn':
                stock.prepare_round(driver, vision, directory, label)
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
                driver.arm_after_hold(contract.pick_pod(raw['units'])['runtime_id'])
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            raw = original.stable(driver, vision, directory / f'{label}.png', 45, turn)
            state, tiles = snapshot(driver, raw)
            points.append({'id': label, 'after_action': label, 'state': state})
            tile_reads.append(tiles)
        before, after = (point['state'] for point in points)
        after['pirate_sea_founding'] = contract.normalize(driver.finish(), before, after, *tile_reads)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), roster_input_sha256=source_hash), output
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
        raise ProtocolError('Undeclared original Pirate sea founding input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original Pirate colony artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Pirate sea founding observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-pirate-sea-founding-v1', adapter_sha256=initial,
                        observation='Original Sea Escape Pod shelf movement, base creation, vehicle removal and compaction.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Pirate sea founding trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
