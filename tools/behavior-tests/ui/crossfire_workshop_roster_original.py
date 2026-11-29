#!/usr/bin/env python3
"""Observe the original 800×600 Workshop roster arrows and vehicle presets."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_workshop_viewport_original as base
from ui import workshop_special_locations_original as dialog
from ui.save_load_locations_original import text


UI = Path(__file__).resolve().parent
CASES = UI / 'cases/crossfire-workshop-roster.json'
DOCUMENT = UI / 'crossfire-workshop-roster.md'
BASELINE = UI / 'observations/smacx-gog-2.0-crossfire-workshop-viewport.json'
COMPACT, PAINT = base.compact, base.PAINT


def fingerprint():
    digest = sha256(COMPACT.fingerprint().encode() + base.registry.fingerprint().encode() + dialog.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, BASELINE, Path(base.__file__), Path(base.layout.__file__),
                 Path(PAINT.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def presets_and_footer(reader):
    reader.panel('presets', 'Vehicle presets', (552, 396, 800, 600))
    reader.glyph('presets-title', 'VEHICLE PRESETS', (561, 409, 789, 428), PAINT.DARK_TEXT, 'presets', verify=True)
    for row, captions in enumerate(PAINT.PRESETS):
        for column, label in enumerate(captions):
            x, y = 561 + 115 * column, 429 + 23 * row
            identity = f'preset-{row}-{column}'
            active = {(104, 140, 196), (120, 164, 212)}
            highlighted = reader.image.getpixel((x + 5, y + 5)) in active
            palette = active if highlighted else PAINT.BUTTON
            reader.add(identity, 'button', label, (x, y, x + 114, y + 23), palette,
                       'painted-control', 'presets', highlighted=highlighted)
            reader.glyph(identity + '-label', label, (x + 4, y + 4, x + 110, y + 20),
                         (0, 0, 0), identity, verify=True)
    reader.panel('context', 'Workshop information pane', (2, 394, 246, 534))
    reader.panel('footer', 'Workshop status', (256, 396, 545, 519))
    reader.glyph('title', 'DESIGN WORKSHOP', (266, 413, 534, 448), PAINT.TEXT, 'footer', verify=True)
    reader.glyph('status', None, (267, 476, 535, 507), PAINT.TEXT, 'footer')


def roster(reader):
    image = reader.image
    reader.panel('roster', 'Design roster', (3, 530, 545, 596))
    for identity, label, box in (
        ('roster-left', 'Show earlier roster slots', (9, 541, 27, 587)),
        ('roster-right', 'Show later roster slots', (517, 541, 542, 587)),
    ):
        reader.add(identity, 'button', label, box, {PAINT.DARK_TEXT, PAINT.BLUE_ART}, 'painted-icon', 'roster')
    cells = []
    color = {PAINT.ROSTER_TEXT}
    for column in range(10):
        x = 26 + column * 49
        identity = f'roster-{column}'
        stats_box = (x + 2, 575, x + 48, 585)
        occupied = any(pixel in color for pixel in image.crop(stats_box).getdata())
        boxes = [(x + 2, 540, x + 48, 551)]
        if not occupied:
            boxes.append((x + 2, 551, x + 48, 562))
        lines = [COMPACT.text(image, reader.ocr, box, color)['label'] for box in boxes]
        label = ' '.join(lines)
        selected = image.getpixel((x + 32, 541)) in PAINT.HIGHLIGHT
        reader.add(identity, 'option', label, (x, 537, x + 49, 589), PAINT.FRAME,
                   'painted-frame', 'roster', selected=selected, occupied=occupied, column=column)
        for i, (line, box) in enumerate(zip(lines, boxes, strict=True)):
            reader.glyph(f'{identity}-name-{i}', line, box, PAINT.ROSTER_TEXT, identity)
        if occupied:
            reader.art(f'{identity}-icon', label, (x + 3, 550, x + 47, 577), identity)
            reader.glyph(f'{identity}-value', None, stats_box, PAINT.ROSTER_TEXT, identity)
        cells.append({'column': column, 'label': label, 'selected': selected, 'occupied': occupied})
    return cells


def draft_controls(reader, window, controls):
    geometry = base.geometry.geometry
    origin = window['client_bounds'][:2]
    captions = {identity: caption for identity, caption, _ in PAINT.ACTIONS}
    for identity, local in controls.items():
        client = geometry.translate_rect(local, *origin)
        if identity in geometry.CARDS:
            frame = geometry.card_frame(client)
            left, top, right, _ = client
            reader.add(identity, 'component-card', identity, tuple(frame), {base.geometry.CARD_BORDER}, 'painted-border')
            reader.add(f'{identity}-title', 'text', None, (left + 4, top + 1, right - 4, top + 27),
                       {PAINT.TEXT}, 'glyph-pixels', identity)
        else:
            reader.button(identity, captions[identity], tuple(client), None)
    reader.panel('preview', 'Draft preview', (236, 2, 562, 320))
    reader.add('preview-orbit', 'image', 'Preview orbit', (241, 5, 559, 318), PAINT.PREVIEW_ORBIT,
               'painted-indicator', 'preview')
    scope = (295, 27, 510, 58)
    label = text(reader.image, scope, PAINT.TEXT, reader.ocr)
    quote = base.STOCK.read_quote(base.layout.BodyFrame(reader.image), reader.ocr)
    reader.glyph('draft-name', label, scope, PAINT.TEXT, 'preview')
    reader.glyph('draft-quote', f'COST: {quote}', (345, 54, 468, 76), PAINT.TEXT, 'preview')
    status = (315, 74, 491, 90)
    visible = PAINT.TEXT in set(reader.image.crop(status).getdata())
    if visible:
        reader.glyph('prototype-status', None, status, PAINT.TEXT, 'preview')
    reader.glyph('preview-stats', None, (363, 251, 447, 276), PAINT.TEXT, 'preview')
    return {'preview_name': label, 'cost_minerals': quote, 'prototype_status_visible': visible}


def transport_warning(reader):
    frame = dialog.dialog_outline(reader.image, (139, 201, 661, 401))
    reader.elements.append(PAINT.paint.element('warning', 'dialog', 'Transport prerequisite', frame, 'painted-outline'))
    reader.add('warning-heading', 'panel', 'Dialog heading', (147, 207, 653, 232),
               {dialog.OUTLINE}, 'painted-frame', 'warning')
    reader.glyph('warning-title', 'CHIEF ENGINEER', (325, 212, 476, 230), dialog.BLUE, 'warning-heading', verify=True)
    reader.add('warning-illustration', 'image', 'Chief Engineer illustration', (149, 233, 354, 362),
               {(30, 53, 30)}, 'painted-frame', 'warning')
    reader.add('warning-message', 'panel', 'Prerequisite message', (353, 237, 652, 278),
               {base.geometry.CARD_BORDER}, 'painted-frame', 'warning')
    for identity, label, scope in (
        ('warning-message-line-1', 'WE CANNOT DESIGN THAT KIND OF UNIT WITH OUR', (353, 237, 652, 256)),
        ('warning-message-line-2', 'CURRENT TECHNOLOGY.', (353, 256, 652, 275)),
    ):
        reader.glyph(identity, label, scope, dialog.BLUE, 'warning-message', verify=True)
    reader.button('warning-ok', 'OK', (152, 369, 647, 389), 'warning', verify=True)


def context(reader, name):
    reader.glyph('context-name', name, (118, 407, 235, 426), PAINT.DARK_TEXT, 'context', verify=True)
    reader.art('context-unit-icon', name, (26, 419, 120, 509), 'context')
    ink = PAINT.hud.GREEN_TEXT
    reader.glyph('context-stats', None, (130, 424, 229, 440), ink, 'context')
    if name == 'FORMERS':
        reader.glyph('context-active', None, (132, 439, 228, 453), ink, 'context')
        reader.glyph('context-in-production', None, (132, 453, 228, 467), ink, 'context')


def checkpoint(driver, vision, image, step, baseline):
    phase, view = step['id'], step['view']
    state = base.STOCK.live_state(driver)
    if state['world'] != baseline['world'] or state['prototypes'] != baseline['prototypes']:
        raise ProtocolError(f'Original roster action changed a saved prototype or world field at {phase}')
    opened = view != 'map'
    modal = 2 if view == 'warning' else int(opened)
    if (state['workshop_open'], state['modal_state']) != (opened, modal):
        raise COMPACT.VisionError(f'Waiting for original compact Workshop view at {phase}')
    tree = base.registry.read_tree(driver)
    if tree[0]['subtree_visible'] != opened:
        raise COMPACT.VisionError('Waiting for the original registered Workshop visibility')
    for node in tree:
        node['native_client_bounds'] = node.pop('viewport_bounds')
    if not opened:
        paint = base.layout.read_map(image, vision, 2101)
        return {'draft': state['draft'], 'modal_state': modal, 'registration': tree,
                'native_window': None, 'native_controls': {}, 'paint': paint}
    window, controls = base.geometry.native_bounds(driver)
    native_window = {'native_client_bounds': window['client_bounds'], 'local_surface': window['local_surface']}
    native_controls = {name: {'local_bounds': shape, 'native_client_bounds': base.geometry.geometry.translate_rect(
        shape, *window['client_bounds'][:2])} for name, shape in controls.items()}
    slot = 1 if view in ('formers', 'garrison', 'warning') else 64
    weapon = 18 if view in ('formers', 'warning') else 0
    draft = {'slot': slot, 'chassis_id': 0, 'weapon_id': weapon, 'armor_id': 0, 'reactor_id': 1,
             'ability_flags': 0, 'custom_name': ''}
    if state['draft'] != draft:
        raise COMPACT.VisionError(f'Waiting for the original compact native draft at {phase}')

    reader = PAINT.Painter(image, vision)
    paint = {}
    if view == 'tour':
        base.layout.read_footer(reader, True)
        base.layout.read_workshop_tour(reader)
        # This route verifies the static tour controls. Its moving pointer has
        # different painted bounds across independent openings.
        reader.elements = [item for item in reader.elements if item['id'] != 'tour-leader']
        paint['preview'] = draft_controls(reader, window, controls)
    else:
        presets_and_footer(reader)
        cells = roster(reader)
        if (cells[0]['label'], [row['column'] for row in cells if row['selected']]) != (
                step['first_cell'], [step['selected_column']]):
            raise COMPACT.VisionError(f'Waiting for the actual compact roster scroll or selection at {phase}')
        paint['roster'] = cells
        if view == 'warning':
            transport_warning(reader)
            context(reader, 'FORMERS')
        else:
            preview = draft_controls(reader, window, controls)
            if (preview['preview_name'], preview['cost_minerals']) != (('FORMERS', 16) if weapon else ('SCOUT INFANTRY', 8)):
                raise COMPACT.VisionError(f'Waiting for the actual original template quote at {phase}')
            paint['preview'] = preview
            if slot == 1:
                context(reader, preview['preview_name'])
    paint['elements'] = reader.elements
    return {'draft': state['draft'], 'modal_state': modal, 'registration': tree, 'native_window': native_window,
            'native_controls': native_controls, 'paint': paint}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(COMPACT.SIZE):
        raise ProtocolError('Original roster experiment requires the explicit physical 800×600 display')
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
        record = read_json(BASELINE)['observations'][0]['output']
        if (baseline['world'], baseline['prototypes']) != (record['world'], record['prototypes']):
            raise ProtocolError('Original roster experiment requires the recorded compact Workshop opening')
        trace = []
        for step in spec['steps']:
            if 'action' in step:
                PAINT.action(driver, step['action'])
                time.sleep(.7)
            phase = step['id']
            current = COMPACT.settle(driver, vision, folder / f'{phase}.png',
                                     lambda image: checkpoint(driver, vision, image, step, baseline))
            trace.append({'id': phase, **current})
        if COMPACT.small.device(driver) != desktop:
            raise ProtocolError('Original roster experiment changed its physical display')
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
        raise ProtocolError('Expected the declared original compact Workshop roster route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-workshop-roster-', dir=args.artifacts))
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != fingerprint():
        raise ProtocolError('Original compact Workshop roster sources changed during capture')
    metadata['adapter_sha256'] = initial
    (folder / 'completed-case.json').write_text(
        json.dumps({'case': case, 'reference': metadata, 'output': output}, indent=2) + '\n')
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
