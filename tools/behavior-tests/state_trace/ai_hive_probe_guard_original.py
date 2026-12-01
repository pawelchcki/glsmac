#!/usr/bin/env python3
"""Observe the original Hive Probe route with a Gaian Scout held in its capital."""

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

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_hive_probe_guard_contract as contract
from state_trace import ai_hive_probe_theft_original as prior
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


original = prior.original
live = prior.first.live
locations = prior.locations


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.UNGUARDED_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def attest_city_scout(raw, sites):
    if (raw['turn'] != 1 or len(raw['units']) != 8 or len(raw['bases']) != 7
            or not any((base['runtime_id'], base['owner'], [base['x'], base['y']]) == (0, 1, sites['gaia'])
                       for base in raw['bases'])):
        raise ProtocolError('Original Probe guard requires the stock setup with the source-granted Hive actor')
    residents = [unit for unit in raw['units'] if [unit['x'], unit['y']] == sites['gaia']]
    if len(residents) != 1:
        raise ProtocolError('Original Probe target requires one defender in Gaia’s Landing')
    scout = residents[0]
    if (scout['runtime_id'], scout['owner'], scout['prototype_id'], scout['order_code'],
        scout['movement_spent'], scout['damage']) != (0, 1, 2, 2, 0, 0):
        raise ProtocolError('Original Probe guard requires the actual held stock Gaian Scout')


def place_probe(driver, raw, sites):
    attest_city_scout(raw, sites)
    declared, = [actor for actor in raw['units'] if (actor['owner'], actor['prototype_id']) == (2, 6)]
    if (declared['runtime_id'], [declared['x'], declared['y']], declared['damage'],
        declared['order_code'], declared['movement_spent']) != (2, sites['hive_home'], 0, 0, 0):
        raise ProtocolError('Original Probe guard needs the untouched Hive Probe in its home stack')
    expected = deepcopy(raw)
    target = sites['probe_adjacent']
    expected['units'][declared['runtime_id']].update(x=target[0], y=target[1])
    start_relations = live.native_diplomacy(driver)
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
                prior.wait_private_stop(process)
                home, destination, gaia = (tile(*sites[label]) for label in ('hive_home', 'probe_adjacent', 'gaia'))
                home_cell, dest_cell, city_cell = (memory.read(entry, locations.MAP_RECORD_BYTES)
                                                  for entry in (home, destination, gaia))
                stack = [unit for unit in raw['units'] if [unit['x'], unit['y']] == sites['hive_home']]
                if (len(stack) != 2 or any(unit['owner'] != 2 for unit in stack) or any(
                        [unit['x'], unit['y']] == target for unit in raw['units'])
                        or (home_cell[8] & 3, dest_cell[8] & 3, city_cell[8] & 3) != (3, 0, 3)
                        or (home_cell[4], dest_cell[4], city_cell[4]) != (4, 2, 2)
                        or dest_cell[0] >> 5 < 3 or (dest_cell[7], city_cell[7]) != (1, 1)):
                    raise ProtocolError('Original Probe guard map cells differ from the declared guarded fixture')

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original guarded Probe input failed exact private readback')

                actor = memory.address(prior.first.units.UNIT_TABLE + prior.first.units.UNIT_STRIDE * declared['runtime_id'])
                city_visibility = memory.address(prior.first.units.BASE_TABLE) + prior.maps.BASE_VISIBILITY
                if memory.read(city_visibility, 1) != b'\x02':
                    raise ProtocolError('Original guarded city already had a foreign visibility mark')
                put(destination + 8, struct.pack('<I', memory.word(destination + 8) | locations.VEHICLE_PRESENT))
                put(destination + 2, bytes([(dest_cell[2] & 0xf0) | 2]))
                put(actor, struct.pack('<hh', *target))
                for field in (destination + 4, gaia + 4, city_visibility):
                    put(field, b'\x06')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    live.stage_contact(driver, [{'from': a, 'to': b, 'prior_status': 0, 'initial_status': 24}
                                for a, b in ((1, 2), (2, 1))])
    for owner, peer in ((1, 2), (2, 1)):
        start_relations['relationships'][f'player:{owner}']['status'][peer] = 24
    if original.native(driver) != expected or live.native_diplomacy(driver) != start_relations:
        raise ProtocolError('Original guarded Probe fixture changed unrelated projected state')
    return declared['runtime_id']


