#!/usr/bin/env python3
"""Record original Gaia's Landing ecology upkeep and its first visible fungus bloom."""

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
from state_trace import ai_facility_maintenance_original as facilities, ai_production_original as production
from state_trace import ai_rival_expansion_stock_original as stock, ecology_bloom_contract as contract
from state_trace import original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import multiplayer_setup_original as ui, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ecology_bloom_win.py'
CONTRACT_DOC = DIRECTORY / 'ecology-bloom-contract.md'
CURRENT_BASE, CURRENT_BASE_SLOT = 0x0090EA30, 0x00689370
DAMAGE_OFFSET = 72
CLEAN_MINERALS, ECOLOGY_ACCUMULATOR, FACTION_STRIDE = 0x0096CE44, 0x0096D1DC, 0x20CC
BLUE, TEAL, GREEN, NOTICE = (92, 124, 188), (60, 148, 124), (116, 156, 56), (232, 212, 140)


def fingerprint():
    digest = hashlib.sha256(capture.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, CONTRACT_DOC, contract.SOURCE, contract.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class EcologyDriver(capture.CaptureDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def state_snapshot(driver, raw):
    state = stock.colony_state(driver, deepcopy(raw))
    economy = facilities.read_maintenance_state(driver, state)
    memory = original.NativeMemory(driver)
    try:
        baselines = {}
        for city in state['bases']:
            field = production.BASE_TABLE + city['native_slot'] * production.BASE_STRIDE + DAMAGE_OFFSET
            baselines[city['id']] = {'damage': memory.image_word(field, signed=True),
                                    'facility_ids': economy['installed_facilities'][city['id']]}
        counters = {}
        for owner in range(1, 8):
            offset = owner * FACTION_STRIDE
            counters[f'player:{owner}'] = {
                'clean_minerals_modifier': memory.image_word(CLEAN_MINERALS + offset, signed=True),
                'ecology_accumulator': memory.image_word(ECOLOGY_ACCUMULATOR + offset, signed=True),
            }
    finally:
        memory.close()
    state['ecology'] = {'cities': baselines, 'faction_counters': counters, 'treasuries': economy['treasuries']}
    census = locations.tiles_at_checkpoint(driver, state['map'])['tiles']
    return state, census


def stage_at_entry(driver, pressure):
    memory = original.NativeMemory(driver)
    try:
        base = memory.address(production.BASE_TABLE)
        if (memory.image_word(CURRENT_BASE_SLOT) != 0 or memory.image_word(CURRENT_BASE) != base
                or struct.unpack('<hhB', memory.read(base, 5)) != (19, 67, 1)
                or memory.word(base + DAMAGE_OFFSET, signed=True) != 0):
            raise ProtocolError('Original ecology fixture missed the live paused first-city entry')
        x, y = contract.BLOOM_TILE
        tile = memory.image_word(locations.MAP_TILE_POINTER) + locations.MAP_RECORD_BYTES * (20 * y + x // 2)
        flags = memory.read(tile, 12)
        if flags[4] != 0 or flags[7] != 1 or struct.unpack_from('<I', flags, 8)[0] != 0:
            raise ProtocolError('Original ecology visibility fixture did not find its unmodified target tile')
        with Path(memory.file.name).open('r+b', buffering=0) as writer:
            sources = [(tile + 4, b'\x02')]
            if pressure:
                sources.append((base + DAMAGE_OFFSET, struct.pack('<i', pressure)))
            for address, data in sources:
                if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                    raise ProtocolError('Original first-city ecology fixture failed exact native readback')
    finally:
        memory.close()


def wait_marker(driver, directory, phase):
    marker = directory / f'{phase}.json'
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline and driver.process.poll() is None:
        if marker.is_file():
            return read_json(marker)
        time.sleep(.025)
    raise ProtocolError(f'Original first-city ecology did not reach {phase}')


def glyph(image, vision, label, box, color, compact=False):
    displayed = text(image, box, color, vision.vision, compact=compact).replace('’', "'")
    expected = label.replace(' ', '') if compact else label
    if displayed != expected:
        raise VisionError(f'Original ecology paint expected {label}, read {displayed}')
    return {'label': label, 'bounds': bounds(image, box, {color}), 'measurement': 'glyph-pixels'}


def paint(frame, vision, phase, positive):
    with vision.Image.open(frame) as shot:
        if shot.size != (1024, 768):
            raise VisionError('Original ecology requires the unscaled viewport')
        image = shot.convert('RGB')
    elements = {}
    if phase == 'interlude-cover':
        for name, label, box, compact in (
            ('title', 'INTERLUDE', (449, 285, 576, 315), False),
            ('subtitle', 'FROM', (467, 326, 563, 351), False),
            ('book', 'THE BOOK OF PLANET', (418, 364, 602, 391), False),
        ):
            elements[name] = glyph(image, vision, label, box, BLUE, compact=compact)
        elements['date'] = glyph(image, vision, '2102', (506, 401, 575, 429), BLUE)
        elements['date']['bounds'] = bounds(image, (451, 401, 575, 429), {BLUE})
        box = (197, 476, 824, 513)
    elif phase == 'interlude-story':
        elements['opening-words'] = glyph(image, vision, 'IN THE DARKNESS,', (20, 190, 150, 208), TEAL)
        elements['story-text'] = {'bounds': bounds(image, (12, 185, 637, 585), {TEAL}), 'measurement': 'glyph-pixels'}
    elif phase == 'fungus-warning':
        elements['caption'] = glyph(image, vision, 'OPERATIONS DIRECTOR', (399, 260, 621, 281), BLUE)
        elements['message'] = glyph(image, vision, contract.WARNING, (383, 286, 780, 307), BLUE)
        elements['illustration'] = {'bounds': bounds(image, (175, 285, 383, 410), {(30, 53, 30)}),
                                    'measurement': 'painted-illustration-frame'}
        box = (175, 417, 853, 451)
    elif phase == 'eco-return' and positive:
        elements['map-warning'] = glyph(image, vision, contract.WARNING, (395, 518, 643, 540), NOTICE)
    elif phase == 'resolved':
        elements['mission-year'] = glyph(image, vision, 'MISSION YEAR 2102', (784, 726, 900, 741), TEAL)
        if positive:
            elements['terrain'] = glyph(image, vision, 'XENOFUNGUS', (146, 650, 231, 670), GREEN)
            elements['tile-coordinates'] = glyph(image, vision, '(20,62)', (185, 676, 236, 697), GREEN, compact=True)
    if phase in ('interlude-cover', 'fungus-warning'):
        x, y = contract.INPUTS[phase]
        if ui.contrasted(vision.vision, image, (x - 21, y - 10, x + 22, y + 11), dark=True) != 'OK':
            raise VisionError('Original ecology acknowledgment control is not visible')
        elements['ok'] = {'label': 'OK', 'bounds': bounds(image, box, spatial.CONTROL_FILL),
                          'measurement': 'painted-control'}
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def observe(driver, vision, directory, phase, positive, marker=None):
    frame = directory / f'{phase}.png'
    last_error = None
    deadline = time.monotonic() + (9 if marker else 40)
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        try:
            presentation = paint(frame, vision, phase, positive) if phase in (*contract.SCENES, 'eco-return', 'resolved') else None
        except VisionError as error:
            last_error = error
            time.sleep(.12)
            continue
        state, tiles = state_snapshot(driver, original.native(driver))
        if presentation is not None:
            state['ecology_presentation'] = presentation
        if marker is not None:
            state['ecology_event'] = marker
        return state, tiles
    raise ProtocolError(f'Original first-city ecology phase {phase} did not settle: {last_error}')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = EcologyDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held-ready.png')
        pressure = fixture['ecological_damage_input']
        positive = pressure != 0
        frames = {'held': state_snapshot(driver, original.stable(driver, vision, directory / 'held.png', 45, 1))}
        driver.arm_after_hold(0)
        driver.click(890, 584)
        marker = wait_marker(driver, directory, 'eco-entry')
        frames['eco-entry'] = observe(driver, vision, directory, 'eco-entry', positive, marker)
        stage_at_entry(driver, pressure)
        frames['eco-input'] = state_snapshot(driver, original.native(driver))
        frames['eco-input'][0]['ecology_event'] = {'event_index': marker['event_index'] + 1}
        (directory / 'eco-entry.ack').touch()
        if positive:
            for phase in contract.SCENES:
                frames[phase] = observe(driver, vision, directory, phase, positive)
                x, y = contract.INPUTS[phase]
                if phase == 'interlude-story':
                    subprocess.run(['xdotool', 'mousemove', '--sync', str(x), str(y), 'click', '1'],
                                   env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=10)
                else:
                    driver.click(x, y)
        marker = wait_marker(driver, directory, 'eco-return')
        frames['eco-return'] = observe(driver, vision, directory, 'eco-return', positive, marker)
        (directory / 'eco-return.ack').touch()
        capture.settled_round(driver, vision, directory, 2102)
        frames['resolved'] = observe(driver, vision, directory, 'resolved', positive)
        events = driver.finish()
        entry_tiles = frames['eco-entry'][1]
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['ecology']['terrain'] = contract.terrain(entry_tiles, tiles)
            points.append({**spec, 'state': state})
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['ecology_trace'] = contract.normalize(points, fixture, events)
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
        raise ProtocolError('Undeclared original first-city ecology input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    rows = []
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original ecology positive and control environments differ')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original first-city ecology observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile='ecology-bloom-v1', adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original ecology capture failed: {error}', file=sys.stderr)
        raise
