#!/usr/bin/env python3
"""Record the original lower HUD child registry and its map-display transition."""

import argparse
from contextlib import ExitStack
import hashlib
from itertools import groupby
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import original
from ui import lower_hud_widget_tree_contract as contract, map_hud_locations_original as hud
from ui import native_widget_tree as native, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/lower-hud-widget-tree.json'
CONTRACT = DIRECTORY / 'lower-hud-widget-tree.md'
HUD_ROOT = 0x007AE820
HUD_CLASS = 0x0066C598
WORLD_MAP = 0x008E9F60
WORLD_MAP_CLASS = 0x0066DF30
DETAIL_MAP_CLASS = 0x0066A57C
FLAT_BUTTON_CLASS = 0x00669754
FLAT_BUTTONS_OFFSET = 0xE00
FLAT_BUTTON_SIZE = 0xB4C
NAMED_BUTTONS = {0: 'message-control', 1: 'information-control', 3: 'menu', 4: 'commlink',
                 6: 'world-map-control', 7: 'detail-map-control'}
MAP_PALETTE = {(92, 124, 188), (120, 164, 212), (53, 61, 115), (17, 50, 79)}


def fingerprint():
    digest = hashlib.sha256(hud.fingerprint().encode())
    for path in (Path(__file__), Path(native.__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_tree(driver, identities):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(HUD_ROOT)
        world_map = memory.address(WORLD_MAP)
        if memory.word(root + native.WIN_PARENT) or memory.word(root) != memory.address(HUD_CLASS):
            raise ProtocolError('Original lower HUD root has an unexpected native owner or class')
        if (memory.word(world_map + native.WIN_PARENT) != root
                or memory.word(world_map) != memory.address(WORLD_MAP_CLASS)):
            raise ProtocolError('Original World Map has an unexpected lower HUD owner or class')
        button_class = memory.address(FLAT_BUTTON_CLASS)
        detail_class = memory.address(DETAIL_MAP_CLASS)
        roles = {root: (contract.ROOT, 'main-interface'), world_map: ('world-map', 'world-window')}
        for index, name in NAMED_BUTTONS.items():
            address = root + FLAT_BUTTONS_OFFSET + index * FLAT_BUTTON_SIZE
            if memory.word(address) != button_class:
                raise ProtocolError('Original lower HUD named FlatButton class differs')
            roles[address] = (name, 'flat-button')

        def identify(address, parent, index):
            if address not in identities:
                role = roles.get(address)
                if role is None:
                    type_pointer = memory.word(address)
                    if parent == contract.ROOT and type_pointer == detail_class:
                        role = ('detail-map', 'detail-map-window')
                    else:
                        kind = 'flat-button' if type_pointer == button_class else 'native-win'
                        role = (f'{parent}/child-{index}', kind)
                identities[address] = role
            return identities[address]

        return native.collect(memory, root, identify)
    finally:
        memory.close()


def world_frame(image):
    pixels = image.load()
    white = (255, 255, 255)
    # Find the first long top stroke, then follow its left stroke to the foot.
    # The map-button tooltip can cover the lower right of the visible frame.
    for top in range(676, 704):
        for present, run in groupby(range(820, 973), lambda x: pixels[x, top] == white):
            if not present:
                continue
            xs = list(run)
            if len(xs) < 100:
                continue
            left, right = xs[0], xs[-1] + 1
            bottom = top + 1
            while bottom < 718 and pixels[left, bottom] == white:
                bottom += 1
            if bottom - top >= 25:
                return [left, top, right, bottom]
    raise VisionError('Original World Map frame strokes are not visible')


def paint(frame, vision, surface):
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise VisionError('Original lower HUD screenshot is outside the declared viewport')
        image = png.convert('RGB')
    controls = {
        'menu': hud.button_face(image, (0, 521, 130, 555), (20, 539), hud.HUD_BUTTON),
        'commlink': hud.button_face(image, (892, 521, 1024, 557), (920, 539), hud.HUD_BUTTON),
        'message-control': hud.bounds(image, (730, 583, 757, 609), spatial.CONTROL_FILL),
        'information-control': hud.bounds(image, (730, 651, 757, 676), spatial.CONTROL_FILL),
        'world-map-control': hud.bounds(image, (900, 722, 959, 761), MAP_PALETTE),
        'detail-map-control': hud.bounds(image, (960, 721, 1019, 762), MAP_PALETTE),
    }
    if surface == 'world-map':
        measured = ('viewport-frame-pixels', world_frame(image))
    else:
        measured = ('grid-line-pixels', hud.bounds(image, (777, 596, 1023, 722), {(13, 28, 48)}))
    label = hud.text(image, (833, 574, 977, 591), hud.ORANGE_TEXT, vision.vision)
    if label != 'TURN COMPLETE':
        raise VisionError('Original lower HUD command label has not settled')
    return {'painted_controls': controls,
            'surface_paint': {'id': surface, 'measurement': measured[0], 'bounds': measured[1]},
            'turn_complete_paint': {'text': label, 'bounds': hud.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT})}}


