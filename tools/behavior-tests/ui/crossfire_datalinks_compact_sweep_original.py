#!/usr/bin/env python3
"""Trace all sixteen original Datalinks categories on a physical 800×600 screen."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_datalinks_viewport_original as compact
from ui import datalinks_category_sweep_original as sweep
from ui import datalinks_widget_tree_original as registry


CASES = Path(__file__).with_name('cases') / 'crossfire-datalinks-compact-sweep.json'


def native_view(driver):
    memory = compact.original.NativeMemory(driver)
    try:
        layout = registry.crossrefs
        is_visible = bool(memory.image_word(layout.DATALINKS + layout.WINDOW_STATE) & layout.WINDOW_VISIBLE)
    finally:
        memory.close()
    if is_visible:
        return {'visible': True, **sweep.list_state(driver)}
    return {'visible': False}


def native_tree(driver):
    memory = compact.original.NativeMemory(driver)
    try:
        root = memory.address(registry.crossrefs.DATALINKS)

        def identify(address, parent, index):
            actual = memory.word(address)
            member = registry.DIRECT_MEMBERS.get(address - root)
            if member:
                identity, role, expected = member
                if actual != memory.address(expected):
                    raise ProtocolError(f'Original compact Datalinks {identity} changed class')
                return identity, role
            if parent in registry.WINDOWS_WITH_SCROLLERS and index == 0 and actual == memory.address(registry.SCROLL):
                return f'{parent}-scroll', 'scrollbar'
            if parent in ('library-scroll', 'article-scroll', 'quote-scroll'):
                if actual == memory.address(registry.BUTTON) and index in (0, 1):
                    return f"{parent}-{'down' if index == 0 else 'up'}", 'flat-button'
            if parent == 'datalinks' and actual == memory.address(registry.BUTTON):
                return f'technology-link-{index}', 'technology-link'
            return None

        widgets = registry.registry.collect(memory, root, identify)
        for node in widgets:
            node['registry_bounds'] = node.pop('viewport_bounds')
        return {'coordinate_space': registry.NATIVE_PROJECTION, 'widgets': widgets}
    finally:
        memory.close()


def open_view(driver, vision, image, expected, reset):
    native = native_view(driver)
    if not native['visible'] or (reset and native['list']['top']):
        raise compact.VisionError('Waiting for the original compact Datalinks category')
    controls = compact.categories(image, vision)
    selected, = (row for row in controls if row['selected'])
    title = compact.text(image, vision, (28, 7, 232, 29), compact.paint.BLUE_TITLE)
    if selected['label'] != expected or title['label'] != expected:
        raise compact.VisionError('Original compact Datalinks selection and heading have not settled')

    tree = native_tree(driver)
    scrolling = any(node['id'] == 'library-scroll' and node['subtree_visible'] for node in tree['widgets'])
    list_area = (31, 32, 207, 322)
    library = {
        'title': title,
        'bounds': compact.paint.paint(image, (19, 0, 234, 329), compact.paint.OUTLINE),
        'unselected_glyph_lines': compact.paint.color_bands(image, list_area, compact.paint.BLUE_TITLE, gap=1),
        'selected_rows': compact.paint.color_bands(image, list_area, compact.paint.BUTTON, minimum_width=100),
    }
    if scrolling:
        for part, area in (('up', (204, 33, 228, 53)), ('thumb', (204, 54, 228, 299)),
                           ('down', (204, 299, 228, 320))):
            library[f'scroll_{part}'] = compact.paint.paint(image, area, compact.paint.SCROLL_PAINT)
    article = {
        'title': compact.text(image, vision, (240, 7, 768, 31), compact.paint.BLUE_TITLE),
        'bounds': compact.paint.paint(image, (233, 0, 781, 329), compact.paint.OUTLINE),
        'text_lines': compact.paint.color_bands(image, (241, 33, 770, 323), compact.CONTENT_TEXT, gap=1),
        'quote_lines': compact.paint.color_bands(image, (261, 409, 541, 589), compact.CONTENT_TEXT, gap=1),
    }
    footer = {
        'back': compact.button(image, vision, (150, 331, 400, 359)),
        'exit': compact.button(image, vision, (401, 331, 652, 359)),
    }
    return {'native': native, 'registry': tree, 'category_controls': controls, 'library': library,
            'article': article, 'footer': footer, 'scrollbar_visible': scrolling}


def closed_view(driver, vision, image):
    native = native_view(driver)
    if native['visible']:
        raise compact.VisionError('Waiting for the original compact Datalinks exit')
    return {'native': native, 'registry': native_tree(driver),
            'map_controls': compact.read_map(image, vision)}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(compact.SIZE):
        raise ProtocolError('Expected the original 800×600 Datalinks sweep')
    expected_world, _ = compact.baselines()
    with ExitStack() as close:
        vision = compact.MenuVision()
        close.callback(vision.close)
        driver = compact.small.start_small(args, folder)
        close.callback(driver.close)
        desktop = compact.small.device(driver)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = compact.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        compact.small.launch_original(driver, spec['video_mode'])
        compact.start_world(driver, vision, folder, spec['seed'])
        trace = []

        def observe(identity, read):
            state = compact.settle(driver, vision, folder / f'{identity}.png', read)
            if compact.original.native(driver) != expected_world:
                raise ProtocolError(f'Original Datalinks sweep changed the recorded world at {identity}')
            trace.append({'id': identity, **state})
            return state

        observe('map', lambda image: closed_view(driver, vision, image))
        compact.dialog_from_menu(driver, vision, folder)
        opening = observe('opened', lambda image: open_view(driver, vision, image, 'ALL CATEGORIES', False))
        controls = {row['label']: row for row in opening['category_controls']}
        if list(controls) != spec['categories']:
            raise ProtocolError('Original compact Datalinks category names or order differ')
        for label, control in controls.items():
            compact.click(driver, control['bounds'])
            identity = f"category-{control['column']}-{control['row']}"
            observe(identity, lambda image: open_view(driver, vision, image, label, True))
        compact.click(driver, trace[-1]['footer']['exit']['bounds'])
        observe('closed', lambda image: closed_view(driver, vision, image))
        if compact.small.device(driver) != desktop:
            raise ProtocolError('The original physical display changed during the category sweep')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
        return metadata, {'space': compact.paint.spatial.VIEWPORT_SPACE, 'size': list(compact.SIZE),
                          'desktop': desktop, 'world': expected_world, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Datalinks category sweep')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-category-sweep-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    fingerprint = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + compact.fingerprint().encode()
                         + sweep.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=fingerprint),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
