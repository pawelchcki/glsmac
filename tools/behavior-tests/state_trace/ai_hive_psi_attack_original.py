#!/usr/bin/env python3
"""Record one original Hive Mind Worm versus Gaian Scout encounter."""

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
from state_trace import ai_hive_psi_attack_contract as contract, ai_rival_attack_original as combat
from state_trace import ai_rival_pods_original as pods, ai_rival_expansion_stock_original as stock
from state_trace import ai_opening_original as opening, ai_production_original as units, original
from state_trace import world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as sources
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_psi_attack_win.py'
CONTRACT_DOC = DIRECTORY / 'ai-hive-psi-attack-contract.md'
PROTOTYPE_STRIDE = 52
WEAPON_TABLE, ARMOR_TABLE, COMPONENT_STRIDE = 0x0094AE60, 0x0094F278, 16


def fingerprint():
    digest = hashlib.sha256(combat.fingerprint().encode('ascii'))
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, CONTRACT_DOC, Path(sources.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class PsiDriver(combat.AttackDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_source(game, bonus):
    matches = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'hive.txt']
    if len(matches) != 1 or bonus != {'faction': 'HIVE', 'starting_unit_id': 8}:
        raise ProtocolError('Original psi fixture requires the declared Hive Mind Worm source bonus')
    path = matches[0]
    lines, rows = sources.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip('\r\n')
    if ';' in content or 'UNIT' in {part.strip() for part in content.split(',')}:
        raise ProtocolError('Unexpected original Hive faction bonus row')
    lines[index] = f"{content.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}" + raw[len(content):]
    modified = ''.join(lines).encode('latin1')
    path.write_bytes(modified)
    return hashlib.sha256(modified).hexdigest()


def stage_encounter(driver, raw, fixture):
    expected = deepcopy(raw)
    by_design = {(u['owner'], u['prototype_id']): u for u in expected['units']}
    if (raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7
            or set(by_design) != {(1, 2), (2, 2), (2, 8), (3, 2), (4, 2), (5, 320), (6, 2), (7, 2)}):
        raise ProtocolError('Original psi scene requires its seven stock starting units and the source-granted Hive worms')
    defender, worm = by_design[1, 2], by_design[2, 8]
    if ((defender['x'], defender['y'], defender['damage'], defender['order_code']) != (19, 67, 0, 2)
            or (worm['x'], worm['y'], worm['damage']) != (1, 3, 0)):
        raise ProtocolError('Original psi participants have unexpected native startup state')

    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        map_base = memory.image_word(locations.MAP_TILE_POINTER)

        def tile_address(x, y):
            return map_base + locations.MAP_RECORD_BYTES * (y * (raw['map']['width'] // 2) + x // 2)

        with Path(memory.file.name).open('r+b', buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / 'status').read_text().splitlines() if line.startswith('State:'))
                    if status.split()[1] == 'T':
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError('Original psi fixture did not suspend the original process')
                expected_relations = combat.relations(memory)

                def write(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writable.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original psi fixture failed exact native input readback')

                for actor, tile in ((defender, fixture['defender_tile']), (worm, fixture['attacker_tile'])):
                    x, y = tile
                    origin = actor['x'], actor['y']
                    origin_items = tile_address(*origin) + 8
                    target = tile_address(x, y)
                    data = memory.read(target, locations.MAP_RECORD_BYTES)
                    flags = struct.unpack_from('<I', data, 8)[0]
                    if (flags & 3 or not data[4] & (1 << combat.HIVE) or data[7] != combat.HIVE
                            or data[0] >> 5 != 3 or not memory.word(origin_items) & locations.VEHICLE_PRESENT):
                        raise ProtocolError('Original psi target is outside the unoccupied Hive-visible land fixture')
                    occupants = [u for u in expected['units'] if (u['x'], u['y']) == origin]
                    if len(occupants) == 1:
                        write(origin_items, struct.pack('<I', memory.word(origin_items) & ~locations.VEHICLE_PRESENT))
                    write(target + 8, struct.pack('<I', flags | locations.VEHICLE_PRESENT))
                    write(target + 2, bytes([(data[2] & 0xf0) | actor['owner']]))
                    address = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * actor['runtime_id'])
                    write(address, struct.pack('<hh', x, y))
                    actor.update(x=x, y=y)
                    if actor is defender:
                        actor['damage'] = fixture['defender_damage']
                        write(address + 16, bytes([actor['damage']]))
                for owner, peer in ((1, 2), (2, 1)):
                    flags = expected_relations[owner, peer] | fixture['added_relationship_flags']
                    write(combat.relation_address(memory, owner, peer), struct.pack('<I', flags))
                    expected_relations[owner, peer] = flags
                if combat.relations(memory) != expected_relations:
                    raise ProtocolError('Original psi fixture changed an undeclared directed relationship')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    actual = original.native(driver)
    if actual != expected:
        raise ProtocolError('Original psi fixture changed undeclared all-player native fields')
    return actual, worm['runtime_id']


def definitions(driver):
    result = {}
    memory = original.NativeMemory(driver)
    try:
        for prototype in (2, 8):
            address = memory.address(opening.UNIT_DEFINITIONS + PROTOTYPE_STRIDE * prototype)
            weapon, armor = memory.read(address + 37, 2)
            if not 0 <= weapon < 26 or not 0 <= armor < 14:
                raise ProtocolError('Original psi prototype has an invalid combat component index')
            row = {'name': memory.text(address), 'prototype_id': prototype}
            for key, table, index in (('weapon', WEAPON_TABLE, weapon), ('armor', ARMOR_TABLE, armor)):
                component = table + index * COMPONENT_STRIDE
                row[key] = {'id': index, 'name': memory.text(memory.image_word(component)),
                            'value': struct.unpack('<b', memory.read(memory.address(component + 8), 1))[0]}
            result[str(prototype)] = row
    finally:
        memory.close()
    return result


def snapshot(driver, raw, fixture):
    state = stock.colony_state(driver, deepcopy(raw))
    memory = original.NativeMemory(driver)
    try:
        for unit in state['units']:
            unit['id'] = f"unit:{unit['owner']}:{unit['prototype']}"
            record = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * unit['native_slot'])
            unit['native_morale'] = memory.read(record + 36, 1)[0]
        relations = [[owner, peer, flags] for (owner, peer), flags in combat.relations(memory).items()]
    finally:
        memory.close()
    if len({unit['id'] for unit in state['units']}) != len(state['units']):
        raise ProtocolError('Original psi unit cannot be normalized uniquely by owner and design')
    census = {(row[1], row[2]): row for row in locations.tiles_at_checkpoint(driver, raw['map'])['tiles']}
    sites = []
    for key in ('attacker_tile', 'defender_tile'):
        x, y = fixture[key]
        row = census[x, y]
        sites.append({'role': key, 'x': x, 'y': y, 'climate': row[3], 'visible_mask': row[6],
                      'territory_owner': row[7], 'occupant': row[8], 'items': row[9]})
    state['encounter'] = {'relations': relations, 'tiles': sites}
    return state


def capture(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = PsiDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        source_sha = stage_source(game, fixture['source_bonus'])
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held_raw = original.stable(driver, vision, directory / 'held-stable.png', 45, 1)
        held = snapshot(driver, held_raw, fixture)
        raw, slot = stage_encounter(driver, held_raw, fixture)
        prepared = snapshot(driver, raw, fixture)
        observed_definitions = definitions(driver)
        contract.check_fixture(held, prepared, fixture)
        driver.arm_after_hold(slot)
        click = case['input']['actions'][-1]['args']['click']
        if click != [890, 584]:
            raise ProtocolError('Original psi turn requires the measured TURN COMPLETE action')
        raw = opening.next_turn(driver, vision, directory, 'resolved', 2)
        opening.wait_turn_complete(driver, vision, directory / 'resolved-map.png')
        resolved = snapshot(driver, raw, fixture)
        events = driver.finish()
        points = [{'id': identity, 'after_action': identity, 'state': state}
                  for identity, state in (('held', held), ('prepared', prepared), ('resolved', resolved))]
        (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        resolved['ai_psi_attack'] = contract.normalize(points, fixture, observed_definitions, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        hive_source_sha256=source_sha, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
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
        raise ProtocolError('Undeclared original Hive psi encounter input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    rows = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Hive psi case environments differ')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive psi observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile='ai-hive-psi-attack-v1', adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive psi capture failed: {error}', file=sys.stderr)
        raise
