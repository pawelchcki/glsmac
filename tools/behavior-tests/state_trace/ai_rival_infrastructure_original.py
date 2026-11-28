#!/usr/bin/env python3
"""Record original Peacekeeper Road and Solar Collector actions on a farm tile."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_rival_infrastructure_contract as contract
from state_trace import ai_rival_former_original as former, ai_rival_pods_original as pods
from state_trace import ai_rival_expansion_stock_original as stock
from state_trace import ai_opening_original as opening, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as source_inputs
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-rival-infrastructure-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_rival_infrastructure_win.py'


def fingerprint():
    digest = hashlib.sha256(former.fingerprint().encode('ascii') + pods.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class InfrastructureDriver(former.FormerDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_source_bonus(game, bonus):
    paths = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'peace.txt']
    if len(paths) != 1 or bonus != {'faction': 'PEACE', 'starting_unit_id': 1, 'technology': 'Ecology'}:
        raise ProtocolError('Original infrastructure source fixture did not identify the declared Peacekeeper bonus')
    path = paths[0]
    lines, rows = source_inputs.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip('\r\n')
    fields = {part.strip() for part in content.split(',')}
    if ';' in content or 'UNIT' in fields or bonus['technology'] in fields:
        raise ProtocolError('Original Peacekeeper source record already contains a fixture bonus')
    lines[index] = (f"{content.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}, "
                    f"TECH, {bonus['technology']}" + raw[len(content):])
    modified = ''.join(lines).encode('latin1')
    path.write_bytes(modified)
    return hashlib.sha256(modified).hexdigest()


def map_sample(driver, raw, coordinates):
    matches = [row for row in locations.tiles_at_checkpoint(driver, raw['map'])['tiles'] if row[1:3] == coordinates]
    if len(matches) != 1:
        raise ProtocolError('Original infrastructure tile is missing from the independently read map')
    _, x, y, climate, contour, region, visibility, owner, occupant, items, _ = matches[0]
    return {'x': x, 'y': y, 'altitude': climate >> 5, 'contour': contour, 'region': region, 'visibility_mask': visibility,
            'territory_owner_slot': owner, 'occupant_slot': occupant, 'items': items}


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = InfrastructureDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        mineral_sites = {tuple(site) for site in fixture['mineral_resource_sites']}
        terrain = pods.farm_resource_map(mineral_sites)
        (maps / 'PLANET.MP').write_bytes(terrain)
        bonus = stage_source_bonus(game, fixture['source_bonus'])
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
            world['former_work_tile'] = map_sample(driver, raw, fixture['watch']['tile'])
            if turn == 1:
                world['initial_tile_census'] = census
            points.append({'id': label, 'after_action': label, 'state': world})
        definitions = [former.work_definition(driver, action) for action in fixture['watch']['actions']]
        points[-1]['state']['rival_infrastructure'] = contract.normalize(driver.finish(), points, definitions)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, peace_input_sha256=bonus, map_sha256=hashlib.sha256(terrain).hexdigest()), output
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
        raise ProtocolError('Undeclared original AI infrastructure input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI infrastructure artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI infrastructure observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-rival-infrastructure-v1', adapter_sha256=initial,
                        observation='Original Peacekeeper first Road and Solar Collector order, work and native tile changes.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI infrastructure trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