def observe(driver, frame, vision, surface, baseline, identities):
    deadline = time.monotonic() + 35
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if hud.map_state(driver) != baseline:
            raise ProtocolError('Original lower HUD map view changed the world or active selection')
        current_ids = dict(identities)
        nodes = read_tree(driver, current_ids)
        try:
            shown = {node['id'] for node in nodes if node['subtree_visible']}
            if len(nodes) != 97 or shown != contract.BOUND_CONTROLS | {contract.ROOT, surface}:
                raise VisionError('Original lower HUD map view visibility has not settled')
            rendered = paint(frame, vision, surface)
            layout = {node['id']: node for node in nodes}
            if (any(bounds != layout[name]['viewport_bounds'] for name, bounds in rendered['painted_controls'].items())
                    or not contract.contains(layout[surface]['viewport_bounds'], rendered['surface_paint']['bounds'])):
                raise VisionError('Original lower HUD rendered controls and native surfaces have not settled')
            current = (nodes, rendered, current_ids)
            if current == previous:
                identities.update(current_ids)
                return nodes, rendered
            previous = current
        except VisionError as error:
            previous = None
            last_error = error
        time.sleep(.3)
    raise ProtocolError(f'Original lower HUD surface did not settle at {surface}: {last_error}')


def select_surface(driver, bounds):
    left, top, right, bottom = bounds
    driver.click((left + right) // 2, (top + bottom) // 2)
    subprocess.run(['xdotool', 'mousemove', '512', '30'], env=driver.env, check=True, timeout=10)


def capture(case, args, path):
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == '.mp':
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        world = original.setup(driver, observer, vision, path, case['input']['fixture']['reference_rng_seed'])
        baseline = hud.map_state(driver)
        if (baseline['world'] != world or baseline['modal_state'] or baseline['active_mode'] != 1
                or baseline['active_unit_runtime_id'] != 0):
            raise ProtocolError('Original lower HUD requires its first-city ready Scout')
        identities = {}
        layout = {}
        trace = []
        actions = ('initial-world-map', *case['input']['actions'])
        for action, surface in zip(actions, contract.SURFACES, strict=True):
            if trace:
                select_surface(driver, trace[-1]['painted_controls'][f'{surface}-control'])
            nodes, rendered = observe(driver, path / f'{action}.png', vision, surface, baseline, identities)
            for node in nodes:
                entry = {key: value for key, value in node.items() if key in contract.LAYOUT_FIELDS}
                if layout.setdefault(node['id'], entry) != entry:
                    raise ProtocolError('Original lower HUD widget moved or changed parents')
            trace.append({'action': action, 'registry_order': [node['id'] for node in nodes],
                          'locally_visible': [node['id'] for node in nodes if node['local_visible']],
                          'subtree_visible': [node['id'] for node in nodes if node['subtree_visible']], **rendered})
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'widgets': list(layout.values()), 'trace': trace}
        contract.validate_output(output)
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original lower HUD registry input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix='lower-hud-widget-tree-', dir=args.artifacts))
    print(f'Original lower HUD widget tree artifacts: {path}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError('Original lower HUD registry observer changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original lower HUD registrations, native visibility and rendered map views.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original lower HUD registry failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