def checked_reference():
    frozen = read_json(contract.UNGUARDED_RECORD)
    if (hashlib.sha256(contract.UNGUARDED_RECORD.read_bytes()).hexdigest() != contract.UNGUARDED_SHA256
            or frozen['repeat'] != 2 or frozen['reference']['adapter_sha256'] != prior.fingerprint()):
        raise ProtocolError('Original guarded Probe requires the unchanged repeated unguarded reference')
    accepted, = validate_observations(frozen, read_json(prior.contract.CASES)).values()
    return accepted['checkpoints'], frozen['reference']


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def verify_other_tiles(driver, state, sites, moved):
    grid = locations.tiles_at_checkpoint(driver, state['map'])['tiles']
    locations_by_tile = {tuple(row[1:3]): row for row in grid}
    still_occupied = locations_by_tile[tuple(sites['gaia'])]
    empty_east = locations_by_tile[tuple(sites['gaian_scout'])]
    reveal = locations_by_tile[tuple(contract.EXTRA_SIGHT)]
    if (not still_occupied[9] & 2 or empty_east[9] & contract.MOVED_SCOUT_ITEM_BITS or reveal[6] != 0
            or digest([row[6] for row in grid]) != state['sight']['tile_visibility_sha256']):
        raise ProtocolError('Original guarded Probe lost its settled target stack or tile snapshot')
    state['scout_visibility_comparison'] = {
        'guarded_extra_sight_cell': reveal.copy(),
        'moved_extra_sight_mask': 2,
    }
    # These are private comparison projections of previously measured input
    # differences. The original process and the recorded guarded grid stay intact.
    still_occupied[9] &= ~2
    empty_east[8] = 1
    empty_east[9] |= contract.MOVED_SCOUT_ITEM_BITS
    reveal[6] = 2
    anchor_tiles = {tuple(tile) for tile in sites.values()}
    observed_counterpart = {
        'anchors': {label: locations_by_tile[tuple(tile)] for label, tile in sites.items()},
        'tile_visibility_sha256': digest([row[6] for row in grid]),
        'other_tile_fields_sha256': digest([row[:6] + row[7:] for row in grid]),
        'outside_anchors_sha256': digest([row for row in grid if tuple(row[1:3]) not in anchor_tiles]),
    }
    if any(value != moved['sight'][key] for key, value in observed_counterpart.items()):
        raise ProtocolError('Original pair differs outside the two Scout occupancy cells and its extra revealed cell')
    state['scout_visibility_comparison']['normalized_grid_matches_moved_reference'] = True


def capture(args, case, directory, reference):
    fixture = case['input']['fixture']
    sites = fixture['tiles']
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = prior.TheftDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        game = driver.work / 'game'
        for path in (game / 'maps').iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (game / 'maps' / 'PLANET.MP').write_bytes(data)
        hive_source = prior.source_probe(game, fixture['hive_source_bonus'])
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        prior.attack.opening.wait_turn_complete(driver, vision, directory / 'turn-ready.png')
        points = []
        raw = None
        actor_slot = None
        for spec, other in zip(case['input']['checkpoints'], reference, strict=True):
            phase = spec['id']
            if phase == 'prepared':
                actor_slot = place_probe(driver, raw, sites)
            elif phase == 'download-notice':
                driver.arm_after_hold(actor_slot)
                driver.click(*prior.contract.TURN)
            elif phase == 'settled':
                driver.click(*prior.contract.OK)
            raw, observed = prior.observe(driver, vision, directory, phase, sites)
            verify_other_tiles(driver, observed, sites, other['state'])
            points.append(dict(spec, state=observed))
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        events = driver.finish()
        record = contract.normalize(points, fixture, events, reference)
        points[-1]['state']['guarded_probe_comparison'] = record
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(), hive_source_sha256=hive_source,
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                    unguarded_record_sha256=contract.UNGUARDED_SHA256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Scout-held Probe scenario')
    reference, provenance = checked_reference()
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='hive-probe-guard-', dir=args.artifacts))
    case, = request['cases']
    metadata, output = capture(args, case, directory, reference)
    bound_sources = ('executable_sha256', 'map_sha256', 'hive_source_sha256', 'ocr_version', 'ocr_model_sha256')
    if any(metadata[key] != provenance[key] for key in bound_sources):
        raise ProtocolError('Original guarded Probe changed the paired executable, source, map or OCR provenance')
    if fingerprint() != initial:
        raise ProtocolError('Original guarded Probe recorder changed during capture')
    write_response(dict(metadata, profile=contract.PROFILE, contract=ALGORITHM, adapter_sha256=initial),
                   [dict(id=case['id'], status='ok', output=output)])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original guarded Probe trace failed: {error}', file=sys.stderr)
        raise
