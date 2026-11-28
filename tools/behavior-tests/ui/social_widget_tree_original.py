#!/usr/bin/env python3
"""Record original Social Engineering and its separately registered allocation controls."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import lower_hud_widget_tree_original as lower, map_widget_tree_original as map_gui
from ui import native_widget_tree as native, social_engineering_original as social
from ui import social_widget_tree_contract as contract, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/social-engineering-widget-tree.json'
CONTRACT = DIRECTORY / 'social-engineering-widget-tree.md'
STARTUP = social.startup
SOCIAL_CLASS = 0x0066DAA4
FLAT_BUTTON_BASE = 0x6020
LOCK_BASE = 0xD6C
LOCK_SIZE = 0xA2C
LOCK_CLASS = 0x0066DC14
FLAT_BUTTONS = {0: 'frontier', 1: 'police-state', 4: 'simple', 8: 'survival', 12: 'none',
                16: 'cancel', 27: 'reset', 28: 'ok',
                **{17 + index: f'rating-{name}' for index, name in enumerate(contract.RATINGS)}}
ARROWS = ('economy-decrease', 'economy-increase', 'labs-decrease', 'labs-increase',
          'psych-decrease', 'psych-increase')
SELECTED_PALETTE = {(104, 140, 196), (120, 164, 212)}
ARROW_PALETTE = {(16, 45, 79), (53, 61, 115), (17, 50, 79)}
LOCK_PALETTE = {(17, 63, 87), (14, 37, 75)}
FILL = ({(73, 108, 61), (116, 156, 56)}, set(), {(137, 166, 166), (202, 220, 211)})
EMPTY = ({(35, 59, 34), (11, 29, 17)}, {(52, 29, 9), (82, 66, 12)}, {(13, 18, 15), (42, 49, 48)})


def fingerprint():
    digest = hashlib.sha256()
    for dependency in (social, lower, map_gui):
        digest.update(dependency.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def bindings(root):
    flat = {root + FLAT_BUTTON_BASE + index * lower.FLAT_BUTTON_SIZE: role for index, role in FLAT_BUTTONS.items()}
    allocation = {root + LOCK_BASE + index * LOCK_SIZE: (f'{name}-lock', 'check-button', LOCK_CLASS)
                  for index, name in enumerate(contract.ALLOCATIONS)}
    for index, name in enumerate(ARROWS, 29):
        allocation[root + FLAT_BUTTON_BASE + index * lower.FLAT_BUTTON_SIZE] = (name, 'flat-button', lower.FLAT_BUTTON_CLASS)
    return flat, allocation


def read_trees(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        root = memory.address(social.SOCIAL_WINDOW)
        map_root = memory.address(map_gui.MAP_ROOT)
        lower_root = memory.address(lower.HUD_ROOT)
        if (memory.word(root) != memory.address(SOCIAL_CLASS)
                or memory.word(root + native.WIN_PARENT) != map_root):
            raise ProtocolError('Original Social Engineering native root has an unexpected kind or map owner')
        if memory.word(lower_root) != memory.address(lower.HUD_CLASS) or memory.word(lower_root + native.WIN_PARENT):
            raise ProtocolError('Original Social Engineering allocation owner has an unexpected native class or parent')
        count = memory.word(map_root + native.WIN_CHILD_COUNT)
        if count != 10:
            raise ProtocolError('Original Social Engineering map parent has an unexpected direct registry count')
        slots = [index for index in range(count) if memory.word(map_root + native.WIN_CHILDREN + index * 4) == root]
        if len(slots) != 1:
            raise ProtocolError('Original Social Engineering does not have one verified map registration')
        flat, allocation = bindings(root)
        selections = {}
        locks = {}

        def dialog(address, _parent, _index):
            if address == root:
                return contract.ROOT, 'social-window'
            name = flat.get(address)
            if name is None:
                return None
            selected = memory.word(address + 0xA18)
            if memory.word(address) != memory.address(lower.FLAT_BUTTON_CLASS) or selected not in (0, 1):
                raise ProtocolError('Original Social Engineering named control has an unexpected native kind or selection')
            selections[name] = bool(selected)
            return name, 'flat-button'

        def hud(address, _parent, _index):
            if address == lower_root:
                return contract.LOWER, 'main-interface'
            if address not in allocation:
                return None
            identity, kind, type_pointer = allocation[address]
            if memory.word(address) != memory.address(type_pointer):
                raise ProtocolError('Original Social Engineering allocation widget has an unexpected native class')
            if kind == 'check-button':
                checked = memory.word(address + 0xA14)
                if checked not in (0, 1):
                    raise ProtocolError('Original Social Engineering native lock value is invalid')
                locks[identity.removesuffix('-lock')] = bool(checked)
            return identity, kind

        widgets = native.collect(memory, root, dialog)
        registered = native.collect(memory, lower_root, hud)
        controls = [widget for widget in registered if widget['id'] in contract.ALLOCATION_BUTTONS]
        selected = [name for name in contract.CHOICES if selections.get(name)]
        return {'widgets': widgets, 'map_registry_index': slots[0], 'allocation_owner': registered[0], 'allocation_owner_entry_count': len(registered),
                'allocation_widgets': controls, 'selected_policies': selected, 'allocation_locks': locks}
    finally:
        memory.close()


def button_search():
    candidates = {'frontier': (139, 229, 287, 251), 'police-state': (287, 229, 435, 251)}
    for row, name in enumerate(contract.CHOICES[2:], 1):
        y = 230 + 73 * row
        candidates[name] = (139, y - 1, 287, y + 21)
    for row, name in enumerate(contract.RATINGS):
        y = 230 + 22 * row
        candidates[f'rating-{name}'] = (737, y - 1, 884, y + 21)
    for index, name in enumerate(contract.FOOTER):
        x = 265 + 165 * index
        candidates[name] = (x - 1, 514, x + 163, 536)
    return candidates


def labeled_buttons(image, vision):
    painted = {}
    for name, search in button_search().items():
        bounds = spatial.measure_bounds(image, search, spatial.CONTROL_FILL.__contains__)
        left, top, right, bottom = bounds
        region = (left + 2, top + 2, right - 2, bottom - 2)
        if name.startswith('rating-'):
            region = (774, top + 2, 860, bottom - 2)
        ocr = vision.vision
        label = social.render.read_label(social.render.label_mask(image, region, (0, 0, 0), ocr), ocr)
        row = {'label': label, 'bounds': bounds}
        if name in contract.CHOICES:
            row['highlighted'] = image.getpixel((left + 6, top + 5)) in SELECTED_PALETTE
        painted[name] = row
    return painted


def allocation_paint(image, vision):
    elements = {}
    for index, name in enumerate(contract.ALLOCATIONS):
        left = 14 + index * 251
        measure = lambda box, colors: spatial.measure_bounds(image, box, colors.__contains__)
        search = (left + 42, 712, left + 200, 727)
        label = lower.hud.text(image, search, (77, 156, 176), vision.vision)
        bar_area = (left + 24, 738, left + 242, 754)
        elements[name] = {
            'decrease': measure((left, 709, left + 20, 729), ARROW_PALETTE),
            'increase': measure((left + 222, 709, left + 242, 729), ARROW_PALETTE),
            'lock': measure((left, 739, left + 24, 753), LOCK_PALETTE),
            'caption': {'text': label, 'bounds': measure(search, {(77, 156, 176)})},
            'bar_track': measure(bar_area, FILL[index] | EMPTY[index]),
            'bar_fill': measure(bar_area, FILL[index]) if FILL[index] else None,
        }
    return elements


def paint(frame, vision):
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise VisionError('Original Social Engineering screenshot is outside its declared viewport')
        image = png.convert('RGB')
    caption_box = (402, 580, 625, 600)
    color = (168, 212, 220)
    caption = {'text': lower.hud.text(image, caption_box, color, vision.vision),
               'bounds': spatial.measure_bounds(image, caption_box, lambda pixel: pixel == color)}
    return {'buttons': labeled_buttons(image, vision), 'allocation': allocation_paint(image, vision), 'caption': caption}


def observe(driver, vision, frame, action, world, factions):
    opened = action in contract.OPEN
    expected = contract.PENDING_DRAFT if action == 'choose-police-state' else contract.BASE_DRAFT
    previous = None
    last_error = None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        visible, draft, actual_factions = social.read_social(driver)
        if STARTUP.native(driver) != world or actual_factions != factions:
            raise ProtocolError('Original Social Engineering preview or Cancel changed committed all-faction state')
        try:
            if visible != opened or draft != (expected if opened else None):
                raise VisionError('Original Social Engineering modal or draft has not settled')
            point = {'action': action, 'draft': draft, **read_trees(driver), 'paint': paint(frame, vision) if opened else None}
            if point == previous:
                return point
            previous = point
        except VisionError as error:
            previous = None
            last_error = error
        time.sleep(.3)
    raise ProtocolError(f'Original Social Engineering widget capture did not settle at {action}: {last_error}')


def click_center(driver, bounds):
    left, top, right, bottom = bounds
    driver.click((left + right) // 2, (top + bottom) // 2)


def capture(case, args, path):
    with ExitStack() as cleanup:
        observer = STARTUP.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = STARTUP.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, path)
        cleanup.callback(driver.close)
        source = social.prepare_game(driver, case['input']['profile'])
        world = STARTUP.setup(driver, observer, vision, path, STARTUP.FIXTURE['reference_rng_seed'])
        _, _, factions = social.read_social(driver)
        human, = [player for player in world['players'] if player['is_human']]
        if (human['id'], human['owned_tech_ids'], factions['1']['energy']) != (1, [43], 111):
            raise ProtocolError('Original Social Engineering requires the funded Doctrine: Loyalty fixture')
        points = []
        for action in ('initial', *case['input']['actions']):
            if action in ('open', 'reopen'):
                STARTUP.base.raw_key(driver, social.ACTIONS['open'][0])
            elif action != 'initial':
                button = 'police-state' if action == 'choose-police-state' else 'cancel'
                click_center(driver, points[-1]['paint']['buttons'][button]['bounds'])
            points.append(observe(driver, vision, path / f'{action}.png', action, world, factions))
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': points}
        contract.validate_output(output)
        return dict(driver.metadata, sources={case['input']['profile']: source}, ocr_version=vision.vision.version,
                    ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Social Engineering widget input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix='social-widget-tree-', dir=args.artifacts))
    print(f'Original Social Engineering widget artifacts: {path}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError('Original Social Engineering widget observer changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Social Engineering registry, allocation widgets, paint and temporary choice.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Social Engineering widget trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
