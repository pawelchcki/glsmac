#!/usr/bin/env python3
"""Record original native wildlife creation during the established ecology bloom."""

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_base_capture_original as capture, ai_opening_original as opening
from state_trace import ai_production_original as production, ai_rival_expansion_stock_original as stock
from state_trace import ecology_bloom_original as bloom, ecology_outbreak_contract as contract, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ecology_outbreak_win.py'
CONTRACT_DOC = DIRECTORY / 'ecology-outbreak-contract.md'


def fingerprint():
    digest = hashlib.sha256(bloom.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, CONTRACT_DOC, contract.SOURCE, contract.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class OutbreakDriver(bloom.EcologyDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_history(driver, historical_modifier):
    bloom.stage_at_entry(driver, 200)
    memory = original.NativeMemory(driver)
    try:
        modifier = memory.address(bloom.CLEAN_MINERALS + bloom.FACTION_STRIDE)
        if (memory.image_word(bloom.CURRENT_BASE_SLOT) != 0
                or memory.image_word(bloom.CURRENT_BASE) != memory.address(production.BASE_TABLE)
                or memory.word(modifier, signed=True) != 0 or historical_modifier not in (5, 6)):
            raise ProtocolError('Original native wildlife input missed the paused clean-minerals history fixture')
        data = struct.pack('<i', historical_modifier)
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            if os.pwrite(writer.fileno(), data, modifier) != len(data) or memory.read(modifier, len(data)) != data:
                raise ProtocolError('Original clean-minerals history input failed native readback')
    finally:
        memory.close()


def read_snapshot(driver):
    state, tiles = bloom.state_snapshot(driver, original.native(driver))
    wildlife = [unit for unit in state['units'] if unit['owner'] == 'player:0']
    if wildlife:
        state['players'].insert(0, {'id': 'player:0', 'faction': 'NATIVE LIFE', 'is_human': False})
        memory = original.NativeMemory(driver)
        try:
            for unit in wildlife:
                record = memory.address(production.UNIT_TABLE + unit['native_slot'] * production.UNIT_STRIDE)
                unit['native_morale'] = memory.read(record + 36, 1)[0]
        finally:
            memory.close()
    return state, tiles


def viewport(elements):
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def story_paint(frame, vision, phase):
    with vision.Image.open(frame) as png:
        if png.size != (1024, 768):
            raise VisionError('Original outbreak story requires the unscaled viewport')
        image = png.convert('RGB')
    label, region = contract.STORIES[phase]
    words = text(image, region, bloom.TEAL, vision.vision)
    if label not in words:
        raise VisionError(f'Original outbreak story expected {label}, read {words}')
    return viewport({'opening-words': {'label': label, 'bounds': bounds(image, region, {bloom.TEAL}),
                                      'measurement': 'glyph-pixels'},
                     'story-text': {'bounds': bounds(image, (12, 174, 663, 594), {bloom.TEAL}),
                                    'measurement': 'glyph-pixels'}})



def observe_scene(driver, vision, directory, phase):
    frame = directory / f'{phase}.png'
    deadline = time.monotonic() + 40
    last_error = None
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        try:
            if phase in contract.STORIES:
                painted = story_paint(frame, vision, phase)
            else:
                view = 'interlude-cover' if phase.endswith('-cover') else phase
                painted = bloom.paint(frame, vision, view, True)
        except VisionError as error:
            last_error = error
            time.sleep(.15)
            continue
        state, tiles = read_snapshot(driver)
        state['ecology_presentation'] = painted
        return state, tiles
    raise ProtocolError(f'Original outbreak scene {phase} did not settle: {last_error}')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = OutbreakDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held.png')
        pressed = fixture['clean_minerals_input']
        frames = {'held': read_snapshot(driver)}
        driver.arm_after_hold(0)
        driver.click(890, 584)
        marker = bloom.wait_marker(driver, directory, 'eco-entry')
        frames['eco-entry'] = read_snapshot(driver)
        frames['eco-entry'][0]['ecology_event'] = marker
        stage_history(driver, pressed)
        frames['eco-input'] = read_snapshot(driver)
        frames['eco-input'][0]['ecology_event'] = {'event_index': marker['event_index'] + 1}
        (directory / 'eco-entry.ack').touch()
        for phase in contract.scenes(pressed):
            frames[phase] = observe_scene(driver, vision, directory, phase)
            x, y = contract.CLICKS[phase]
            if phase in contract.STORIES:
                subprocess.run(['xdotool', 'mousemove', '--sync', str(x), str(y), 'click', '1'],
                               env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=10)
            else:
                driver.click(x, y)
        marker = bloom.wait_marker(driver, directory, 'eco-return')
        frames['eco-return'] = read_snapshot(driver)
        frames['eco-return'][0]['ecology_event'] = marker
        (directory / 'eco-return.ack').touch()
        capture.settled_round(driver, vision, directory, 2102)
        frames['resolved'] = observe_scene(driver, vision, directory, 'resolved')
        events = driver.finish()
        entry_tiles = frames['eco-entry'][1]
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['ecology']['terrain'] = contract.bloom.terrain(entry_tiles, tiles)
            points.append({**spec, 'state': state})
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['outbreak_trace'] = contract.normalize(points, fixture, events)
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
        raise ProtocolError('Undeclared original native outbreak input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    rows = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original wildlife control and positive environments differ')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original wildlife outbreak observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile='ecology-outbreak-v1', adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original wildlife outbreak capture failed: {error}', file=sys.stderr)
        raise
