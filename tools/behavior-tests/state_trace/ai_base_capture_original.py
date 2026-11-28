#!/usr/bin/env python3
"""Record an original Hive city capture, the University restart and native state effects."""

import argparse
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

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_base_capture_contract as contract, ai_rival_attack_original as combat
from state_trace import ai_facility_maintenance_original as facilities, ai_rival_expansion_stock_original as stock
from state_trace import ai_opening_original as opening, ai_production_original as production, original
from state_trace import world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import multiplayer_setup_original as ui, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_base_capture_win.py'
CONTRACT_DOC = DIRECTORY / 'ai-base-capture-contract.md'


def fingerprint():
    digest = hashlib.sha256(combat.fingerprint().encode() + facilities.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, CONTRACT_DOC, contract.SOURCE, contract.CASES, Path(text.__code__.co_filename)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CaptureDriver(combat.AttackDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage(driver, raw, fixture):
    expected = deepcopy(raw)
    if raw['turn'] != 1 or len(raw['units']) != 7 or len(raw['bases']) != 7:
        raise ProtocolError('Original capture fixture requires its seven stock MY2101 units and cities')
    invader, = [u for u in expected['units'] if u['owner'] == 2]
    defender, = [u for u in expected['units'] if u['owner'] == 3]
    target, = [b for b in expected['bases'] if b['owner'] == 3]
    if ((target['runtime_id'], target['x'], target['y'], target['population'], target['specialists']) != (2, 12, 8, 1, 1)
            or (invader['runtime_id'], invader['x'], invader['y'], invader['prototype_id']) != (1, 1, 3, 2)
            or (defender['runtime_id'], defender['x'], defender['y'], defender['prototype_id']) != (2, 12, 8, 2)
            or invader['damage'] or defender['damage']):
        raise ProtocolError('Original base and Scout starting slots differ from the declared capture fixture')
    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        map_data = memory.image_word(locations.MAP_TILE_POINTER)

        def tile(x, y):
            return map_data + locations.MAP_RECORD_BYTES * (y * (raw['map']['width'] // 2) + x // 2)

        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / 'status').read_text().splitlines() if line.startswith('State:'))
                    if status.split()[1] == 'T':
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError('Original capture fixture could not suspend the native process')
                expected_relations = combat.relations(memory)

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original capture staging failed native byte readback')

                for actor, coords in ((invader, fixture['invader_tile']), (defender, fixture['defender_tile'])):
                    origin = tile(actor['x'], actor['y'])
                    x, y = coords
                    destination = tile(x, y)
                    data = memory.read(destination, locations.MAP_RECORD_BYTES)
                    flags, original_flags = memory.word(destination + 8), memory.word(origin + 8)
                    if flags & 3 or not original_flags & 2 or data[0] >> 5 != 3:
                        raise ProtocolError('Original capture scenario changed its empty land/occupied origin assumptions')
                    put(origin + 8, struct.pack('<I', original_flags & ~2))
                    put(destination + 8, struct.pack('<I', flags | 2))
                    put(destination + 2, bytes([(data[2] & 0xf0) | actor['owner']]))
                    address = memory.address(production.UNIT_TABLE + production.UNIT_STRIDE * actor['runtime_id'])
                    put(address, struct.pack('<hh', x, y))
                    actor.update(x=x, y=y)
                for coords in (fixture['invader_tile'], fixture['target_tile']):
                    address = tile(*coords)
                    visible = memory.read(address + 4, 1)[0] | 4
                    put(address + 4, bytes([visible]))
                    put(address + 20, memory.read(address + 8, 4))
                address = memory.address(production.BASE_TABLE + production.BASE_STRIDE * target['runtime_id'])
                population = fixture['target_population']
                put(address + 6, bytes([population]))
                target.update(population=population, workers=population - target['specialists'])
                for owner, peer in ((2, 3), (3, 2)):
                    expected_relations[owner, peer] |= fixture['added_relationship_flags']
                    put(combat.relation_address(memory, owner, peer), struct.pack('<I', expected_relations[owner, peer]))
                if combat.relations(memory) != expected_relations:
                    raise ProtocolError('Original capture input affected an undeclared relationship')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    prepared = original.native(driver)
    if prepared != expected:
        raise ProtocolError('Original capture staging changed other observed faction, city or unit fields')
    return prepared


def snapshot(driver, raw):
    state = stock.colony_state(driver, deepcopy(raw))
    for player, native in zip(state['players'], raw['players'], strict=True):
        player['alive'] = native['alive']
    economy = facilities.read_maintenance_state(driver, state)
    memory = original.NativeMemory(driver)
    try:
        rules_bits = memory.image_word(0x009A649C)
        relations = [[owner, peer, flags] for (owner, peer), flags in combat.relations(memory).items()]
        cities = {}
        for city in state['bases']:
            address = memory.address(production.BASE_TABLE + production.BASE_STRIDE * city['native_slot'])
            _, _, owner, former, population, assimilation = struct.unpack('<hhbbbB', memory.read(address, 8))
            if (f'player:{owner}', population) != (city['owner'], city['population']):
                raise ProtocolError('Original capture city changed during independent native economy readback')
            cities[str(city['native_slot'])] = {'former_owner': former, 'assimilation_turns': assimilation}
    finally:
        memory.close()
    census = {tuple(row[1:3]): row for row in locations.tiles_at_checkpoint(driver, raw['map'])['tiles']}
    sites = []
    for x, y in contract.TILES:
        row = census[x, y]
        sites.append(dict(x=x, y=y, visible_mask=row[6], territory_owner=row[7], occupant=row[8], items=row[9]))
    state['capture_context'] = {'rules_bits': rules_bits, 'city_fields': cities, 'relations': relations, 'tiles': sites, **economy}
    return state


def restart_dialog(path, vision):
    with vision.Image.open(path) as frame:
        if frame.size != (1024, 768):
            raise VisionError('Original University restart notice requires the unscaled viewport')
        image = frame.convert('RGB')
    blue = (92, 124, 188)
    elements = {}
    for role, expected, box in (
        ('caption', 'SECURITY CHIEF', (399, 260, 621, 281)),
        ('report-line-1', 'THE HIVE HAS ERADICATED THE UNIVERSITY! PROVOST ZAKHAROV AND HIS', (383, 288, 843, 311)),
        ('report-line-2', 'STAFF HAVE ESCAPED IN A COLONY POD.', (383, 311, 658, 330)),
    ):
        label = text(image, box, blue, vision.vision)
        if label != expected:
            raise VisionError(f'Original University restart expected {expected}, read {label}')
        elements[role] = {'label': label, 'bounds': bounds(image, box, {blue}), 'measurement': 'glyph-pixels'}
    button = ui.contrasted(vision.vision, image, (490, 422, 532, 442), dark=True)
    if button != 'OK':
        raise VisionError('Original University restart confirmation control is not visible')
    elements['ok'] = {'label': button, 'bounds': bounds(image, (175, 417, 853, 451), spatial.CONTROL_FILL),
                      'measurement': 'painted-control'}
    elements['illustration'] = {'bounds': bounds(image, (175, 285, 383, 410), {(30, 53, 30)}),
                                'measurement': 'painted-illustration-frame'}
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def paused_point(driver, directory, phase, after):
    marker = directory / f'{phase}.json'
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline and driver.process.poll() is None:
        if marker.is_file():
            state = snapshot(driver, original.native(driver))
            driver.snapshot(directory / f'{phase}.png')
            state['capture_event'] = {'event_index': read_json(marker)['event_index']}
            (directory / f'{phase}.ack').touch()
            return point(phase, after, state)
        time.sleep(.025)
    raise ProtocolError(f'Original did not reach the marked base transfer phase {phase}')


def wait_restart(driver, vision, directory):
    frame = directory / 'university-restart.png'
    deadline = time.monotonic() + 40
    last_error = None
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        try:
            notice = restart_dialog(frame, vision)
            state = snapshot(driver, original.native(driver))
            state['restart_dialog'] = notice
            return point('university-restart', 'end-turn', state)
        except VisionError as error:
            last_error = error
            time.sleep(.2)
    raise ProtocolError(f'Original University restart notice did not settle: {last_error}')


def settled_round(driver, vision, directory, year):
    frame = directory / f'{year}.png'
    previous = None
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        with vision.Image.open(frame) as image:
            if vision.close_known_prompt(driver, image):
                previous = None
                continue
        raw = original.native(driver)
        if raw['turn'] == year - 2100 and raw == previous:
            return raw
        if raw['turn'] > year - 2100:
            raise ProtocolError('Original advanced beyond the declared capture calendar checkpoint')
        previous = raw
        time.sleep(.35)
    raise ProtocolError(f'Original capture did not settle at MY{year}')


def point(identity, after, state):
    return {'id': identity, 'after_action': after, 'state': state}


def capture(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = CaptureDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held = original.stable(driver, vision, directory / 'held-stable.png', 45, 1)
        points = [point('held', 'held', snapshot(driver, held))]
        prepared = stage(driver, held, fixture)
        points.append(point('prepared', 'prepared', snapshot(driver, prepared)))
        driver.arm_after_hold(1)
        driver.click(890, 584)
        points.append(paused_point(driver, directory, 'capture-entry', 'end-turn'))
        points.append(wait_restart(driver, vision, directory))
        driver.click(510, 431)
        points.append(paused_point(driver, directory, 'capture-return', 'acknowledge-restart'))
        raw = settled_round(driver, vision, directory, 2102)
        points.append(point('year-2102', 'acknowledge-restart', snapshot(driver, raw)))
        raw = stock.advance_round(driver, vision, directory, 'year-2103', 3)
        points.append(point('year-2103', 'follow-up-turn', snapshot(driver, raw)))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['capture_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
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
        raise ProtocolError('Undeclared original Hive base capture input')
    case, = request['cases']
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='original-base-capture-', dir=args.artifacts))
    reference, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original base capture observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=case['input']['fixture']['profile'], adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive base capture failed: {error}', file=sys.stderr)
        raise
