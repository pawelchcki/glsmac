#!/usr/bin/env python3
"""Record original Pirates Transport Foil choice, construction and naval actions."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_pirate_naval_contract as contract
from state_trace import ai_base_decisions_original as base_trace, ai_rival_movement_original as movement
from state_trace import ai_rival_founding_original as coast, ai_rival_pods_original as pods
from state_trace import ai_rival_expansion_stock_original as stock, ai_production_original as production
from state_trace import ai_opening_original as opening, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-pirate-naval-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_pirate_naval_win.py'
CHASSIS_TABLE = 0x0094A330
CHASSIS_STRIDE = 144
PROTOTYPE_STRIDE = 52


def fingerprint():
    dependencies = (base_trace.fingerprint(), movement.fingerprint(), coast.fingerprint(), stock.fingerprint(),
                    production.fingerprint())
    digest = hashlib.sha256(''.join(dependencies).encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class NavalDriver(coast.FoundingDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_roster(game, declared):
    paths = [path for path in game.iterdir() if path.is_file() and path.name.lower() == 'alphax.txt']
    if len(paths) != 1 or declared != {'slot': 7, 'before': 'PEACE', 'after': 'PIRATES'}:
        raise ProtocolError('Original naval source requires the declared stock roster substitution')
    path = paths[0]
    data = path.read_bytes()
    prior = b'PEACE,    PEACE'
    if data.count(prior) != 1:
        raise ProtocolError('Original naval roster source row is missing or ambiguous')
    changed = data.replace(prior, b'PIRATES,  PIRATES')
    path.write_bytes(changed)
    return hashlib.sha256(changed).hexdigest()


def roster(raw):
    rows = raw['players']
    if ({p['id']: p['faction_filename'] for p in rows if p['alive']} != contract.FACTIONS
            or [p['id'] for p in rows if p['is_human']] != [1]):
        raise ProtocolError('Original naval roster did not read back the declared seven factions')
    return [{'id': f"player:{p['id']}", 'faction': p['faction_filename'], 'is_human': p['is_human']} for p in rows]


def census(driver, raw):
    world = {'turn': raw['turn'], 'map': raw['map'], 'players': roster(raw), 'research': {}, 'units': [], 'bases': []}
    for p in raw['players']:
        world['research'][f"player:{p['id']}"] = {'owned_tech_ids': p['owned_tech_ids'],
                                                'target_id': p['research_target'], 'accumulated': p['research_accumulated']}
    memory = original.NativeMemory(driver)
    try:
        for b in raw['bases']:
            owner, slot = f"player:{b['owner']}", b['runtime_id']
            address = production.BASE_TABLE + production.BASE_STRIDE * slot + stock.BASE_NAME_OFFSET
            pid = b['project_id']
            world['bases'].append({'id': f"base:{owner}:{b['x']}:{b['y']}:0", 'owner': owner, 'native_slot': slot,
                                   'x': b['x'], 'y': b['y'], 'population': b['population'],
                                   'name': memory.text(memory.address(address)),
                                   'project': {'id': pid, 'name': opening.project_name(memory, pid)},
                                   'resources': {'minerals': b['raw_minerals'], 'nutrients': b['raw_nutrients']},
                                   'worked_tile_mask': b['worked_mask']})
        designs = {}
        for design in contract.DESIGNS:
            address = memory.address(opening.UNIT_DEFINITIONS + PROTOTYPE_STRIDE * design)
            chassis, weapon, armor, reactor, cargo, cost = memory.read(address + 36, 6)
            if chassis >= 9:
                raise ProtocolError('Original naval prototype has an invalid chassis binding')
            model = memory.address(CHASSIS_TABLE + CHASSIS_STRIDE * chassis)
            speed, domain = memory.read(model + 72, 2)
            designs[str(design)] = {'name': original.token(memory.text(address)), 'chassis_id': chassis,
                                    'weapon_id': weapon, 'armor_id': armor, 'reactor_id': reactor,
                                    'cargo_capacity': cargo, 'nominal_cost': cost, 'chassis_speed': speed, 'domain': domain}
        world['naval_designs'] = designs
    finally:
        memory.close()
    units = [dict(unit) for unit in raw['units']]
    production.read_home_bases(driver, units)
    homes = {b['native_slot']: b['id'] for b in world['bases']}
    for u in units:
        slot, home = u['runtime_id'], u['home_base_id']
        if home != -1 and home not in homes:
            raise ProtocolError('Original naval unit references an unknown home base')
        world['units'].append({'id': f'unit-slot:{slot}', 'native_slot': slot, 'owner': f"player:{u['owner']}",
                               'x': u['x'], 'y': u['y'], 'prototype_id': u['prototype_id'],
                               'prototype': original.token(u['prototype_name']), 'home_base': homes.get(home),
                               'home_native_slot': home, 'order_code': u['order_code'], 'damage': u['damage'],
                               'movement_spent_thirds': u['movement_spent']})
    return world


def tile_state(row):
    _, x, y, climate, contour, region, visibility, owner, occupant, items, _ = row
    return {'xy': [x, y], 'altitude': climate >> 5, 'contour': contour, 'region': region,
            'visible_mask': visibility, 'territory_owner': owner, 'occupant': occupant,
            'base_present': bool(items & locations.BASE_PRESENT), 'unit_present': bool(items & locations.VEHICLE_PRESENT)}



def stage_minerals(driver, vision, directory, raw, fixture):
    cities = [city for city in raw['bases'] if city['runtime_id'] == 6]
    if len(cities) != 1:
        raise ProtocolError('Original naval stock input lacked its declared capital')
    city = cities[0]
    if (raw['turn'], city['owner'], city['x'], city['y'], city['project_id'], city['raw_minerals']) != (
            fixture['turn'], 7, *fixture['capital'], fixture['project_id'], fixture['before']):
        raise ProtocolError('Original naval stock input escaped its declared queue or capital')
    production.stage_minerals(driver, city, fixture['before'], fixture['after'])
    updated = original.stable(driver, vision, directory / 'after-mineral-input.png', 45, raw['turn'])
    city['raw_minerals'] = fixture['after']
    if updated != raw:
        raise ProtocolError('Original naval stock input altered other observed native fields')
    return updated


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = NavalDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        fixture = case['input']['fixture']
        terrain = coast.coastal_ridge_map({tuple(site) for site in fixture['mineral_resource_input_sites']})
        (maps / 'PLANET.MP').write_bytes(terrain)
        roster_hash = stage_roster(game, fixture['roster_substitution'])
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        turn = raw['turn']
        plan = {point['after_action']: point['id'] for point in case['input']['checkpoints']}
        points, tile_reads = [], {}
        for action in case['input']['actions']:
            label = action['id']
            if action['kind'] == 'hold-human-and-end-turn':
                if turn == 2:
                    ships = [u for u in raw['units'] if (u['owner'], u['prototype_id']) == (7, contract.GUNSHIP)]
                    if len(ships) != 1:
                        raise ProtocolError('Original naval arm point lacks the startup Gunship')
                    stock.prepare_round(driver, vision, directory, label)
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
                    driver.arm_after_hold(ships[0]['runtime_id'])
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            elif action['kind'] == 'hold-human-units':
                stock.prepare_round(driver, vision, directory, label)
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, directory / f'{label}.png')
            elif action['kind'] == 'stage-pirate-base-minerals':
                raw = stage_minerals(driver, vision, directory, raw, fixture['transport_mineral_input'])
            if label in plan:
                raw = original.stable(driver, vision, directory / f'{label}-settled.png', 45, turn)
                world = census(driver, raw)
                tiles = locations.tiles_at_checkpoint(driver, raw['map'])['tiles']
                by_xy = {(tile[1], tile[2]): tile_state(tile) for tile in tiles}
                tile_reads.setdefault(turn, by_xy)
                world['pirate_sites'] = {'bases': [by_xy[b['x'], b['y']] for b in world['bases'] if b['owner'] == contract.PIRATES],
                                         'sea_units': [by_xy[u['x'], u['y']] for u in world['units']
                                                       if u['owner'] == contract.PIRATES and u['prototype_id'] in contract.DESIGNS]}
                if turn == 1:
                    world['terrain_census'] = coast.terrain_census(tiles)
                points.append({'id': plan[label], 'after_action': label, 'state': world})
        events = driver.finish()
        points[-1]['state']['pirate_naval_trace'] = contract.normalize(events, points, tile_reads)
        result = {'checkpoints': points}
        validate_reference_output(result, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), roster_input_sha256=roster_hash), result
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
        raise ProtocolError('Undeclared original AI naval input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original naval artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI naval observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-pirate-naval-v1', adapter_sha256=initial,
                        observation='Original Pirates Transport Foil selection, native creation and bounded water actions.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI naval trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
