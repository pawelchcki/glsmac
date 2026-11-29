#!/usr/bin/env python3
"""Measure the original compact city rename editor and its native outcome."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_city_viewport_original as city
from ui import crossfire_game_map_preferences_original as prefs
from ui import crossfire_workshop_rename_original as name_editor


CASES = Path(__file__).with_name('cases') / 'crossfire-city-rename.json'
SETUP, SMALL = city.setup, city.small
PAINT, DIALOG = name_editor.PAINT, name_editor.dialog


def native_name(driver, owner):
    memory = city.queue.QueueMemory(driver)
    try:
        home = memory.address(city.actors.BASES_ADDRESS + owner['runtime_id'] * city.actors.BASE_RECORD_BYTES)
        return memory.text(home + city.actors.BASE_NAME_OFFSET), memory.image_word(0x009B7AE4)
    finally:
        memory.close()


def editor(image, vision, typed, spec):
    reader = PAINT.Painter(image, vision)
    frame = DIALOG.dialog_outline(image, (166, 239, 634, 362))
    reader.elements.append(PAINT.paint.element('name-dialog', 'dialog', 'Chief Librarian', frame, 'painted-outline'))
    reader.glyph('title', 'CHIEF LIBRARIAN', (328, 250, 470, 268), DIALOG.BLUE, 'name-dialog', verify=True)
    prompt = SETUP.text(image, vision, (177, 277, 503, 296), SETUP.BLUE)
    if not prompt['label'].startswith('WHAT SHALL WE RENAME'):
        raise SETUP.VisionError('Original compact city rename question has not settled')
    reader.glyph('question', f"WHAT SHALL WE RENAME {spec['original_name'].upper()}?",
                 (177, 277, 502, 296), DIALOG.BLUE, 'name-dialog')
    reader.add('field', 'field', 'Name', (176, 295, 624, 328), {DIALOG.OUTLINE, (35, 59, 34)}, 'painted-frame',
               'name-dialog', focused=True)
    reader.glyph('caption', 'NAME:', (182, 302, 222, 319), PAINT.TEXT, 'field', verify=True)
    if typed:
        selection_box = (223, 298, 618, 323)
        if name_editor.FIELD_SELECTION in set(image.crop(selection_box).getdata()):
            raise SETUP.VisionError('Original city name draft has not replaced the selection')
        columns = [x for x in range(223, 618)
                   if all(image.getpixel((x, y)) == PAINT.TEXT for y in range(302, 319))]
        if len(columns) != 1:
            raise SETUP.VisionError('Waiting for the original city name insertion caret')
        x = columns[0]
        reader.glyph('typed-name', spec['typed_name'].upper(), (226, 303, x, 320), PAINT.TEXT, 'field', verify=True)
        reader.add('caret', 'caret', 'City name insertion caret', (x, 299, x + 1, 324), {PAINT.TEXT},
                   'painted-caret', 'field', focused=True)
    else:
        reader.add('selection', 'selection', 'Selected old city name', (223, 299, 618, 323),
                   {name_editor.FIELD_SELECTION}, 'painted-selection', 'field', selected=True)
        left, top, right, bottom = reader.elements[-1]['bounds']
        reader.glyph('original-name', spec['original_name'].upper(), (left + 1, top + 1, right - 1, bottom - 1),
                     DIALOG.BLACK, 'selection', verify=True)
    buttons = {
        'ok': SETUP.button(image, vision, (178, 330, 398, 353)),
        'cancel': SETUP.button(image, vision, (400, 330, 620, 353)),
    }
    if [item['label'] for item in buttons.values()] != ['OK', 'CANCEL']:
        raise SETUP.VisionError('Original compact city Rename buttons have not settled')
    return {'elements': reader.elements, 'controls': buttons}


def observe(driver, image, vision, step, world, owner, spec):
    view = step['view']
    name, modal = native_name(driver, owner)
    expected = spec['original_name'] if step['name'] == 'original' else spec['typed_name']
    if name != expected:
        raise SETUP.VisionError(f'Original city name at {step["id"]} has not settled')
    if view in ('editor', 'editor-typed'):
        return {'view': view, 'name': name, 'native_modal': modal,
                'paint': editor(image, vision, view == 'editor-typed', spec)}
    if view == 'map':
        native = city.native_window(driver, world, view)
        paint = {
            'controls': SETUP.read_map(image, vision),
            'base_label': SETUP.text(image, vision, prefs.MAP_LABELS[0][1], prefs.MAP_LABEL_COLOR, name.upper()),
            'production_label': SETUP.text(image, vision, prefs.MAP_LABELS[1][1], prefs.MAP_LABEL_COLOR,
                                           prefs.MAP_LABELS[1][2]),
        }
        return {'view': view, 'name': name, 'native_modal': modal, 'native': native, 'paint': paint}
    city_step = dict(step, tab='resource')
    return {'name': name, 'native_modal': modal, **city.observe(driver, image, vision, city_step, world)}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(SETUP.SIZE):
        raise ProtocolError('Expected original compact city rename')
    with ExitStack() as cleanup:
        audio = cleanup.enter_context(prefs.sink.private_sink(folder))
        driver = SMALL.start_small(args, folder)
        cleanup.callback(driver.close)
        driver.env['PULSE_SERVER'] = audio['PULSE_SERVER']
        driver.env['PULSE_SINK'] = prefs.sink.SINK
        vision = prefs.MenuVision()
        cleanup.callback(vision.close)
        desktop = SMALL.device(driver)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = city.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        SMALL.launch_original(driver, spec['video_mode'])
        SETUP.start_world(driver, vision, folder, spec['seed'])
        world = city.original.native(driver)
        if world != SETUP.baselines()[0]:
            raise ProtocolError('Original city rename requires the accepted opening world')
        owner, = (base for base in world['bases'] if base['owner'] == 1)
        trace = []
        for step in spec['steps']:
            if step.get('type_name'):
                subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '65', '--', spec['typed_name']],
                               env=driver.env, check=True, timeout=12)
            elif 'key' in step or 'control' in step:
                city.perform(driver, step, trace[-1])
            identity = step['id']
            result = SETUP.settle(driver, vision, folder / f'{identity}.png',
                                  lambda image: observe(driver, image, vision, step, world, owner, spec))
            if city.original.native(driver) != world:
                raise ProtocolError(f'Original city rename changed other native world fields at {identity}')
            trace.append({'id': identity, **result})
        if SMALL.device(driver) != desktop:
            raise ProtocolError('Original city rename display changed')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': prefs.spatial.VIEWPORT_SPACE, 'size': list(SETUP.SIZE), 'desktop': desktop,
                          'world': world, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact city rename route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-city-rename-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(name_editor.__file__).read_bytes()
                    + city.fingerprint().encode() + prefs.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
