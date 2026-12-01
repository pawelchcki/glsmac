#!/usr/bin/env python3
"""Measure the original compact Workshop rename editor and draft rollback."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_workshop_viewport_original as base
from ui import workshop_special_locations_original as dialog


CASES = Path(__file__).with_name('cases') / 'crossfire-workshop-rename.json'
COMPACT = base.compact
PAINT = base.PAINT
FIELD_SELECTION = (100, 81, 63)


def editor_paint(image, vision, typed, name):
    reader = PAINT.Painter(image, vision)
    frame = dialog.dialog_outline(image, (166, 248, 634, 354))
    reader.elements.append(PAINT.paint.element('editor', 'dialog', 'Unit name', frame, 'painted-outline'))
    reader.add('heading', 'panel', 'Name prompt', (174, 254, 627, 279), {dialog.OUTLINE}, 'painted-frame', 'editor')
    reader.glyph('heading-label', 'WHAT SHALL WE CALL THIS UNIT TYPE?', (249, 258, 546, 276),
                 dialog.BLUE, 'heading', verify=True)
    reader.add('field', 'field', 'Name', (177, 285, 621, 316), {dialog.OUTLINE}, 'painted-frame', 'editor', focused=True)
    reader.glyph('name-label', 'NAME:', (182, 291, 222, 308), PAINT.TEXT, 'field', verify=True)
    if typed:
        if FIELD_SELECTION in set(image.crop((223, 288, 618, 312)).getdata()):
            raise COMPACT.VisionError('Waiting for the typed original name to replace its highlight')
        columns = [x for x in range(223, 618)
                   if all(image.getpixel((x, y)) == PAINT.TEXT for y in range(290, 307))]
        if len(columns) != 1:
            raise COMPACT.VisionError('Waiting for the original name insertion caret')
        x = columns[0]
        reader.glyph('name-text', name.upper(), (226, 291, x, 307), PAINT.TEXT, 'field', verify=True)
        reader.add('name-caret', 'caret', 'Name insertion caret', (x, 287, x + 1, 312), {PAINT.TEXT},
                   'painted-caret', 'field', focused=True)
    else:
        reader.add('name-selection', 'selection', 'Selected default name', (223, 288, 618, 311),
                   {FIELD_SELECTION}, 'painted-selection', 'field', selected=True)
        left, top, right, bottom = reader.elements[-1]['bounds']
        reader.glyph('default-name', 'SCOUT INFANTRY', (left + 1, top + 1, right - 1, bottom - 1),
                     dialog.BLACK, 'name-selection', verify=True)
    reader.button('editor-ok', 'OK', (179, 323, 397, 343), 'editor', verify=True)
    reader.button('editor-cancel', 'CANCEL', (401, 323, 619, 343), 'editor', verify=True)
    return {'elements': reader.elements}


def observe(driver, vision, image, step, baseline, name, original_draft):
    view = step['view']
    if view in base.MODALS:
        return base.checkpoint(driver, vision, image, step, baseline)
    state = base.STOCK.live_state(driver)
    editor_open = view in ('selected', 'edited')
    if state['world'] != baseline['world'] or state['prototypes'] != baseline['prototypes']:
        raise ProtocolError('Original name draft changed the world or installed prototypes')
    wanted = original_draft if editor_open else dict(original_draft, custom_name=name)
    if (state['workshop_open'], state['modal_state'], state['draft']) != (True, 2 if editor_open else 1, wanted):
        raise COMPACT.VisionError('Waiting for the original name modal or committed draft')
    if editor_open:
        paint = editor_paint(image, vision, view == 'edited', name)
    else:
        reader = PAINT.Painter(image, vision)
        reader.glyph('draft-name', name.upper(), (304, 27, 503, 57), PAINT.TEXT, None, verify=True)
        cost = base.STOCK.read_quote(base.layout.BodyFrame(image), vision)
        if cost != 8:
            raise COMPACT.VisionError('Original renamed draft changed its observed quote')
        reader.glyph('draft-quote', f'COST: {cost}', (345, 54, 468, 76), PAINT.TEXT, None)
        paint = {'elements': reader.elements, 'preview': {'preview_name': name.upper(), 'cost_minerals': cost}}
    return {'modal_state': state['modal_state'], 'draft': state['draft'], 'paint': paint}


def capture(args, case, folder, reader=observe):
    spec = case['input']
    if spec['viewport'] != list(COMPACT.SIZE):
        raise ProtocolError('Expected the original compact Workshop rename route')
    with ExitStack() as cleanup:
        vision = COMPACT.MenuVision()
        cleanup.callback(vision.close)
        driver = COMPACT.small.start_small(args, folder)
        cleanup.callback(driver.close)
        desktop = COMPACT.small.device(driver)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = COMPACT.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        COMPACT.small.launch_original(driver, spec['video_mode'])
        COMPACT.start_world(driver, vision, folder, spec['seed'])
        baseline = base.STOCK.live_state(driver)
        if baseline['world'] != COMPACT.baselines()[0]:
            raise ProtocolError('Original rename scene requires the accepted opening world')
        trace = []
        draft = None
        for step in spec['steps']:
            action = step.get('action')
            if action == 'type-name':
                subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '65', spec['name']],
                               env=driver.env, check=True, timeout=12)
            elif action:
                PAINT.action(driver, action)
            identity = step['id']
            state = COMPACT.settle(driver, vision, folder / f'{identity}.png',
                                   lambda image: reader(driver, vision, image, step, baseline, spec['name'], draft))
            if identity == 'workshop':
                draft = state['draft']
            trace.append({'id': identity, **state})
        if COMPACT.small.device(driver) != desktop:
            raise ProtocolError('Original Workshop physical display changed')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': PAINT.spatial.VIEWPORT_SPACE, 'size': list(COMPACT.SIZE), 'desktop': desktop,
                          'world': baseline['world'], 'prototypes': baseline['prototypes'], 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Workshop rename route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-workshop-rename-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(base.__file__).read_bytes()
                    + COMPACT.fingerprint().encode() + dialog.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
