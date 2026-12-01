#!/usr/bin/env python3
"""Measure five original compact Workshop component views and their modal lifecycle."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_workshop_viewport_original as base
from ui import workshop_component_locations_original as component
from ui import workshop_special_locations_original as special


CASES = Path(__file__).with_name('cases') / 'crossfire-workshop-components.json'
COMPACT = base.compact
PAINT = base.PAINT
GRIDS = {
    'chassis': (9, 'INFANTRY', 'LAND 1'),
    'shielding': (14, 'NO ARMOR', 'SHIELDING 1'),
    'reactor': (4, 'FISSION PLANT', 'POWER 1'),
}


def component_grid(reader, view):
    count, name, statistic = GRIDS[view]
    image = reader.image
    reader.panel('picker', f'{view.title()} picker', (126, 0, 673, 334))
    cells = list(component.cell_frames(image.load(), (127, 0, 672, 334)))
    if len(cells) != count:
        raise COMPACT.VisionError(f'Original compact {view} cell count differs')
    for row, col, bounds in cells:
        left, top, right, bottom = bounds
        identity = f'{view}-{row}-{col}'
        ink = (left + 3, top + 2, right - 3, top + 20)
        selected = image.getpixel((left + 1, top)) == PAINT.spatial.FRAME_GREEN
        if selected != (row == col == 0):
            raise COMPACT.VisionError(f'Original compact {view} highlight differs')
        reader.panel(identity, name if selected else None, tuple(bounds), 'picker',
                     row=row, column=col, selected=selected)
        if selected:
            caption = COMPACT.text(image, reader.ocr, ink, {PAINT.LIGHT})
            if caption['label'].replace('FISSIGN', 'FISSION') != name:
                raise COMPACT.VisionError(f'Original compact {view} selected caption differs')
            reader.glyph(f'{identity}-label', name, ink, PAINT.LIGHT, identity)
            reader.glyph(f'{identity}-statistic', statistic, (left + 2, bottom - 16, right - 2, bottom - 2),
                         PAINT.TEXT, identity)
            if view != 'shielding':
                reader.art(f'{identity}-art', name, (left + 3, top + 20, right - 3, bottom - 18), identity)
        else:
            reader.add(f'{identity}-silhouette', 'image', None,
                       (left + 3, top + 20, right - 3, bottom - 18), {component.SILHOUETTE},
                       'painted-icon', identity)


def ability_dialog(reader, warning):
    if warning:
        scope, panel, heading = (139, 201, 661, 401), (147, 207, 653, 232), (325, 213, 476, 228)
        title = 'CHIEF ENGINEER'
    else:
        scope, panel, heading = (186, 251, 614, 350), (194, 257, 606, 282), (304, 263, 489, 277)
        title = 'SELECT SPECIAL ABILITY'
    image = reader.image
    frame = special.dialog_outline(image, scope)
    reader.elements.append(PAINT.paint.element('dialog', 'dialog', title, frame, 'painted-outline'))
    reader.add('caption-panel', 'panel', 'Dialog heading', panel, {special.OUTLINE}, 'painted-frame', 'dialog')
    reader.glyph('dialog-title', title, heading, special.BLUE, 'caption-panel', verify=True)
    if warning:
        reader.add('portrait', 'image', 'Chief Engineer illustration', (149, 233, 354, 362),
                   {(30, 53, 30)}, 'painted-frame', 'dialog')
        reader.add('prerequisite', 'panel', 'Prerequisite', (353, 237, 652, 278),
                   {base.geometry.CARD_BORDER}, 'painted-frame', 'dialog')
        for identity, text, bounds in (
            ('prerequisite-line-1', 'WE CANNOT DESIGN UNITS WITH TWO SPECIAL ABILITIES', (354, 239, 636, 256)),
            ('prerequisite-line-2', 'UNTIL WE HAVE RESEARCHED NEURAL GRAFTING.', (354, 256, 605, 274)),
        ):
            reader.glyph(identity, text, bounds, special.BLUE, 'prerequisite')
        reader.button('dialog-ok', 'OK', (152, 369, 647, 389), 'dialog', verify=True)
    else:
        reader.add('choice', 'option', 'No Special Ability', (197, 288, 601, 311),
                   {special.OUTLINE}, 'painted-frame', 'dialog', selected=True)
        reader.add('choice-fill', 'selection-highlight', 'No Special Ability', (197, 290, 601, 310),
                   {(104, 140, 196), (120, 164, 212)}, 'painted-selection', 'choice', selected=True)
        reader.glyph('choice-label', 'NO SPECIAL ABILITY', (203, 293, 388, 309), special.BLACK, 'choice', verify=True)
        reader.button('dialog-ok', 'OK', (199, 319, 398, 339), 'dialog', verify=True)
        reader.button('dialog-cancel', 'CANCEL', (401, 319, 600, 339), 'dialog', verify=True)


def paint_component(image, vision, view):
    reader = PAINT.Painter(image, vision)
    base.layout.read_footer(reader, False)
    for element in reader.elements:
        if element['role'] in ('option', 'image') and element['id'].startswith('roster-'):
            element['label'] = None
    if view in GRIDS:
        component_grid(reader, view)
    else:
        ability_dialog(reader, view == 'ability-2')
    return {'elements': reader.elements}


def observe(driver, vision, image, step, baseline, draft):
    view = step['view']
    if view in base.MODALS:
        return base.checkpoint(driver, vision, image, step, baseline)
    state = base.STOCK.live_state(driver)
    if state['world'] != baseline['world'] or state['prototypes'] != baseline['prototypes']:
        raise ProtocolError('Original compact component view changed the saved prototypes or world')
    if not state['workshop_open'] or state['modal_state'] != 2 or state['draft'] != draft:
        raise COMPACT.VisionError('Waiting for the original compact component picker or warning')
    tree = base.registry.read_tree(driver)
    for node in tree:
        node['native_client_bounds'] = node.pop('viewport_bounds')
    return {'draft': state['draft'], 'modal_state': state['modal_state'], 'registration': tree,
            'paint': paint_component(image, vision, view)}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(COMPACT.SIZE):
        raise ProtocolError('Expected the original compact Workshop component route')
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
            raise ProtocolError('Original compact components require the accepted opening world')
        trace = []
        draft = None
        for step in spec['steps']:
            if 'action' in step:
                PAINT.action(driver, step['action'])
            identity = step['id']
            state = COMPACT.settle(driver, vision, folder / f'{identity}.png',
                                   lambda image: observe(driver, vision, image, step, baseline, draft))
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
        raise ProtocolError('Expected the original compact Workshop component route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-workshop-components-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(base.__file__).read_bytes()
                    + COMPACT.fingerprint().encode() + special.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
