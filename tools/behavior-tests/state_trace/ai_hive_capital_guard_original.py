#!/usr/bin/env python3
"""Record original Hive responses to a held hostile Scout with and without declared Vendetta."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_base_decisions_original as decision, ai_hive_capital_guard_contract as contract
from state_trace import ai_rival_attack_original as combat, ecology_bloom_original as bloom, original
from state_trace import rendered_world_original as camera, sea_level_turn_original as rendering
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_capital_guard_win.py'


def fingerprint():
    digest = hashlib.sha256((decision.fingerprint() + combat.fingerprint() + rendering.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, WINDOWS_HELPER,
                 DIRECTORY / 'ai_rival_movement_win.py'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class GuardDriver(decision.ProductionDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage(driver, raw, fixture):
    scout = raw['units'][0]
    if (raw['turn'], len(raw['units']), len(raw['bases']), scout['runtime_id'], scout['owner'],
            scout['prototype_id'], scout['order_code'], scout['damage'], [scout['x'], scout['y']]) != (
            1, 7, 7, 0, 1, 2, 2, 0, contract.GAIA):
        raise ProtocolError('Original Hive guard fixture requires the held stock Gaian and seven starting actors')
    flags = fixture['bilateral_flags']
    if flags not in contract.FLAGS:
        raise ProtocolError('Original Hive guard fixture uses an undeclared relationship word')
    memory = original.NativeMemory(driver)
    try:
        original_relations = combat.relations(memory)
        expected = dict(original_relations)
        pid = int(Path(memory.file.name).parent.name)
        with Path(memory.file.name).open('r+b', buffering=0) as file:
            os.kill(pid, signal.SIGSTOP)
            try:
                for owner, peer in ((1, 2), (2, 1)):
                    if original_relations[owner, peer] != 0:
                        raise ProtocolError('Original Hive guard fixture changed a non-stock starting relationship')
                    address = combat.relation_address(memory, owner, peer)
                    data = struct.pack('<I', flags)
                    if os.pwrite(file.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError('Original Hive guard fixture failed exact relationship readback')
                    expected[owner, peer] = flags
                if combat.relations(memory) != expected:
                    raise ProtocolError('Original Hive guard fixture altered another directed relationship')
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    staged = original.native(driver)
    if staged != raw:
        raise ProtocolError('Original Hive guard fixture changed an unrelated starting world projection')
    return staged


def snapshot(driver, raw):
    state, tiles = bloom.state_snapshot(driver, raw)
    memory = original.NativeMemory(driver)
    try:
        direct = combat.relations(memory)
        address = memory.address(camera.MAP_CONSOLE + camera.CAMERA_FIELDS)
        zoom, x, y = struct.unpack('<3i', memory.read(address, 12))
    finally:
        memory.close()
    index = {tuple(row[1:3]): row for row in tiles}
    actors = {row['owner']: row for row in raw['units']}
    state['capital_guard_native'] = {
        'camera': {'zoom_factor': zoom, 'target_tile': [x, y]},
        'tiles': {'gaia': index[tuple(contract.GAIA)], 'hive_capital': index[tuple(contract.CAPITAL)],
                  'hive_scout': index[actors[2]['x'], actors[2]['y']]},
        'relations': {f'{owner}:{peer}': value for (owner, peer), value in direct.items()},
        'unit_visibility': {f'player:{owner}': index[actor['x'], actor['y']][6] for owner, actor in actors.items()},
    }
    return state, tiles


def paint(image, vision, year):
    glyph = bloom.glyph
    return rendering.viewport({
        'mission-year': glyph(image, vision, f'MISSION YEAR {year}', (784, 726, 900, 741), bloom.TEAL),
        'turn-complete': glyph(image, vision, 'TURN COMPLETE', (835, 576, 966, 592), (228, 104, 24)),
        'gaia-city': glyph(image, vision, "GAIA'S LANDING", (410, 328, 618, 343), camera.BASE_LABEL_COLOR),
    })


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = GuardDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        presentation = rendering.frame(driver, vision, directory / 'held.png', lambda image: paint(image, vision, 2101))
        before = original.native(driver)
        held, entry = snapshot(driver, before)
        held['capital_guard_presentation'] = presentation
        prepared, staged = snapshot(driver, stage(driver, before, fixture))
        driver.arm_after_hold(0)
        driver.click(890, 584)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        presentation = rendering.frame(driver, vision, directory / 'resolved.png', lambda image: paint(image, vision, 2102))
        settled, result = snapshot(driver, original.native(driver))
        settled['capital_guard_presentation'] = presentation
        points = []
        for spec, (state, tiles) in zip(case['input']['checkpoints'], ((held, entry), (prepared, staged), (settled, result)), strict=True):
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            points.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        settled['capital_guard_trace'] = contract.normalize(points, fixture, events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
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
        raise ProtocolError('Undeclared original Hive capital guard input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original Hive capital guard pair changed its runtime or initial map')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive capital guard recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive capital guard case failed: {error}', file=sys.stderr)
        raise
