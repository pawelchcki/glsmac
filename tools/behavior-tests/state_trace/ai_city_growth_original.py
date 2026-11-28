#!/usr/bin/env python3
"""Record original University growth, the new worked tile, and its native resource effects."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_city_growth_contract as contract, ai_rival_pods_original as pods
from state_trace import ai_rival_expansion_stock_original as stock
from state_trace import ai_turn_order_original as tracing, ai_opening_original as opening, original
from state_trace import world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-city-growth-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_city_growth_win.py'
WORKED_X = 0x0066EFBC
WORKED_Y = 0x0066F440
BASE_TABLE = 0x0097D040
BASE_STRIDE = 308
CITY_TILE_COUNT = 21


def fingerprint():
    digest = hashlib.sha256(pods.fingerprint().encode('ascii') + tracing.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CityGrowthDriver(tracing.DebugDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError('Original AI city growth observer did not finish cleanly')
        rows = [json.loads(line) for line in self.events.read_text(encoding='utf-8').splitlines()]
        if (len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}]
                or rows[-1] != {'kind': 'finished'}):
            raise ProtocolError('Incomplete original AI city growth capture')
        return rows[2:-1]


def university_base(raw):
    bases = [base for base in raw['bases'] if (base['owner'], base['x'], base['y']) == (3, *contract.BASE_LOCATION)]
    if len(bases) != 1:
        raise ProtocolError('Original growth fixture lacks University Base')
    return bases[0]


def read_tile_offsets(memory):
    size = CITY_TILE_COUNT * 4
    axes = []
    for original_address in (WORKED_X, WORKED_Y):
        address = memory.address(original_address)
        mapped = [flags for start, end, flags in memory.mappings if start <= address and address + size <= end]
        if len(mapped) != 1 or not mapped[0].startswith('r-'):
            raise ProtocolError('Original city tile offsets escaped their pinned read-only image mapping')
        raw = os.pread(memory.file.fileno(), size, address)
        if len(raw) != size:
            raise ProtocolError('Incomplete original city tile-offset table read')
        axes.append(struct.unpack(f'<{CITY_TILE_COUNT}i', raw))
    return list(zip(*axes, strict=True))


def city_work(driver, raw):
    city = university_base(raw)
    memory = original.NativeMemory(driver)
    try:
        base = contract.decode_base(memory.read(memory.address(BASE_TABLE + BASE_STRIDE * city['runtime_id']), BASE_STRIDE))
        offsets = read_tile_offsets(memory)
    finally:
        memory.close()
    if (base['owner'], base['x'], base['y'], base['population'], base['mask']) != (
            city['owner'], city['x'], city['y'], city['population'], city['worked_mask']):
        raise ProtocolError('Original city growth fields disagreed with the independent all-player census')
    if offsets[0] != (0, 0) or len(set(offsets)) != CITY_TILE_COUNT:
        raise ProtocolError('Original city tile table did not identify 21 unique radius offsets')
    tiles = locations.tiles_at_checkpoint(driver, raw['map'])['tiles']
    by_xy = {(tile[1], tile[2]): tile for tile in tiles}
    worked = []
    for bit, (dx, dy) in enumerate(offsets):
        if base['mask'] & (1 << bit):
            x, y = (base['x'] + dx) % raw['map']['width'], base['y'] + dy
            tile = by_xy.get((x, y))
            if tile is None:
                raise ProtocolError('Original worked tile mask mapped outside the observed world')
            worked.append(dict(bit=bit, x=x, y=y, items=tile[9]))
    return dict(base=base, worked_tiles=worked)


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = CityGrowthDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        mineral_sites = {tuple(site) for site in fixture['mineral_resource_sites']}
        map_data = pods.farm_resource_map(mineral_sites)
        (maps / 'PLANET.MP').write_bytes(map_data)
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        census = pods.read_initial_census(driver, raw, mineral_sites)
        turn = raw['turn']
        checkpoints = []
        for action in case['input']['actions']:
            kind, point = action['kind'], action['id']
            if kind == 'hold-human-and-end-turn':
                if turn == fixture['watch']['from_turn']:
                    stock.prepare_round(driver, vision, directory, point)
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, directory / f'{point}-held.png')
                    driver.arm_after_hold(university_base(raw)['runtime_id'])
                turn += 1
                stock.advance_round(driver, vision, directory, point, turn)
            raw = original.stable(driver, vision, directory / f'{point}.png', 45, turn)
            state = stock.colony_state(driver, raw)
            state['university_city_work'] = city_work(driver, raw)
            if turn == 1:
                state['initial_tile_census'] = census
            checkpoints.append({'id': point, 'after_action': point, 'state': state})
        before, after = (point['state'] for point in checkpoints[-2:])
        after['university_growth_trace'] = contract.normalize_events(driver.finish(), before, after)
        output = {'checkpoints': checkpoints}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest())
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
        raise ProtocolError('Undeclared original AI city growth input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI city growth artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI city growth observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-city-growth-v1', adapter_sha256=initial,
                        observation='Original University population write, worked mask and native intake effects through growth.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI city growth trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
