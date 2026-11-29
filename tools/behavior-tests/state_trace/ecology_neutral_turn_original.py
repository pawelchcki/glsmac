#!/usr/bin/env python3
"""Follow the original outbreak's two neutral units through normal turns."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_base_capture_original as capture, ai_opening_original as opening
from state_trace import ai_rival_expansion_stock_original as stock, ecology_bloom_original as bloom
from state_trace import ecology_neutral_turn_contract as contract, ecology_outbreak_original as outbreak, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ecology_neutral_turn_win.py'
MOVEMENT_HELPER = DIRECTORY / 'ai_rival_movement_win.py'
CONTRACT_DOC = DIRECTORY / 'ecology-neutral-turn-contract.md'


def fingerprint():
    digest = hashlib.sha256(outbreak.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, MOVEMENT_HELPER, CONTRACT_DOC,
                 contract.SOURCE, contract.CASES, contract.BASELINE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class NeutralDriver(outbreak.OutbreakDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def reproduce_birth(driver, vision, directory):
    opening.wait_turn_complete(driver, vision, directory / 'held-ready.png')
    driver.arm_after_hold(0)
    driver.click(890, 584)
    bloom.wait_marker(driver, directory, 'eco-entry')
    _, entry_tiles = outbreak.read_snapshot(driver)
    outbreak.stage_history(driver, 6)
    (directory / 'eco-entry.ack').touch()
    for phase in outbreak.contract.scenes(6):
        outbreak.observe_scene(driver, vision, directory, phase)
        x, y = outbreak.contract.CLICKS[phase]
        if phase in outbreak.contract.STORIES:
            subprocess.run(['xdotool', 'mousemove', '--sync', str(x), str(y), 'click', '1'],
                           env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=10)
        else:
            driver.click(x, y)
    bloom.wait_marker(driver, directory, 'eco-return')
    (directory / 'eco-return.ack').touch()
    capture.settled_round(driver, vision, directory, 2102)
    state, tiles = outbreak.observe_scene(driver, vision, directory, 'resolved')
    state['ecology']['terrain'] = bloom.contract.terrain(entry_tiles, tiles)
    return state, tiles


def hud(frame, vision, year):
    with vision.Image.open(frame) as shot:
        if shot.size != (1024, 768):
            raise VisionError('Original neutral turn HUD requires its unscaled viewport')
        image = shot.convert('RGB')
    elements = {
        'mission-year': bloom.glyph(image, vision, f'MISSION YEAR {year}', (784, 726, 900, 741), bloom.TEAL),
        'terrain': bloom.glyph(image, vision, 'XENOFUNGUS', (146, 650, 231, 670), bloom.GREEN),
        'tile-coordinates': bloom.glyph(image, vision, '(20,62)', (185, 676, 236, 697), bloom.GREEN, compact=True),
        'turn-complete': bloom.glyph(image, vision, 'TURN COMPLETE', (833, 574, 977, 591), (228, 104, 24)),
    }
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def bind_tiles(state, census):
    sites = {tuple(row[1:3]): row for row in census}
    state['neutral_tiles'] = {'route': [sites[tuple(tile)] for tile in contract.ROUTE]}


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = NeutralDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        origin, starting_census = reproduce_birth(driver, vision, directory)
        baseline = read_json(contract.BASELINE)
        contract.check_origin(origin, baseline)
        bind_tiles(origin, starting_census)
        phases = {'outbreak-2102': origin}
        for turn in fixture['follow_up_turns']:
            year = 2100 + turn
            label = f'year-{year}'
            stock.advance_round(driver, vision, directory, label, turn)
            state, tiles = outbreak.read_snapshot(driver)
            state['ecology']['terrain'] = bloom.contract.terrain(starting_census, tiles)
            state['ecology_presentation'] = hud(directory / f'{label}.png', vision, year)
            bind_tiles(state, tiles)
            phases[label] = state
        events = driver.finish()
        points = [{**spec, 'state': phases[spec['id']]} for spec in case['input']['checkpoints']]
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['neutral_turn_trace'] = contract.normalize(points, fixture, events, baseline)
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
        raise ProtocolError('Undeclared original neutral follow-up input')
    case, = request['cases']
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='original-neutral-turn-', dir=args.artifacts))
    reference, output = capture_case(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original neutral turn observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=case['input']['fixture']['profile'], adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original neutral turn capture failed: {error}', file=sys.stderr)
        raise
