#!/usr/bin/env python3
"""Record original replacement Transport construction and the old Scout link."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_production_original as production, cargo_post_sea_fall_original as post
from state_trace import cargo_slot_reuse_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'cargo_slot_reuse_win.py'
prior, original, rising = post.prior, post.original, post.rising
bloom, cargo = post.bloom, post.cargo


def fingerprint():
    digest = hashlib.sha256((post.fingerprint() + production.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD, WINDOWS_HELPER,
                 DIRECTORY / 'ai_base_decisions_win.py', DIRECTORY / 'ai_pirate_naval_win.py'):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ReuseDriver(prior.CargoFallDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def stage_production(driver, fixture):
    raw = original.native(driver)
    city, = [row for row in raw['bases'] if row['owner'] == 1]
    before = fixture['natural_minerals']
    if ((raw['turn'], city['runtime_id'], city['x'], city['y'], city['project_id'], city['raw_minerals'])
            != (3, 0, *contract.CITY, contract.PROJECT, before)):
        raise ProtocolError('Original replacement Transport mineral fixture missed its prior production queue')
    target = fixture['declared_minerals']
    if target == before:
        return
    production.stage_minerals(driver, city, before, target)
    city['raw_minerals'] = target
    if original.native(driver) != raw:
        raise ProtocolError('Original replacement Transport fixture changed other observed state')


def projected(driver, entry_tiles):
    state, tiles = prior.snapshot(driver)
    state['terrain'] = prior.falling.contract.terrain(entry_tiles, tiles)
    return state


def begin(driver, observer, vision, menu, directory, manifest):
    points, entry_tiles, source, map_digest = post.capture_prefix(driver, observer, vision, menu, directory, manifest)
    original.base.raw_key(driver, post.contract.COMMAND)
    state, tiles = rising.frame(driver, vision, directory / 'after-west.png',
                                lambda image: post.observe_after(driver, vision, image, True))
    state['terrain'] = prior.falling.contract.terrain(entry_tiles, tiles)
    return points, state, entry_tiles, source, map_digest


def compare_prefix(points, moved, events, fixture, manifest, expected_fall, expected_move):
    start = points[-1]['state']
    start['cargo_sea_fall_trace'] = prior.contract.normalize(points, manifest['input']['fixture'], events)
    if {'checkpoints': points} != expected_fall:
        raise ProtocolError('Original replacement Transport differs from the frozen sea-fall prefix')
    _, expected = expected_move['checkpoints']
    move_points = [{'id': 'selected-shore', 'state': start}, {'id': 'after-west', 'state': moved}]
    moved['cargo_post_sea_fall_trace'] = post.contract.normalize(move_points, fixture)
    if moved != expected['state']:
        raise ProtocolError('Original replacement Transport differs from the frozen independent Scout move')


def hud(image, vision, *, build, cargo_count):
    glyph = bloom.glyph
    green = bloom.GREEN
    ship = cargo_count is not None
    elements = {
        'unit': glyph(image, vision, 'TRANSPORT' if ship else 'SCOUT PATROL', (29, 638, 118, 655), green),
        'moves': glyph(image, vision, 'MOVES: 3' if ship else 'MOVES: 1', (12, 696, 100, 710), green),
        'orders': glyph(image, vision, 'NO ORDERS', (12, 724, 100, 738) if ship else (12, 710, 100, 724), green),
        'coordinates': glyph(image, vision, '(19,67)', (185, 678, 236, 696), green, compact=True),
        'height': glyph(image, vision, 'ELEV: 285M', (145, 621, 236, 639), green),
        'terrain': glyph(image, vision, 'FLAT & ARID', (145, 637, 238, 652), green),
        'mission-year': glyph(image, vision, 'MISSION YEAR 2104', (784, 726, 900, 741), bloom.TEAL),
    }
    if ship:
        elements['cargo'] = glyph(image, vision, f'CARGO: {cargo_count}/2', (12, 710, 100, 724), green)
    notice = (291, 586, 505, 603)
    if build:
        elements['production-notice'] = glyph(image, vision, contract.BUILD_NOTICE, notice, bloom.TEAL)
    elif bloom.TEAL in set(image.crop(notice).getdata()):
        raise VisionError('Original natural mineral control unexpectedly shows a production notice')
    pixels = image.load()
    origins = [x for x in (143, 209, 275) if all(pixels[col, 707] == cargo.STACK_EDGE for col in range(x, x + 65))]
    if len(origins) != 1:
        raise VisionError('Original replacement Transport HUD lacks its unique selection outline')
    left, = origins
    elements['stack-focus'] = {
        'label': 'Transport' if ship else 'Scout Patrol',
        'bounds': cargo.launch.bounds(image, (left, 706, left + 65, 756), {cargo.STACK_EDGE}),
        'measurement': 'painted-outline',
    }
    return rising.viewport(elements)


def observe(driver, vision, menu, directory, entry_tiles, phase, build):
    cargo_count = {'inspect-empty': 0, 'board-scout': 1}.get(phase)
    menus = {'action-main': 'main-menu', 'action-menu': 'action-menu', 'board-scout': 'main-menu'}
    expected_menu = menus.get(phase)

    def sample(image):
        paint = hud(image, vision, build=build, cargo_count=cargo_count)
        records = cargo.observe_menu(image, menu)
        identity = {row['id'] for row in records}
        if ((expected_menu is None and records) or (expected_menu is not None and expected_menu not in identity)
                or (expected_menu == 'main-menu' and 'action-menu' in identity)):
            raise VisionError('Original replacement Transport HUD and menu did not reach the declared phase')
        state = projected(driver, entry_tiles)
        native = cargo.live_state(driver)
        expected_selection = [1, 0 if cargo_count is None else 7]
        if (state['turn'] != 4 or state['cargo_native']['selection'] != expected_selection
                or native['modal_state'] != int(phase == 'action-menu') or native['workshop_open']):
            raise VisionError('Original replacement Transport HUD and native selection have not settled')
        paint['menu'] = records
        state['cargo_slot_reuse_presentation'] = paint
        state['cargo_slot_reuse_port'] = {
            'design': native['design'], 'garrison': native['garrison'], 'modal_state': native['modal_state'],
        }
        return state

    return rising.frame(driver, vision, directory / f'{phase}.png', sample)


def follow_boarding(driver, vision, menu, directory, entry_tiles, frames):
    def capture(phase):
        state = observe(driver, vision, menu, directory, entry_tiles, phase, True)
        frames[phase] = state
        return state['cargo_slot_reuse_presentation']

    driver.click(240, 724)
    capture('inspect-empty')
    driver.click(305, 724)
    driver.click(60, 539)
    main = capture('action-main')
    action, = [row for row in main['menu'] if row['id'] == 'action-header']
    left, top, right, bottom = action['bounds']
    driver.click((left + right) // 2, (top + bottom) // 2)
    actions = capture('action-menu')
    board = [row for row in actions['menu'] if row['id'] == 'command-board' and row['tone'] == 'light']
    if len(board) != 1:
        raise ProtocolError('Original replacement Transport did not offer the actual enabled board control')
    left, top, right, bottom = board[0]['bounds']
    driver.click((left + right) // 2, (top + bottom) // 2)
    capture('board-scout')


def capture_case(args, case, manifest, move_fixture, expected_fall, expected_move, directory):
    fixture = case['input']['fixture']
    build = fixture['declared_minerals'] != fixture['natural_minerals']
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    menu = cargo.menus.glyphs.IngameMenuVision()
    driver = None
    try:
        driver = ReuseDriver(args.assets, args.wine, directory)
        prefix, moved, entry_tiles, source, map_digest = begin(driver, observer, vision, menu, directory, manifest)
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'ready-next-turn.png')
        stage_production(driver, fixture)
        frames = {'after-west': moved, 'prepared': projected(driver, entry_tiles)}
        driver.click(890, 584)
        bloom.capture.settled_round(driver, vision, directory, 2104)
        frames['new-round'] = observe(driver, vision, menu, directory, entry_tiles, 'new-round', build)
        if build:
            follow_boarding(driver, vision, menu, directory, entry_tiles, frames)
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'frames': frames, 'events': events}, indent=2) + '\n')
        prefix_events = expected_fall['checkpoints'][-1]['state']['cargo_sea_fall_trace']['events']
        sea_events, production_events = events[:len(prefix_events)], events[len(prefix_events):]
        compare_prefix(prefix, moved, sea_events, move_fixture, manifest, expected_fall, expected_move)
        points = [{**spec, 'state': frames[spec['id']]} for spec in case['input']['checkpoints']]
        points[-1]['state']['cargo_slot_reuse_trace'] = contract.normalize(points, fixture, production_events)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_digest, gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prefix_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        return metadata, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
        menu.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original replacement Transport route')
    initial = fingerprint()
    fall_cases, move_cases = read_json(prior.contract.CASES), read_json(post.contract.CASES)
    fall_record, move_record = read_json(post.contract.PREFIX_RECORD), read_json(contract.PREFIX_RECORD)
    if ((fall_record['repeat'], move_record['repeat']) != (2, 2)
            or (fall_record['reference']['adapter_sha256'], move_record['reference']['adapter_sha256'])
            != (prior.fingerprint(), post.fingerprint())):
        raise ProtocolError('Original replacement Transport requires both exact frozen prefixes')
    fall_outputs, move_outputs = validate_observations(fall_record, fall_cases), validate_observations(move_record, move_cases)
    move_case = next(case for case in move_cases['cases'] if case['id'] == contract.PREFIX_CASE)
    move_fixture = move_case['input']['fixture']
    manifest = next(case for case in fall_cases['cases'] if case['id'] == move_fixture['prefix_case'])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, manifest, move_fixture, fall_outputs[manifest['id']],
                                       move_outputs[move_case['id']], directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original replacement Transport pair changed its runtime or source setup')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original replacement Transport recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original replacement Transport capture failed: {error}', file=sys.stderr)
        raise
