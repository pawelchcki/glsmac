#!/usr/bin/env python3
"""Record the original home-bound Crawler’s resource change and mineral upkeep."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_crawler_minerals_contract as contract
from state_trace import ai_rival_former_original as former
from state_trace import ai_supply_crawler_original as prior
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_crawler_minerals_win.py'
ORIGINAL = prior.ORIGINAL
CONVOY_SELECTOR_OFFSET = 38


def fingerprint():
    digest = hashlib.sha256((prior.fingerprint() + former.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class MineralDriver(prior.CrawlerDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def convoy_selector(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        address = memory.address(prior.UNITS.UNIT_TABLE + contract.prior.CRAWLER * prior.UNITS.UNIT_STRIDE)
        return memory.read(address + CONVOY_SELECTOR_OFFSET, 1)[0]
    finally:
        memory.close()


def stage_resource(driver, raw, arrived, change):
    mine = former.work_definition(driver, contract.MINE['id'])
    if mine != contract.MINE:
        raise ProtocolError('Original Crawler resource fixture could not verify the loaded Mine definition')
    tile = arrived['terrain']['route_tiles'][-1]
    actor = raw['units'][contract.prior.CRAWLER]
    if (raw['turn'] != change['turn'] or tile[1:3] != change['tile'] or tile[9] != change['before_items']
            or (actor['owner'], actor['prototype_id'], actor['order_code'], [actor['x'], actor['y']])
                != (2, 5, 0, change['tile'])):
        raise ProtocolError('Original Crawler resource fixture missed its genuine arrival or native land tile')
    expected_items = (tile[9] & ~prior.pods.NUTRIENT_RESOURCE) | prior.pods.MINERAL_RESOURCE | mine['item_bit']
    if expected_items != change['after_items']:
        raise ProtocolError('Original Crawler resource fixture has an undeclared mine or resource change')
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        grid = memory.image_word(prior.LOCATIONS.MAP_TILE_POINTER)
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                prior.shared.placement.wait_private_stop(process)
                expected = prior.LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
                current, = [row for row in expected if row[1:3] == change['tile']]
                addr = grid + current[0] + prior.pods.MAP_ITEM_OFFSET
                if current != tile or memory.word(addr) != change['before_items']:
                    raise ProtocolError('Original Crawler resource target differs from the captured native word')
                current[9] = expected_items
                payload = struct.pack('<I', expected_items)
                if (os.pwrite(writer.fileno(), payload, addr) != len(payload)
                        or prior.LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles'] != expected):
                    raise ProtocolError('Original Crawler resource fixture changed an unrelated native tile field')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    if ORIGINAL.native(driver) != raw:
        raise ProtocolError('Original Crawler resource fixture changed unrelated actors or cities')
    return mine


def capture(args, case, directory):
    fixture = case['input']['fixture']
    contract.check_input(fixture)
    with ExitStack() as cleanup:
        driver = MineralDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = prior.pods.ColonyVision()
        cleanup.callback(vision.vision.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = prior.pods.farm_resource_map({tuple(xy) for xy in fixture['mineral_resource_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        source = prior.scenario_source(game, fixture['source_bonus'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        ORIGINAL.timing.hold_units(driver)
        prior.shared.COMBAT.opening.wait_turn_complete(driver, vision, directory / 'held-control.png')
        points, raw, state, mine = [], None, None, None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            turn = contract.CHECKPOINTS[phase]
            if phase == 'prepared':
                prior.stage_home(driver, raw)
            elif phase == 'resource-prepared':
                mine = stage_resource(driver, raw, state, fixture['resource_input'])
            elif turn > 1:
                if turn == 2:
                    driver.arm_after_hold(contract.prior.CRAWLER)
                prior.pods.stock.advance_round(driver, vision, directory, f'advance-{turn}', turn)
            raw, state = prior.observe(driver, vision, directory, phase, turn)
            state['convoy_resource'] = {'selector': convoy_selector(driver)}
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events, mine=mine), indent=2) + '\n')
        state['crawler_minerals_trace'] = contract.normalize(points, fixture, events, mine)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), hive_source_sha256=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Crawler mineral case')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='crawler-minerals-', dir=args.artifacts))
    case, = request['cases']
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Crawler mineral recorder changed during capture')
    write_response(dict(metadata, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Crawler mineral capture failed: {error}', file=sys.stderr)
        raise
