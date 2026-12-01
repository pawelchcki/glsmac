#!/usr/bin/env python3
"""Record one original Pirates AI turn with a declared boarded Scout."""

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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_pirate_boarded_contract as contract
from state_trace import ai_pirate_transport_original as transport
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_pirate_boarded_win.py'
ORIGINAL, STOCK, LOCATIONS = transport.ORIGINAL, transport.STOCK, transport.LOCATIONS
SCOUT, SHIP, SITES = transport.contract.SCOUT, transport.contract.SHIP, transport.contract.SITES
SCOUT_ORDER_OFFSET = 17


def fingerprint():
    digest = hashlib.sha256(transport.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class BoardedDriver(transport.TransportDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(ORIGINAL.transport.runtime / 'pythonw.exe')]
        command.extend(map(ORIGINAL.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def prepare_boarded(driver, raw, fixture):
    location = fixture['initial_foil_placement']
    offshore = location == SITES['offshore']
    if offshore:
        transport.prepare_offshore(driver, raw, location)
        raw = ORIGINAL.native(driver)
    scout, foil = transport.native_pair(driver, raw)
    if ((scout['tile'], scout['order'], scout['spent'], scout['order_words'], scout['damage'])
        != (SITES['port'], 2, 3, [2, 72], 0)
        or (foil['tile'], foil['order'], foil['spent'], foil['order_words'], foil['damage'])
        != (location, 24, 9, SITES['port'], 0)):
        raise ProtocolError('Original Pirates boarding guard did not find the stock-built actors')
    expected = deepcopy(raw)
    memory = ORIGINAL.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        cargo = transport.cargo
        address = memory.address(cargo.UNIT_TABLE + SCOUT * cargo.UNIT_STRIDE)
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                transport.shared.placement.wait_private_stop(process)
                tiles = LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles']
                port, = [row for row in tiles if row[1:3] == SITES['port']]
                if port[9] & 3 != 3:
                    raise ProtocolError('Original Pirates cargo guard lost the Scout at its occupied port')
                before = memory.read(address, cargo.UNIT_STRIDE)
                after = bytearray(before)
                after[SCOUT_ORDER_OFFSET] = fixture['initial_cargo']['order']
                struct.pack_into('<h', after, cargo.BOARDING_WORD_OFFSET, fixture['initial_cargo']['link'])
                if offshore:
                    struct.pack_into('<hh', after, 0, *location)
                    grid = memory.image_word(LOCATIONS.MAP_TILE_POINTER)
                    occupancy = grid + port[0] + 8
                    port[9] &= ~LOCATIONS.VEHICLE_PRESENT
                    if os.pwrite(writer.fileno(), struct.pack('<I', port[9]), occupancy) != 4:
                        raise ProtocolError('Original Pirates cargo fixture did not clear the vacant port occupancy')
                for offset, length in ((0, 4), (SCOUT_ORDER_OFFSET, 1), (cargo.BOARDING_WORD_OFFSET, 2)):
                    payload = bytes(after[offset:offset + length])
                    if payload != before[offset:offset + length]:
                        if os.pwrite(writer.fileno(), payload, address + offset) != length:
                            raise ProtocolError('Original Pirates cargo fixture failed its exact actor write')
                if (memory.read(address, cargo.UNIT_STRIDE) != after
                        or LOCATIONS.tiles_at_checkpoint(driver, raw['map'])['tiles'] != tiles):
                    raise ProtocolError('Original Pirates cargo fixture changed unrelated actor or terrain fields')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    expected['units'][SCOUT].update(x=location[0], y=location[1], order_code=fixture['initial_cargo']['order'])
    actual = ORIGINAL.native(driver)
    if actual != expected:
        raise ProtocolError('Original Pirates cargo fixture affected unrelated world state')
    expected_scout = dict(scout, tile=location, order=1, order_words=[SHIP, 72])
    if transport.native_pair(driver, actual) != [expected_scout, foil]:
        raise ProtocolError('Original Pirates cargo order or link did not read back exactly')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    contract.check_input(fixture)
    with ExitStack() as cleanup:
        driver = BoardedDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        roster = ORIGINAL.base.FactionVision()
        cleanup.callback(roster.vision.close)
        vision = transport.naval.pods.ColonyVision()
        cleanup.callback(vision.vision.close)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = transport.naval.coast.coastal_ridge_map({tuple(site) for site in fixture['mineral_resource_input_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        roster_source = transport.naval.stage_roster(game, fixture['roster_substitution'])
        ORIGINAL.setup(driver, roster, vision, directory, fixture['reference_rng_seed'])
        transport.build_foil(driver, vision, directory, fixture)
        points, raw = [], None
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'prepared':
                prepare_boarded(driver, raw, fixture)
            elif phase == 'settled':
                driver.arm_after_hold(SHIP)
                STOCK.advance_round(driver, vision, directory, 'boarded-round', 5)
            raw, state = transport.observe(driver, vision, directory, phase, 5 if phase == 'settled' else 4)
            tiles = read_json(directory / f'{phase}-tiles.private.json')
            by_xy = {tuple(row[1:3]): row for row in tiles}
            state['cargo_sites'] = {name: by_xy[tuple(tile)] for name, tile in contract.CARGO_SITES.items()}
            points.append(dict(spec, state=state))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        state['pirate_boarded_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(),
                        roster_input_sha256=roster_source, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Pirates boarded Scout fixture')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request['cases']:
        folder = Path(tempfile.mkdtemp(prefix=case['id'] + '-', dir=args.artifacts))
        metadata, output = capture(args, case, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError('Original Pirates cargo variants used different source or runtime properties')
        reference = metadata
        results.append(dict(id=case['id'], status='ok', output=output))
    if fingerprint() != initial:
        raise ProtocolError('Original Pirates cargo recorder changed during its capture')
    write_response(dict(reference, adapter_sha256=initial, contract=ALGORITHM, profile=contract.PROFILE), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Pirates cargo capture failed: {error}', file=sys.stderr)
        raise
