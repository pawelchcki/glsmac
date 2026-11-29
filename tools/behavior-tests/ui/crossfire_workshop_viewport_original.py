#!/usr/bin/env python3
"""Measure original Alien Crossfire Workshop and Weapon picker geometry at 800×600."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_workshop_viewport_original as layout
from ui import crossfire_datalinks_viewport_original as compact
from ui import workshop_geometry_original as geometry
from ui import workshop_widget_tree_original as registry


CASES = Path(__file__).with_name('cases') / 'crossfire-workshop-viewport.json'
PAINT = layout.workshop
STOCK = geometry.stock
PICKER_LABELS = {(0, 0): ('HAND WEAPONS',),
                 (3, 2): ('COLONY MODULE',),
                 (3, 3): ('TERRAFORMING', 'UNIT')}
MODALS = {'map': 0, 'tour': 1, 'workshop': 1, 'colony': 1, 'weapon-picker': 2}


def draft_controls(reader, window, controls, view):
    origin = window['client_bounds'][:2]
    client = {role: geometry.geometry.translate_rect(bounds, *origin) for role, bounds in controls.items()}
    captions = {role: caption for role, caption, _ in PAINT.ACTIONS}
    for role, bounds in client.items():
        if role in geometry.geometry.CARDS:
            frame = geometry.geometry.card_frame(bounds)
            reader.add(role, 'component-card', role, tuple(frame), {geometry.CARD_BORDER}, 'painted-border')
            left, top, right, _ = bounds
            reader.add(f'{role}-title', 'text', None, (left + 4, top + 1, right - 4, top + 27),
                       {PAINT.TEXT}, 'glyph-pixels', role)
        else:
            reader.button(role, captions[role], tuple(bounds), None)
    reader.panel('preview', 'Draft preview', (236, 2, 562, 320))
    reader.add('preview-orbit', 'image', 'Preview orbit', (241, 5, 559, 318),
               PAINT.PREVIEW_ORBIT, 'painted-indicator', 'preview')
    name = 'COLONY POD' if view == 'colony' else 'SCOUT INFANTRY'
    reader.glyph('draft-name', name, (304, 27, 503, 57), PAINT.TEXT, 'preview', verify=True)
    cost = STOCK.read_quote(layout.BodyFrame(reader.image), reader.ocr)
    if cost != (24 if view == 'colony' else 8):
        raise compact.VisionError('Original compact Workshop cost differs from the recorded route')
    reader.glyph('draft-quote', f'COST: {cost}', (345, 54, 468, 76), PAINT.TEXT, 'preview')
    reader.glyph('prototype-status', None, (315, 74, 491, 90), PAINT.TEXT, 'preview')
    reader.glyph('preview-stats', None, (363, 251, 447, 276), PAINT.TEXT, 'preview')
    return {'preview_name': name, 'cost_minerals': cost}


def picker_cells(reader, selected):
    seen = []
    for row in range(4):
        for column in range(5):
            x, y = 130 + 108 * column, 4 + 94 * row
            box = (x, y, x + 107, min(y + 92, 333))
            key = (row, column)
            identity = f'weapon-{row}-{column}'
            captions = PICKER_LABELS.get(key, ())
            highlighted = reader.image.getpixel((x + 9, y + 16)) in PAINT.HIGHLIGHT
            if highlighted:
                seen.append(key)
            reader.panel(identity, ' '.join(captions) or None, box, selected=highlighted,
                         row=row, column=column, clipped=y + 92 > 333)
            title = reader.image.crop((x + 4, y + 2, x + 103, y + 28))
            if (PAINT.LIGHT in set(title.getdata())) != bool(captions):
                raise compact.VisionError(f'Original compact Weapon picker label occupancy differs at {key}')
            for index, label in enumerate(captions):
                top = y + 2 + 11 * index
                reader.glyph(f'{identity}-label-{index}', label, (x + 4, top, x + 103, top + 11),
                             PAINT.LIGHT, identity)
    if seen != [selected]:
        raise compact.VisionError(f'Original compact Weapon picker highlight differs: {seen}')


def read_paint(image, vision, view, phase, window, controls):
    if view == 'map':
        return layout.read_map(image, vision, 2101)
    reader = PAINT.Painter(image, vision)
    layout.read_footer(reader, view == 'tour')
    for element in reader.elements:
        if element['role'] in ('option', 'image') and element['id'].startswith('roster-'):
            element['label'] = None
    if view == 'tour':
        layout.read_workshop_tour(reader)
    if view == 'weapon-picker':
        picker_cells(reader, (3, 2) if phase == 'colony-hover' else (0, 0))
        return {'elements': reader.elements}
    preview = draft_controls(reader, window, controls, view)
    return {'elements': reader.elements, 'preview': preview}


def checkpoint(driver, vision, image, step, baseline):
    view, phase = step['view'], step['id']
    current = STOCK.live_state(driver)
    if current['world'] != baseline['world'] or current['prototypes'] != baseline['prototypes']:
        raise ProtocolError(f'Original world or saved prototypes changed at {phase}')
    opened = view != 'map'
    if (current['workshop_open'], current['modal_state']) != (opened, MODALS[view]):
        raise compact.VisionError('Waiting for original compact Workshop modal')
    tree = registry.read_tree(driver)
    if tree[0]['subtree_visible'] != opened:
        raise compact.VisionError('Waiting for original compact Workshop registration')
    for node in tree:
        node['native_client_bounds'] = node.pop('viewport_bounds')
    window, controls = geometry.native_bounds(driver) if opened else (None, {})
    if opened:
        draft = current['draft']
        wanted = 17 if view == 'colony' else 0
        if (draft['slot'], draft['chassis_id'], draft['weapon_id'], draft['armor_id'], draft['reactor_id'],
                draft['ability_flags'], draft['custom_name']) != (64, 0, wanted, 0, 1, 0, ''):
            raise compact.VisionError(f'Original compact Workshop draft differs at {phase}')
        native_window = {'native_client_bounds': window['client_bounds'], 'local_surface': window['local_surface']}
        native_controls = {
            name: {'local_bounds': bounds, 'native_client_bounds':
                   geometry.geometry.translate_rect(bounds, *window['client_bounds'][:2])}
            for name, bounds in controls.items()
        }
    else:
        native_window, native_controls = None, {}
    return {'modal_state': current['modal_state'], 'draft': current['draft'], 'registration': tree,
            'native_window': native_window, 'native_controls': native_controls,
            'paint': read_paint(image, vision, view, phase, window, controls)}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(compact.SIZE):
        raise ProtocolError('Expected the original 800×600 Workshop scenario')
    with ExitStack() as cleanup:
        vision = compact.MenuVision()
        cleanup.callback(vision.close)
        driver = compact.small.start_small(args, folder)
        cleanup.callback(driver.close)
        desktop = compact.small.device(driver)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = compact.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        compact.small.launch_original(driver, spec['video_mode'])
        compact.start_world(driver, vision, folder, spec['seed'])
        baseline = STOCK.live_state(driver)
        if baseline['world'] != compact.baselines()[0]:
            raise ProtocolError('Original compact Workshop differs from its pinned opening world')
        trace = []
        for step in spec['steps']:
            if 'action' in step:
                PAINT.action(driver, step['action'])
            identity = step['id']
            state = compact.settle(driver, vision, folder / f'{identity}.png',
                                   lambda image: checkpoint(driver, vision, image, step, baseline))
            trace.append({'id': identity, **state})
        if compact.small.device(driver) != desktop:
            raise ProtocolError('Original Workshop physical display changed')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': PAINT.spatial.VIEWPORT_SPACE, 'size': list(compact.SIZE), 'desktop': desktop,
                          'world': baseline['world'], 'prototypes': baseline['prototypes'], 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Workshop route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-workshop-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(layout.__file__).read_bytes()
                    + compact.fingerprint().encode() + registry.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
