#!/usr/bin/env python3
"""Trace original compact Show Base Names through quit, restart and new game."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_game_map_preferences_original as prefs
from ui import workshop_special_locations_original as modal


CASES = Path(__file__).with_name('cases') / 'crossfire-preferences-restart.json'
SETUP = prefs.setup
SMALL = prefs.small
SELECTED = {(120, 164, 212), (104, 140, 196)}


def quit_paint(driver, image, vision, selected):
    committed, opened = prefs.read_state(driver)
    if opened or committed != {'pause_at_end': False, 'show_base_names': False}:
        raise SETUP.VisionError('Original Quit dialog should preserve the committed preference')
    title = SETUP.text(image, vision, (285, 94, 512, 111), SETUP.BLUE, "SID MEIER'S ALPHA CENTAURI")
    question = SETUP.text(image, vision, (331, 115, 647, 247), SETUP.BLUE, 'DO YOU REALLY WANT TO QUIT?')
    choices = []
    for index, top, text, check in (
        (0, 249, 'OOPS, NO, WAIT!', 'OOPS'),
        (1, 271, 'YES, THAT’S AN ORDER MISTER!', 'YES'),
    ):
        active = image.getpixel((590, top + 8)) in SELECTED
        if active != (index == selected):
            raise SETUP.VisionError('Original compact Quit choice has not settled')
        row = (152, top, 646, top + 22)
        label = SETUP.text(image, vision, (155, top + 3, 353, top + 19), SETUP.DARK)
        if not label['label'].startswith(check):
            raise SETUP.VisionError('Original compact Quit choice text has not settled')
        choices.append({'label': text, 'bounds': modal.bounds(image, row, prefs.spatial.CONTROL_FILL),
                        'glyph_bounds': label['bounds'], 'selected': active})
    button = SETUP.button(image, vision, (151, 299, 648, 321))
    if button['label'] != 'OK':
        raise SETUP.VisionError('Original compact Quit OK control was not observed')
    return {'committed': committed, 'quit': {'title': title, 'question': question, 'rows': choices, 'ok': button}}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(SETUP.SIZE):
        raise ProtocolError('Expected compact original preference restart')
    with ExitStack() as cleanup:
        audio = cleanup.enter_context(prefs.sink.private_sink(folder))
        driver = SMALL.start_small(args, folder)
        cleanup.callback(driver.close)
        driver.env['PULSE_SERVER'] = audio['PULSE_SERVER']
        driver.env['PULSE_SINK'] = prefs.sink.SINK
        vision = prefs.MenuVision()
        cleanup.callback(vision.close)
        desktop = SMALL.device(driver)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = prefs.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        SMALL.launch_original(driver, spec['video_mode'])
        SETUP.start_world(driver, vision, folder, spec['seed'])
        world = prefs.original.native(driver)
        if world != SETUP.baselines()[0]:
            raise ProtocolError('Original preference restart needs the accepted initial world')
        trace = []

        def observe(identity, read):
            current = SETUP.settle(driver, vision, folder / f'{identity}.png', read)
            if prefs.original.native(driver) != world:
                raise ProtocolError(f'Original preference restart world differs at {identity}')
            trace.append({'id': identity, **current})

        def settings(steps):
            for step in steps:
                if action := step.get('action'):
                    prefs.perform(driver, action, trace[-1])
                observe(step['id'], lambda image: prefs.observe(driver, image, vision, step))

        settings(spec['before_quit'])
        prefs.original.base.raw_key(driver, 'ctrl+q')
        observe('quit-default', lambda image: quit_paint(driver, image, vision, 0))
        driver.key('ArrowDown')
        observe('quit-selected', lambda image: quit_paint(driver, image, vision, 1))
        initial_page = driver.process
        driver.key('Enter')
        exit_status = initial_page.wait(timeout=20)
        settings_file = game / 'Alpha Centauri.Ini'
        if not settings_file.is_file():
            raise ProtocolError('Original Quit did not leave the local preferences file')
        driver.process = subprocess.Popen([str(driver.wine), str(game / 'terranx.exe')],
                                          cwd=game, env=driver.env, stdout=driver.log, stderr=driver.log)
        start = SETUP.sliding(driver, vision, folder, 'cold-title', 'START GAME', True)
        committed, opened = prefs.read_state(driver)
        if opened or committed != {'pause_at_end': False, 'show_base_names': False}:
            raise ProtocolError('Original cold title did not retain the applied map preference')
        trace.append({'id': 'cold-title', 'start_game': {'label': 'START GAME', 'bounds': start, 'selected': True},
                      'committed': committed})
        restarted = folder / 'restarted'
        restarted.mkdir()
        SETUP.start_world(driver, vision, restarted, spec['seed'])
        settings(spec['after_restart'])
        if not trace[-1]['committed']['show_base_names'] or SMALL.device(driver) != desktop:
            raise ProtocolError('Original new game did not restore its observed map default or display')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': prefs.spatial.VIEWPORT_SPACE, 'size': list(SETUP.SIZE), 'desktop': desktop,
                          'audio_route': 'private-null-sink', 'quit_exit_status': exit_status, 'world': world, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact preferences restart')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-preferences-restart-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + prefs.fingerprint().encode()
                    + modal.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
