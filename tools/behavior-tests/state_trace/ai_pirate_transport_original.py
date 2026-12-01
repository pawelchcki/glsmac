#!/usr/bin/env python3
"""Trace the stock original Pirates Transport Foil and Scout after production."""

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
from state_trace import ai_pirate_naval_original as naval
from state_trace import ai_pirate_transport_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import workshop_transport_cargo_original as cargo
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_pirate_transport_win.py'
ORIGINAL, STOCK, LOCATIONS = naval.original, naval.stock, naval.locations
MAP_UI = shared.map_ui


def fingerprint():
    digest = hashlib.sha256((naval.fingerprint() + shared.fingerprint() + cargo.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class TransportDriver(naval.NavalDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def terrain_sites(driver, raw):
    tiles = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
    index = {tuple(row[1:3]): row for row in tiles}
    local = {tuple(xy) for xy in contract.SITES.values()}
    outside = [row[:4] + row[5:] for row in tiles if tuple(row[1:3]) not in local]
    summary = {'tile_count': len(tiles),
               'outside_tiles_except_contour_sha256': hashlib.sha256(canonical(outside).encode()).hexdigest(),
               'sites': {key: index[tuple(xy)] for key, xy in contract.SITES.items()}}
    return summary, tiles


def native_pair(driver, raw):
    memory = ORIGINAL.NativeMemory(driver)
    actors = []
    try:
        for slot, design in ((contract.SCOUT, 2), (contract.SHIP, 3)):
            row = raw['units'][slot]
            if (row['runtime_id'], row['owner'], row['prototype_id']) != (slot, 7, design):
                raise ProtocolError('Original Pirates Scout and Foil do not occupy their verified native slots')
            address = memory.address(cargo.UNIT_TABLE + slot * cargo.UNIT_STRIDE)
            xword = struct.unpack('<h', memory.read(address + cargo.BOARDING_WORD_OFFSET, 2))[0]
            yword = struct.unpack('<h', memory.read(address + cargo.BOARDING_WORD_OFFSET + 8, 2))[0]
            actors.append({'slot': slot, 'design': design, 'owner': 7, 'tile': [row['x'], row['y']],
                           'order': row['order_code'], 'spent': row['movement_spent'], 'damage': row['damage'],
                           'order_words': [xword, yword]})
    finally:
        memory.close()
    return actors


def prepare_offshore(driver, raw, destination):
    if destination != contract.SITES['offshore']:
        raise ProtocolError('Undeclared original Pirates transport placement')
    expected = deepcopy(raw)
    scout, foil = expected['units'][contract.SCOUT:contract.SHIP + 1]
    if (raw['turn'] != 4 or (scout['owner'], scout['prototype_id'], scout['x'], scout['y']) != (7, 2, *contract.SITES['port'])
            or (foil['owner'], foil['prototype_id'], foil['x'], foil['y'], foil['order_code'], foil['movement_spent'])
               != (7, 3, *contract.SITES['port'], 24, 9)):
        raise ProtocolError('Original Pirates transport placement missed the genuine production prefix')
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        grid = memory.image_word(LOCATIONS.MAP_TILE_POINTER)
        half_width = raw['map']['width'] // 2

        def tile(x, y):
            return grid + LOCATIONS.MAP_RECORD_BYTES * (half_width * y + x // 2)

        port, sea = (tile(*contract.SITES[label]) for label in ('port', 'offshore'))
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                shared.placement.wait_private_stop(process)

                def put(address, content):
                    memory.read(address, len(content))
                    if os.pwrite(writer.fileno(), content, address) != len(content) or memory.read(address, len(content)) != content:
                        raise ProtocolError('Original Pirates transport placement failed exact readback')

                tiles = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
                target_tile, = [row for row in tiles if row[1:3] == destination]
                sea_tile = memory.read(sea, LOCATIONS.MAP_RECORD_BYTES)
                if (memory.read(port + 8, 1)[0] & 3 != 3
                        or (sea_tile[0] >> 5, sea_tile[1], sea_tile[8] & 3) != (2, 50, 0)):
                    raise ProtocolError('Original Pirates transport placement needs an occupied port and empty shelf')
                put(sea + 8, struct.pack('<I', memory.word(sea + 8) | LOCATIONS.VEHICLE_PRESENT))
                put(sea + 2, bytes([(sea_tile[2] & 0xF0) | 7]))
                address = memory.address(cargo.UNIT_TABLE + contract.SHIP * cargo.UNIT_STRIDE)
                put(address, struct.pack('<hh', *destination))
                target_tile[8] = 7
                target_tile[9] |= LOCATIONS.VEHICLE_PRESENT
                if LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles'] != tiles:
                    raise ProtocolError('Original Pirates placement changed an unrelated native tile field')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    foil['x'], foil['y'] = destination
    if ORIGINAL.native(driver) != expected:
        raise ProtocolError('Original Pirates transport placement changed unrelated world state')


def paint(image, vision, year):
    glyph = MAP_UI.bloom.glyph
    city_color = MAP_UI.camera.BASE_LABEL_COLOR
    return MAP_UI.rendering.viewport({
        'mission-year': glyph(image, vision, f'MISSION YEAR {year}', (784, 726, 900, 741), MAP_UI.bloom.TEAL),
        'turn-complete': glyph(image, vision, 'TURN COMPLETE', (835, 576, 966, 592), (228, 104, 24)),
        'gaia-city': glyph(image, vision, "GAIA'S LANDING", (485, 321, 571, 336), city_color),
        'gaia-governor': glyph(image, vision, '(GOV: FORMERS)', (485, 335, 571, 350), city_color),
    })


def observe(driver, vision, directory, phase, turn):
    previous, failure = None, None
    frame = directory / f'{phase}.png'
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = ORIGINAL.native(driver)
        diplomacy = shared.LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != turn or diplomacy['modal'] or diplomacy['session']:
                raise VisionError('Original Pirates transport map has not settled')
            with vision.Image.open(frame) as picture:
                painted = paint(picture.convert('RGB'), vision, 2100 + turn)
            state = naval.census(driver, raw)
            terrain, tiles = terrain_sites(driver, raw)
            state.update(diplomacy=diplomacy, transport_pair={'actors': native_pair(driver, raw)},
                         terrain=terrain,
                         presentation={'paint': painted, 'native': shared.combat_ui.native_presentation(driver)})
            if state == previous:
                (directory / f'{phase}-tiles.private.json').write_text(json.dumps(tiles) + '\n')
                return raw, state
            previous = state
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original Pirates transport {phase} did not settle: {failure}')


def build_foil(driver, vision, directory, fixture):
    for turn in (2, 3):
        STOCK.advance_round(driver, vision, directory, f'advance-{turn}', turn)
    STOCK.prepare_round(driver, vision, directory, 'before-minerals')
    ORIGINAL.timing.hold_units(driver)
    naval.opening.wait_turn_complete(driver, vision, directory / 'before-minerals.png')
    raw = ORIGINAL.stable(driver, vision, directory / 'year-3-held.png', 45, 3)
    naval.stage_minerals(driver, vision, directory, raw, fixture['transport_mineral_input'])
    STOCK.advance_round(driver, vision, directory, 'build-foil', 4)
    STOCK.prepare_round(driver, vision, directory, 'before-deployment')
    ORIGINAL.timing.hold_units(driver)
    naval.opening.wait_turn_complete(driver, vision, directory / 'deployment-held.png')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    contract.check_input(fixture)
    with ExitStack() as cleanup:
        driver = TransportDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = naval.pods.ColonyVision()
        cleanup.callback(vision.vision.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = naval.coast.coastal_ridge_map({tuple(site) for site in fixture['mineral_resource_input_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        roster_source = naval.stage_roster(game, fixture['roster_substitution'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        build_foil(driver, vision, directory, fixture)
        points, raw = [], None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'prepared' and fixture['initial_foil_placement'] == contract.SITES['offshore']:
                prepare_offshore(driver, raw, fixture['initial_foil_placement'])
            elif phase == 'settled':
                driver.arm_after_hold(contract.SHIP)
                STOCK.advance_round(driver, vision, directory, 'deployment-round', 5)
            raw, state = observe(driver, vision, directory, phase, 5 if phase == 'settled' else 4)
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['pirate_transport_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), roster_input_sha256=roster_source,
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
        raise ProtocolError('Undeclared original Pirates transport fixture')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request['cases']:
        folder = Path(tempfile.mkdtemp(prefix=case['id'] + '-', dir=args.artifacts))
        metadata, output = capture(args, case, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original Pirates transport variants used different source or runtime properties')
        reference = metadata
        results.append(dict(id=case['id'], status='ok', output=output))
    if fingerprint() != initial:
        raise ProtocolError('Original Pirates transport recorder changed during its capture')
    write_response(dict(reference, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Pirates transport route failed: {error}', file=sys.stderr)
        raise
