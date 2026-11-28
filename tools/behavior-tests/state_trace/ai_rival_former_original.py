#!/usr/bin/env python3
"""Record a source-provisioned original Hive AI Former through terrain work."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_former_contract as contract
from state_trace import ai_turn_order_original as tracing, ai_opening_original as opening, original
from state_trace import world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as source_inputs
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-rival-former-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_rival_former_win.py'
TERRAFORM_TABLE = 0x00691878
TERRAFORM_STRIDE = 32


def fingerprint():
    digest = hashlib.sha256(tracing.fingerprint().encode('ascii') + stock.fingerprint().encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER,
                 Path(locations.__file__), Path(source_inputs.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class FormerDriver(tracing.DebugDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError('Original AI Former observer did not finish cleanly')
        rows = [json.loads(line) for line in self.events.read_text(encoding='utf-8').splitlines()]
        if (len(rows) <= 3 or rows[:2] != [{'kind': 'started'}, {'kind': 'ready'}]
                or rows[-1] != {'kind': 'finished'}):
            raise ProtocolError('Incomplete original AI Former work capture')
        return rows[2:-1]


def stage_source_bonus(game, fixture):
    path, = [item for item in game.iterdir() if item.is_file() and item.name.lower() == 'hive.txt']
    bonus = fixture['source_bonus']
    lines, rows = source_inputs.block_rows(path.read_bytes(), bonus['faction'])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip('\r\n')
    fields = {part.strip() for part in content.split(',')}
    if ';' in content or 'UNIT' in fields or bonus['technology'] in fields:
        raise ProtocolError('Unexpected original Hive faction source bonuses')
    lines[index] = (f"{content.rstrip().rstrip(',')}, UNIT, {bonus['starting_unit_id']}, "
                    f"TECH, {bonus['technology']}" + raw[len(content):])
    modified = ''.join(lines).encode('latin1')
    path.write_bytes(modified)
    return hashlib.sha256(modified).hexdigest()


def tile(driver, geometry, tile_xy):
    rows = locations.tiles_at_checkpoint(driver, geometry)['tiles']
    match, = [row for row in rows if row[1:3] == tile_xy]
    return dict(x=match[1], y=match[2], territory_owner_slot=match[7], occupant_slot=match[8], items=match[9])


def work_definition(driver, action):
    memory = original.NativeMemory(driver)
    try:
        row = TERRAFORM_TABLE + action * TERRAFORM_STRIDE
        return dict(id=action, name=memory.text(memory.image_word(row)), item_bit=memory.image_word(row + 16))
    finally:
        memory.close()


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = FormerDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(original.base.arid_map())
        fixture = case['input']['fixture']
        source_sha256 = stage_source_bonus(driver.work / 'game', fixture)
        first = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        turn = first['turn']
        checkpoints = []
        raw = first
        for action in case['input']['actions']:
            kind, point = action['kind'], action['id']
            if kind == 'hold-human-and-end-turn':
                original.timing.hold_units(driver)
                if turn == fixture['watch']['from_turn']:
                    actor = contract.pick_former(raw['units'])
                    opening.wait_turn_complete(driver, vision, directory / f'{point}-held.png')
                    driver.arm_after_hold(actor['runtime_id'])
                turn += 1
                opening.next_turn(driver, vision, directory, point, turn)
            raw = original.stable(driver, vision, directory / f'{point}.png', 45, turn)
            state = stock.colony_state(driver, raw)
            work_by_slot = {unit['runtime_id']: unit['work'] for unit in raw['units']}
            for unit in state['units']:
                unit['work_counter'] = work_by_slot[unit['native_slot']]
            state['former_work_tile'] = tile(driver, raw['map'], fixture['watch']['tile'])
            checkpoints.append({'id': point, 'after_action': point, 'state': state})
        definition = work_definition(driver, fixture['watch']['action'])
        checkpoints[-1]['state']['rival_former_work'] = contract.normalize(driver.finish(), checkpoints, definition)
        output = {'checkpoints': checkpoints}
        validate_reference_output(output, case['input'])
        return dict(driver.metadata, hive_input_sha256=source_sha256), output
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
        raise ProtocolError('Undeclared original AI Former work input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original AI Former work artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original AI Former work observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-rival-former-v1', adapter_sha256=initial,
                        map_sha256=hashlib.sha256(original.base.arid_map()).hexdigest(),
                        observation='Original AI Former unit order, native terrain work and exact completion with all-player snapshots.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original AI Former work trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
