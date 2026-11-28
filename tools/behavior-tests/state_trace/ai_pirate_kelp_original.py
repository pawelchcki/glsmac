#!/usr/bin/env python3
"""Record original Pirate Sea Former assignment and construction of a Kelp Farm."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_pirate_kelp_contract as contract, ai_pirate_naval_original as naval
from state_trace import ai_rival_founding_original as coast, ai_rival_former_original as former
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_pods_original as pods
from state_trace import ai_opening_original as opening, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as sources
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-pirate-kelp-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_pirate_kelp_win.py'


def fingerprint():
    digest = hashlib.sha256(naval.fingerprint().encode('ascii') + former.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER, Path(sources.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class KelpDriver(former.FormerDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_starting_unit(game, bonus):
    matching = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'pirates.txt']
    if len(matching) != 1 or bonus != {'faction': 'PIRATES', 'starting_unit_id': 4, 'technology': 'Ecology'}:
        raise ProtocolError('Original Kelp input lacked the declared Sea Former and Ecology source bonus')
    path = matching[0]
    lines, rows = sources.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip('\r\n')
    fields = {part.strip() for part in content.split(',')}
    if ';' in content or 'UNIT' in fields or bonus['technology'] in fields:
        raise ProtocolError('Unexpected original Pirates faction source record')
    lines[index] = (f"{content.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}, "
                    f"TECH, {bonus['technology']}" + raw[len(content):])
    edited = ''.join(lines).encode('latin1')
    path.write_bytes(edited)
    return hashlib.sha256(edited).hexdigest()


def read_definitions(driver, action):
    memory = original.NativeMemory(driver)
    try:
        work = former.TERRAFORM_TABLE + action * former.TERRAFORM_STRIDE
        definition = {'id': action, 'land_name': memory.text(memory.image_word(work)),
                      'sea_name': memory.text(memory.image_word(work + 4)), 'item_bit': memory.image_word(work + 16)}
        unit_table = opening.UNIT_DEFINITIONS + naval.PROTOTYPE_STRIDE * contract.SEA_FORMER
        name = original.token(memory.text(memory.address(unit_table)))
        chassis = memory.read(memory.address(unit_table + 36), 1)[0]
        if not 0 <= chassis < 9:
            raise ProtocolError('Original Sea Former had an invalid chassis index')
        speed, domain = memory.read(memory.address(naval.CHASSIS_TABLE + naval.CHASSIS_STRIDE * chassis + 72), 2)
        return definition, {'id': contract.SEA_FORMER, 'name': name, 'chassis_id': chassis,
                            'chassis_speed': speed, 'domain': domain}
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = KelpDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        terrain = coast.coastal_ridge_map({tuple(site) for site in fixture['mineral_resource_input_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        roster_hash = naval.stage_roster(game, fixture['roster_substitution'])
        bonus_hash = stage_starting_unit(game, fixture['source_bonus'])
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        turn = raw['turn']
        points = []
        start_tile = tuple(fixture['watch']['start_tile'])
        work_tile = tuple(fixture['watch']['work_tile'])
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
            world = naval.census(driver, raw)
            by_slot = {unit['runtime_id']: unit['work'] for unit in raw['units']}
            for unit in world['units']:
                unit['work_counter'] = by_slot[unit['native_slot']]
            tiles = locations.tiles_at_checkpoint(driver, raw['map'])['tiles']
            by_xy = {(row[1], row[2]): row for row in tiles}
            world['sea_former_tiles'] = {name: dict(naval.tile_state(by_xy[tile]), items=by_xy[tile][9])
                                         for name, tile in (('port', start_tile), ('work', work_tile))}
            if turn == 1:
                world['terrain_census'] = coast.terrain_census(tiles)
            points.append({'id': label, 'after_action': label, 'state': world})
        definition, hull = read_definitions(driver, fixture['watch']['action'])
        points[-1]['state']['pirate_kelp_work'] = contract.normalize(driver.finish(), points, definition, hull)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), roster_input_sha256=roster_hash,
                        pirates_bonus_sha256=bonus_hash)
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
    if request['cases'] != json.loads(contract.CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Pirate Kelp input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original Pirate Kelp artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Pirate Kelp observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-pirate-kelp-v1', adapter_sha256=initial,
                        observation='Original Pirate Sea Former departure, Kelp Farm assignment, work and exact tile completion.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Pirate Kelp trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
