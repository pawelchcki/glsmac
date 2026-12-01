#!/usr/bin/env python3
"""Record an original Hive Probe Team stealing technology during its ordinary turn."""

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
from state_trace import ai_hive_capital_guard_original as guard
from state_trace import ai_hive_probe_theft_contract as contract
from state_trace import first_contact_maps_original as maps
from state_trace import probe_infiltration_original as probe
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_probe_theft_win.py'
ACTIVE_FACTION = 0x009A6820
TECH_OWNERSHIP = 0x009A6670
first = maps.FIRST
original = first.original
locations = first.locations
attack = guard.combat


def fingerprint():
    digest = hashlib.sha256((maps.fingerprint() + probe.fingerprint() + guard.fingerprint()).encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT,
                 Path(former_work_sources.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class TheftDriver(attack.AttackDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def source_probe(game, bonus):
    if bonus != {'faction': 'HIVE', 'prototype_id': 6}:
        raise ProtocolError('Original Probe theft requires the declared Hive source bonus')
    path, = [entry for entry in game.iterdir() if entry.is_file() and entry.name.lower() == 'hive.txt']
    lines, rows = former_work_sources.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    row = lines[index]
    content = row.rstrip('\r\n')
    if ';' in content or 'UNIT' in {value.strip() for value in content.split(',')}:
        raise ProtocolError('Original Hive faction already declares a starting UNIT')
    lines[index] = f"{content.rstrip().rstrip(',')}, UNIT, {bonus['prototype_id']}" + row[len(content):]
    data = ''.join(lines).encode('latin1')
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def wait_private_stop(process):
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        status = next(row for row in (process / 'status').read_text().splitlines() if row.startswith('State:'))
        if status.split()[1] == 'T':
            return
        time.sleep(.02)
    raise ProtocolError('Original Probe fixture could not stop the private process for input readback')


def stage(driver, raw, cities):
    expected = deepcopy(raw)
    actor, = [unit for unit in expected['units'] if (unit['owner'], unit['prototype_id']) == (2, 6)]
    scout, = [unit for unit in raw['units'] if unit['owner'] == 1]
    gaia, = [base for base in raw['bases'] if base['owner'] == 1]
    start, target, occupied = cities['hive_home'], cities['probe_adjacent'], cities['gaia']
    if (raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7
            or [actor['x'], actor['y']] != start or actor['runtime_id'] != 2 or actor['movement_spent']
            or [gaia['x'], gaia['y']] != occupied or gaia['runtime_id'] != 0
            or [scout['x'], scout['y']] != cities['gaian_scout'] or scout['runtime_id'] != 0
            or (scout['order_code'], scout['movement_spent']) != (0, 3)
            or any([unit['x'], unit['y']] in (target, occupied) for unit in raw['units'])):
        raise ProtocolError('Original Probe target city or declared adjacent placements differ from the opening')
    diplomacy = first.live.native_diplomacy(driver)
    memory = original.NativeMemory(driver)
    process = Path(memory.file.name).parent
    pid = int(process.name)
    try:
        array = memory.image_word(locations.MAP_TILE_POINTER)
        half_width = raw['map']['width'] // 2

        def tile(x, y):
            return array + locations.MAP_RECORD_BYTES * (half_width * y + x // 2)

        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                wait_private_stop(process)

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original Probe fixture failed exact input readback')

                old, new, city = tile(*start), tile(*target), tile(*occupied)
                origin_cell, dest_cell, city_cell = (memory.read(address, locations.MAP_RECORD_BYTES)
                                                     for address in (old, new, city))
                initial_stack = [unit for unit in raw['units'] if [unit['x'], unit['y']] == start]
                if (len(initial_stack) != 2 or any(unit['owner'] != 2 for unit in initial_stack)
                        or origin_cell[8] & 3 != 3 or dest_cell[8] & 3 or city_cell[8] & 3 != 1
                        or (origin_cell[4], dest_cell[4], city_cell[4]) != (4, 2, 2)
                        or dest_cell[0] >> 5 < 3 or dest_cell[7] != 1 or city_cell[7] != 1):
                    raise ProtocolError('Original Probe fixture did not start with the declared Hive stack and empty Gaian site')
                record = memory.address(first.units.UNIT_TABLE + first.units.UNIT_STRIDE * actor['runtime_id'])
                city_record = memory.address(first.units.BASE_TABLE + first.units.BASE_STRIDE * gaia['runtime_id'])
                if memory.read(city_record + maps.BASE_VISIBILITY, 1) != b'\x02':
                    raise ProtocolError('Original Probe target visibility differed before the local knowledge fixture')
                put(new + 8, struct.pack('<I', memory.word(new + 8) | locations.VEHICLE_PRESENT))
                put(new + 2, bytes([(dest_cell[2] & 0xf0) | 2]))
                put(record, struct.pack('<hh', *target))
                for cell in (new, city):
                    put(cell + 4, b'\x06')
                put(city_record + maps.BASE_VISIBILITY, b'\x06')
                actor.update(x=target[0], y=target[1])
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    first.live.stage_contact(driver, [{'from': a, 'to': b, 'prior_status': 0, 'initial_status': 24}
                                      for a, b in ((1, 2), (2, 1))])
    for owner, peer in ((1, 2), (2, 1)):
        diplomacy['relationships'][f'player:{owner}']['status'][peer] = 24
    if original.native(driver) != expected or first.live.native_diplomacy(driver) != diplomacy:
        raise ProtocolError('Original Probe preparation changed unrelated projected units, cities or diplomacy')
    return actor['runtime_id']


def snapshot(driver, raw, cities, diplomacy):
    world = first.stock.colony_state(driver, deepcopy(raw))
    memory = original.NativeMemory(driver)
    try:
        actor = next((unit for unit in world['units'] if (unit['owner'], unit['prototype_id']) == ('player:2', 6)), None)
        team = None
        if actor is not None:
            address = memory.address(first.units.UNIT_TABLE + first.units.UNIT_STRIDE * actor['native_slot'])
            native = memory.read(address, first.units.UNIT_STRIDE)
            team = {'native_slot': actor['native_slot'], 'visibility_mask': native[39], 'probe_action': native[44],
                    'probe_sabotage': native[45], 'morale': native[36]}
        active = memory.image_word(ACTIVE_FACTION)
        owners = memory.read(memory.address(TECH_OWNERSHIP) + 6, 1)[0]
    finally:
        memory.close()
    census = maps.capture_map(driver, world)
    visibility = census.pop('tile_visibility_masks')
    census['tile_visibility_sha256'] = hashlib.sha256(canonical(visibility).encode()).hexdigest()
    grid = locations.tiles_at_checkpoint(driver, raw['map'])['tiles']
    indexed = {tuple(tile[1:3]): tile for tile in grid}
    census['anchors'] = {label: indexed[tuple(tile)] for label, tile in cities.items()}
    anchor_sites = {tuple(tile) for tile in cities.values()}
    other_tiles = [row for xy, row in indexed.items() if xy not in anchor_sites]
    census['outside_anchors_sha256'] = hashlib.sha256(canonical(other_tiles).encode()).hexdigest()
    world.update(diplomacy=diplomacy, sight=census,
                 probe_native={'active_faction': active, 'centauri_ecology_owner_mask': owners, 'team': team})
    return world


def notice_paint(vision, image):
    combat = probe.COMBAT
    lines = (
        ('caption', 'OPERATIONS DIRECTOR', (390, 257, 840, 283)),
        ('mission', 'THE HIVE PROBE TEAM HAS DOWNLOADED OUR FILES ON CENTAURI', (382, 280, 840, 310)),
        ('technology', 'ECOLOGY!', (382, 310, 850, 330)),
    )
    rows = []
    for name, expected, bounds in lines:
        text = combat.setup.contrasted(vision.vision, image, bounds, dark=False)
        if text != expected:
            raise VisionError(f'Original Probe theft notice {name} reads {text}')
        rows.append(combat.glyph_element(image, name, expected, bounds, combat.DIALOG_INK))
    return dict(view='download-notice', space=spatial.VIEWPORT_SPACE, size=list(image.size), text=rows,
                ok=probe.dark_control(vision, image, (180, 418, 842, 445), 'OK'))


def map_paint(vision, image, year):
    return dict(view='map', **guard.paint(image, vision, year))


def observe(driver, vision, folder, phase, cities):
    result, failure = None, None
    modal = phase == 'download-notice'
    turn = 2 if phase == 'settled' else 1
    frame = folder / f'{phase}.png'
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = first.live.native_diplomacy(driver)
        raw = original.native(driver)
        try:
            if raw['turn'] != turn or native['modal'] != int(modal) or native['session'] != 0:
                raise VisionError('Original Probe turn or modal phase has not settled')
            with vision.Image.open(frame) as image:
                picture = image.convert('RGB')
                if picture.size != (1024, 768):
                    raise VisionError('Original Probe evidence needs the unscaled viewport')
                paint = notice_paint(vision, picture) if modal else map_paint(vision, picture, 2100 + turn)
            state = snapshot(driver, raw, cities, native)
            state['presentation'] = paint
            if state == result:
                return raw, state
            result = state
        except VisionError as error:
            result, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f'Original Probe route did not settle at {phase}: {failure}')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    cities = fixture['tiles']
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = TheftDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        for file in (game / 'maps').iterdir():
            if file.is_file() and file.suffix.lower() == '.mp':
                file.unlink()
        data = original.base.arid_map()
        (game / 'maps' / 'PLANET.MP').write_bytes(data)
        source_sha = source_probe(game, fixture['hive_source_bonus'])
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.base.raw_key(driver, 'KP_Right')
        original.timing.hold_units(driver)
        attack.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
        held_raw, held = observe(driver, vision, directory, 'held', cities)
        slot = stage(driver, held_raw, cities)
        _, prepared = observe(driver, vision, directory, 'prepared', cities)
        driver.arm_after_hold(slot)
        driver.click(*contract.TURN)
        _, notice = observe(driver, vision, directory, 'download-notice', cities)
        driver.click(*contract.OK)
        _, settled = observe(driver, vision, directory, 'settled', cities)
        events = driver.finish()
        points = [dict(spec, state=state) for spec, state in zip(case['input']['checkpoints'],
                  (held, prepared, notice, settled), strict=True)]
        (directory / 'progress.json').write_text(json.dumps(dict(checkpoints=points, events=events), indent=2) + '\n')
        settled['ai_probe_theft'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(), hive_source_sha256=source_sha,
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive Probe theft fixture')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='hive-probe-theft-', dir=args.artifacts))
    case, = request['cases']
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Probe theft recorder changed during capture')
    write_response(dict(metadata, profile=contract.PROFILE, contract=ALGORITHM, adapter_sha256=initial),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Probe theft failed: {error}', file=sys.stderr)
        raise
