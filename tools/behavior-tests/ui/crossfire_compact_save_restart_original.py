#!/usr/bin/env python3
"""Trace original compact Save, cold Load, and restored map preference."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_preferences_restart_original as cold
from ui import save_load_locations_original as files


CASES = Path(__file__).with_name('cases') / 'crossfire-compact-save-restart.json'
PREFS, SETUP, SMALL = cold.prefs, cold.SETUP, cold.SMALL
HIDDEN_NAMES = {'pause_at_end': False, 'show_base_names': False}


def save_view(image, vision, filename=None):
    field = {'bounds': files.bounds(image, (250, 294, 550, 314), {files.BLUE})}
    if filename:
        field['text'] = SETUP.text(image, vision, (252, 297, 410, 311), {files.BLUE}, filename)
    controls = {
        'ok': SETUP.button(image, vision, (249, 315, 401, 338)),
        'cancel': SETUP.button(image, vision, (401, 315, 552, 338)),
    }
    if [item['label'] for item in controls.values()] != ['OK', 'CANCEL']:
        raise SETUP.VisionError('Original compact Save buttons have not settled')
    return {
        'title_clipped': True,
        'file_list': {'bounds': files.bounds(image, (246, 2, 553, 292), {files.NAVY})},
        'file_entries': [
            {'label': '..', 'bounds': files.bounds(image, (245, 3, 554, 22), files.SELECTED_FILL),
             'selected': True},
            SETUP.text(image, vision, (267, 26, 325, 42), {files.BLUE}, 'AUTO'),
        ],
        'field': field, 'controls': controls,
    }


def load_view(image, vision, filename):
    title = SETUP.text(image, vision, (350, 202, 450, 227), {files.TEAL}, 'LOAD')
    selected = files.bounds(image, (254, 278, 564, 300), files.SELECTED_FILL)
    label = SETUP.text(image, vision, (279, 279, 394, 294), {files.NAVY}, filename)
    auto = SETUP.text(image, vision, (278, 255, 445, 277), {files.BLUE}, 'AUTO')
    controls = {
        'ok': SETUP.button(image, vision, (257, 546, 409, 572)),
        'cancel': SETUP.button(image, vision, (408, 546, 561, 572)),
    }
    if [item['label'] for item in controls.values()] != ['OK', 'CANCEL']:
        raise SETUP.VisionError('Original compact Load buttons have not settled')
    return {
        'frame': files.bounds(image, (241, 195, 577, 590), {files.INNER_FRAME}),
        'title': title, 'auto': auto,
        'file_list': {'bounds': files.bounds(image, (255, 227, 561, 519), {files.NAVY})},
        'selected_file': {'label': filename, 'bounds': selected, 'glyph_bounds': label['bounds'], 'selected': True},
        'field': {'bounds': files.bounds(image, (258, 522, 560, 546), {files.BLUE})}, 'controls': controls,
    }


def summary_view(image, vision):
    controls = {
        'ok': SETUP.button(image, vision, (173, 382, 398, 404)),
        'cancel': SETUP.button(image, vision, (400, 382, 626, 404)),
    }
    if [item['label'] for item in controls.values()] != ['OK', 'CANCEL']:
        raise SETUP.VisionError('Original compact Load summary buttons have not settled')
    return {
        'frame': files.bounds(image, (163, 180, 637, 419), {files.FRAME}),
        'portrait': {'bounds': files.bounds(image, (164, 210, 305, 383), {(30, 53, 30)})},
        'information_panel': {'bounds': files.bounds(image, (304, 212, 632, 257), {files.INNER_FRAME})},
        'controls': controls,
        'difficulty': SETUP.text(image, vision, (285, 186, 510, 207), {files.BLUE}, 'DIFFICULTY LEVEL: CITIZEN'),
        'leader': SETUP.text(image, vision, (360, 209, 620, 233), {files.BLUE}, 'LADY DEIRDRE OF THE GAIANS'),
        'year': SETUP.text(image, vision, (360, 233, 622, 253), {files.BLUE}, 'MISSION YEAR 2101'),
    }


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(SETUP.SIZE):
        raise ProtocolError('Expected original compact Save and Load scenario')
    with ExitStack() as cleanup:
        audio = cleanup.enter_context(PREFS.sink.private_sink(folder))
        driver = SMALL.start_small(args, folder)
        cleanup.callback(driver.close)
        driver.env['PULSE_SERVER'] = audio['PULSE_SERVER']
        driver.env['PULSE_SINK'] = PREFS.sink.SINK
        vision = PREFS.MenuVision()
        cleanup.callback(vision.close)
        desktop = SMALL.device(driver)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = PREFS.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        SMALL.launch_original(driver, spec['video_mode'])
        SETUP.start_world(driver, vision, folder, spec['seed'])
        world = PREFS.original.native(driver)
        if world != SETUP.baselines()[0]:
            raise ProtocolError('Original Save and Load fixture differs from its accepted world')
        trace = []

        def observe(identity, read, active_world=True):
            state = SETUP.settle(driver, vision, folder / f'{identity}.png', read)
            if active_world and PREFS.original.native(driver) != world:
                raise ProtocolError(f'Original saved world differs at {identity}')
            trace.append({'id': identity, **state})

        def settings(steps):
            for step in steps:
                if action := step.get('action'):
                    PREFS.perform(driver, action, trace[-1])
                observe(step['id'], lambda image: PREFS.observe(driver, image, vision, step))

        settings(spec['before_save'])
        PREFS.original.base.raw_key(driver, 'ctrl+s')
        observe('save-open', lambda image: {'save': save_view(image, vision)})
        filename = spec['filename']
        subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '65', '--', filename],
                       env=driver.env, check=True, timeout=12)
        observe('save-typed', lambda image: {'save': save_view(image, vision, filename)})
        path = game / 'saves' / filename
        if path.exists():
            raise ProtocolError('Original private Save filename already exists')
        driver.key('Enter')
        observe('save-written', lambda image: PREFS.observe(driver, image, vision, {}))
        payload = path.read_bytes()

        PREFS.original.base.raw_key(driver, 'ctrl+q')
        observe('quit-default', lambda image: cold.quit_paint(driver, image, vision, 0))
        driver.key('ArrowDown')
        observe('quit-selected', lambda image: cold.quit_paint(driver, image, vision, 1))
        old_process = driver.process
        driver.key('Enter')
        exit_status = old_process.wait(timeout=20)
        driver.process = subprocess.Popen([str(driver.wine), str(game / 'terranx.exe')],
                                          cwd=game, env=driver.env, stdout=driver.log, stderr=driver.log)
        load = SETUP.sliding(driver, vision, folder, 'cold-title', 'LOAD GAME')
        committed, panel = PREFS.read_state(driver)
        if panel or committed != HIDDEN_NAMES:
            raise ProtocolError('Original cold title changed the committed map preference')
        trace.append({'id': 'cold-title', 'committed': committed, 'load_game': {'label': 'LOAD GAME', 'bounds': load}})
        SETUP.click(driver, load)
        observe('load-open', lambda image: {'load': load_view(image, vision, filename)}, False)
        driver.key('Enter')
        observe('load-summary', lambda image: {'summary': summary_view(image, vision)}, False)
        driver.key('Enter')
        settings(spec['after_load'])
        if (trace[-1]['committed'] != HIDDEN_NAMES or SMALL.device(driver) != desktop
                or path.read_bytes() != payload):
            raise ProtocolError('Original cold Load changed the saved file, map preference or physical display')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': PREFS.spatial.VIEWPORT_SPACE, 'size': list(SETUP.SIZE), 'desktop': desktop,
                          'world': world, 'save_filename': filename, 'quit_exit_status': exit_status, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Save and cold Load')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-save-restart-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(cold.__file__).read_bytes()
                    + PREFS.fingerprint().encode() + files.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
