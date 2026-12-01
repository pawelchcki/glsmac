#!/usr/bin/env python3
"""Record an original Hive Supply Crawler route and its receiving base’s upkeep."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_hive_chopper_original as shared
from state_trace import ai_rival_pods_original as pods
from state_trace import ai_supply_crawler_contract as contract
from state_trace import ai_city_growth_contract as growth
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_supply_crawler_win.py'
ORIGINAL, UNITS, LOCATIONS = shared.ORIGINAL, shared.UNITS, shared.LOCATIONS


def fingerprint():
    digest = hashlib.sha256((shared.fingerprint() + pods.fingerprint()).encode())
    for path in (Path(__file__), Path(growth.__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CrawlerDriver(shared.ChopperDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def scenario_source(game, bonus):
    if bonus != contract.BONUS:
        raise ProtocolError('Undeclared original Hive Crawler grant')
    path, = [file for file in game.iterdir() if file.is_file() and file.name.lower() == 'hive.txt']
    lines, rows = shared.sources.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    row = raw.rstrip('\r\n')
    fields = {part.strip() for part in row.split(',')}
    if ';' in row or 'UNIT' in fields or bonus['technology'] in fields:
        raise ProtocolError('Original Hive faction source already grants the declared starting input')
    lines[index] = (f"{row.rstrip().rstrip(',')}, TECH, {bonus['technology']}, "
                    f"UNIT, {bonus['starting_unit_id']}" + raw[len(row):])
    data = ''.join(lines).encode('latin1')
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def stage_home(driver, raw):
    crawler = raw['units'][contract.CRAWLER]
    base = raw['bases'][contract.BASE]
    if (raw['turn'] != 1 or (crawler['owner'], crawler['prototype_id'], crawler['x'], crawler['y'])
        != (2, contract.DESIGN['id'], *contract.PATH[0])
        or (base['owner'], base['x'], base['y']) != (2, *contract.PATH[0])):
        raise ProtocolError('Original Hive Crawler and receiving base missed the declared owner or tile')
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        address = memory.address(UNITS.UNIT_TABLE + contract.CRAWLER * UNITS.UNIT_STRIDE)
        offset = UNITS.HOME_BASE_OFFSET
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                shared.placement.wait_private_stop(process)
                before = memory.read(address, UNITS.UNIT_STRIDE)
                if struct.unpack_from('<h', before, offset)[0] != -1:
                    raise ProtocolError('Original Hive Crawler has an unexpected existing home')
                payload = struct.pack('<h', contract.BASE)
                expected = before[:offset] + payload + before[offset + 2:]
                if (os.pwrite(writer.fileno(), payload, address + offset) != len(payload)
                        or memory.read(address, UNITS.UNIT_STRIDE) != expected):
                    raise ProtocolError('Original Hive Crawler home input did not read back exactly')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    if ORIGINAL.native(driver) != raw:
        raise ProtocolError('Original Hive Crawler home input changed unrelated all-player state')


def runtime_projection(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        address = memory.address(UNITS.UNIT_TABLE + contract.CRAWLER * UNITS.UNIT_STRIDE)
        row = memory.read(address, UNITS.UNIT_STRIDE)
        design_address = memory.address(shared.psi.opening.UNIT_DEFINITIONS
                                        + shared.psi.PROTOTYPE_STRIDE * contract.DESIGN['id'])
        definition = memory.read(design_address, shared.psi.PROTOTYPE_STRIDE)
        components = list(definition[36:40])
        model = memory.address(shared.designs.CHASSIS_TABLE + shared.designs.CHASSIS_STRIDE * components[0])
        speed, domain = memory.read(model + 72, 2)
        design = {'id': contract.DESIGN['id'], 'name': memory.text(design_address), 'components': components,
                  'abilities': struct.unpack_from('<I', definition, 32)[0], 'chassis_speed': speed, 'domain': domain}
        base = memory.address(UNITS.BASE_TABLE + contract.BASE * UNITS.BASE_STRIDE)
        return {
            'design': design,
            'crawler_order': {'order_words': [struct.unpack_from('<h', row, offset)[0] for offset in (20, 28)],
                              'adjacent_order_bytes': list(row[18:20]), 'work': row[37]},
            'hive_resources': growth.decode_base(memory.read(base, UNITS.BASE_STRIDE)),
        }
    finally:
        memory.close()


def observe(driver, vision, directory, phase, turn):
    previous, failure = None, None
    frame = directory / f'{phase}.png'
    deadline = time.monotonic() + 38
    named = {tuple(xy) for xy in contract.PATH}
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        diplomacy = shared.LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != turn or diplomacy['modal'] or diplomacy['session']:
                raise VisionError('Original Supply Crawler map has not settled')
            with vision.Image.open(frame) as picture:
                paint = shared.map_ui.paint(picture.convert('RGB'), vision, 2100 + turn)
            state = pods.stock.colony_state(driver, deepcopy(raw))
            tiles = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
            terrain = {
                'tile_count': len(tiles),
                'route_tiles': [tile for tile in tiles if tuple(tile[1:3]) in named],
                'outside_tiles_sha256': hashlib.sha256(canonical([tile for tile in tiles if tuple(tile[1:3]) not in named]).encode()).hexdigest(),
            }
            state.update(runtime_projection(driver), diplomacy=diplomacy, terrain=terrain,
                         presentation={'paint': paint, 'native': shared.combat_ui.native_presentation(driver)})
            if state == previous:
                (directory / f'{phase}-tiles.private.json').write_text(json.dumps(tiles) + '\n')
                return raw, state
            previous = state
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original Supply Crawler {phase} did not settle: {failure}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    contract.check_input(fixture)
    with ExitStack() as cleanup:
        driver = CrawlerDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = pods.ColonyVision()
        cleanup.callback(vision.vision.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        mineral_sites = {tuple(xy) for xy in fixture['mineral_resource_sites']}
        terrain = pods.farm_resource_map(mineral_sites)
        (maps / 'PLANET.MP').write_bytes(terrain)
        source = scenario_source(game, fixture['source_bonus'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        ORIGINAL.timing.hold_units(driver)
        shared.COMBAT.opening.wait_turn_complete(driver, vision, directory / 'held-control.png')
        raw, points = None, []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            turn = contract.CHECKPOINTS[phase]
            if phase == 'prepared' and fixture['initial_home_slot'] == contract.BASE:
                stage_home(driver, raw)
            elif turn > 1:
                if turn == 2:
                    driver.arm_after_hold(contract.CRAWLER)
                pods.stock.advance_round(driver, vision, directory, f'advance-{turn}', turn)
            raw, state = observe(driver, vision, directory, phase, turn)
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['supply_crawler_trace'] = contract.normalize(points, fixture, events)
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
        raise ProtocolError('Undeclared original Hive Supply Crawler case')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request['cases']:
        folder = Path(tempfile.mkdtemp(prefix=case['id'] + '-', dir=args.artifacts))
        metadata, output = capture(args, case, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original Hive Crawler variants used different source or runtime properties')
        reference = metadata
        results.append(dict(id=case['id'], status='ok', output=output))
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Crawler recorder changed during its capture')
    write_response(dict(reference, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Crawler capture failed: {error}', file=sys.stderr)
        raise
