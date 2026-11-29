#!/usr/bin/env python3
"""Observe the original Pact dissolution while a Hive Scout occupies Gaian territory."""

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

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_hive_cancel_pact_original as cancel
from state_trace import ai_hive_pact_withdrawal_contract as contract
from state_trace import first_contact_original as contact
from state_trace import world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


original = cancel.original


def fingerprint():
    digest = hashlib.sha256(cancel.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.CANCELLATION_RECORD,
                 Path(contact.__file__), Path(contact.units.__file__), Path(locations.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def vehicle_address(memory, slot):
    return memory.address(contact.units.UNIT_TABLE + contact.units.UNIT_STRIDE * slot)


def map_rows(driver, raw):
    geography = locations.tiles_at_checkpoint(driver, raw['map'])
    return [dict(zip(geography['tile_columns'], row, strict=True)) for row in geography['tiles']]


def capture_locations(driver, state, identities, placements, raw=None):
    raw = original.native(driver) if raw is None else raw
    map_tiles = map_rows(driver, raw)
    indexed = {(row['x'], row['y']): row for row in map_tiles}
    logical = {row['id']: row for row in state['units']}
    unit_rows = []
    memory = original.NativeMemory(driver)
    try:
        for row in raw['units']:
            slot = row['runtime_id']
            identity, owner, prototype = identities.units[slot]
            coords = [row['x'], row['y']]
            known = logical[identity]
            if ([known['x'], known['y']] != coords or row['owner'] != owner
                    or row['prototype_id'] != prototype or known['owner'] != f'player:{owner}'):
                raise ProtocolError('Original Pact withdrawal unit slot changed during the location read')
            address = vehicle_address(memory, slot)
            unit_rows.append({'id': identity, 'slot': slot, 'owner_slot': owner, 'prototype_id': prototype,
                              'position': coords, 'visibility_mask': memory.read(address + contact.VEHICLE_VISIBILITY_OFFSET, 1)[0],
                              'work': row['work']})
    finally:
        memory.close()
    tiles = {role: indexed[tuple(coords)] for role, coords in placements.items()}
    excluded = {row['address_offset_bytes'] for row in tiles.values()}
    other = [row for row in map_tiles if row['address_offset_bytes'] not in excluded]
    return {'units': unit_rows, 'tiles': tiles, 'other_tile_count': len(other),
            'other_tiles_sha256': hashlib.sha256(canonical(other).encode()).hexdigest()}


def stage_scout(driver, raw, placements):
    source, target = tuple(placements['origin']), tuple(placements['exposed'])
    scout, = [row for row in raw['units'] if row['owner'] == 2]
    if (scout['runtime_id'], scout['prototype_id'], (scout['x'], scout['y'])) != (contract.HIVE_SLOT, 2, source):
        raise ProtocolError('Original Pact withdrawal fixture does not have the starting Hive Scout')
    coordinates = {(row['x'], row['y']): row for row in map_rows(driver, raw)}
    origin, exposed = coordinates[source], coordinates[target]
    if (origin['territory_owner_slot'] != 2 or origin['items'] & 3 != 3
            or exposed['territory_owner_slot'] != 1 or exposed['items'] & 3 or exposed['visibility_mask'] & 6 != 6
            or exposed['climate'] >> 5 < 3 or any((row['x'], row['y']) == target for row in raw['units'])):
        raise ProtocolError('Original Pact withdrawal requires a verified vacant allied land tile')
    state = cancel.live.native_diplomacy(driver)
    if cancel.prefix.contract.bilateral(state['relationships']) != [cancel.pact.contract.PACT] * 2:
        raise ProtocolError('Original Pact withdrawal placement requires a live Pact')
    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        tile_array = memory.image_word(locations.MAP_TILE_POINTER)
        source_tile = tile_array + origin['address_offset_bytes']
        target_tile = tile_array + exposed['address_offset_bytes']
        vehicle = vehicle_address(memory, scout['runtime_id'])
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
                    raise ProtocolError('Original Pact withdrawal fixture did not suspend its private process')

                occupant = memory.read(target_tile + 2, 1)[0]
                if (memory.read(vehicle, 4) != struct.pack('<hh', *source)
                        or memory.word(source_tile + 8) != origin['items']
                        or memory.word(target_tile + 8) != exposed['items'] or occupant & 15 != exposed['occupant_slot']):
                    raise ProtocolError('Original Pact withdrawal placement source changed before its write')
                writes = (
                    (source_tile + 8, struct.pack('<I', origin['items'] & ~locations.VEHICLE_PRESENT)),
                    (target_tile + 8, struct.pack('<I', exposed['items'] | locations.VEHICLE_PRESENT)),
                    (target_tile + 2, bytes([(occupant & 0xF0) | scout['owner']])),
                    (vehicle, struct.pack('<hh', *target)),
                )
                for address, data in writes:
                    if os.pwrite(writable.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original Pact withdrawal fixture failed direct position or occupancy readback')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()

    expected = deepcopy(raw)
    expected['units'][scout['runtime_id']].update(x=target[0], y=target[1])
    if original.native(driver) != expected or cancel.live.native_diplomacy(driver) != state:
        raise ProtocolError('Original Pact withdrawal fixture changed undeclared actors or diplomacy')


def capture_case(args, case, directory, baseline, unexposed):
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        driver, vision, identities, initial, map_sha256 = cancel.before_cancellation(args, directory, cleanup, baseline)
        points = []
        for spec in case['input']['checkpoints']:
            phase = spec['id']
            if phase == 'pact-further-business':
                state = initial
            else:
                if phase == 'exposed-scout-fixture':
                    stage_scout(driver, original.native(driver), fixture['placements'])
                    presentation = 'retained-further-business'
                else:
                    for control in cancel.contract.INPUTS[phase]:
                        cancel.prefix.original_key(driver, control)
                    presentation = phase
                state = cancel.observe(driver, vision, identities, directory / f'{phase}.png', presentation)
            state['withdrawal_locations'] = capture_locations(driver, state, identities, fixture['placements'])
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['pact_withdrawal'] = contract.normalize(points, fixture, unexposed)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        cancellation_record_sha256=hashlib.sha256(contract.CANCELLATION_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Hive Pact withdrawal scenario')
    initial = fingerprint()
    baseline = cancel.verified_prefix()
    original_suite = read_json(cancel.contract.CASES)
    original_record = read_json(contract.CANCELLATION_RECORD)
    if original_record['repeat'] != 2 or original_record['reference']['adapter_sha256'] != cancel.fingerprint():
        raise ProtocolError('Original Hive Pact withdrawal requires the verified prior dissolution scenario')
    previous = validate_observations(original_record, original_suite)[contract.UNEXPOSED_CASE]
    unexposed = {point['id']: point['state'] for point in previous['checkpoints']}
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request['cases']
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture_case(args, case, directory, baseline, unexposed)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive Pact withdrawal recorder changed during execution')
    reference = dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial)
    write_response(reference, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive Pact withdrawal capture failed: {error}', file=sys.stderr)
        raise
