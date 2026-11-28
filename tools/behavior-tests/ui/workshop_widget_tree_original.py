#!/usr/bin/env python3
"""Record the original Workshop Win child array and independent button paint."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from ui import native_widget_tree as native, spatial, workshop_geometry_original as geometry
from ui import workshop_trace_original as stock, workshop_widget_tree_contract as contract
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/design-workshop-widget-tree.json'
CONTRACT = DIRECTORY / 'design-workshop-widget-tree.md'
STARTUP = stock.startup
FLAT_BUTTON_TYPE = 0x669754
FLAT_BUTTONS_OFFSET = 0xCEC
FLAT_BUTTON_SIZE = 0xB4C
ACTION_MEMBERS = ('retire', 'apply', None, None, 'done', 'rename', 'obsolete', 'upgrade', 'cancel')


def fingerprint():
    digest = hashlib.sha256(geometry.fingerprint().encode())
    for path in (Path(__file__), Path(native.__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_tree(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        root = memory.address(stock.DESIGN_WINDOW)
        button_type = memory.address(FLAT_BUTTON_TYPE)

        def identify(address, parent, index):
            if address == root:
                return contract.ROOT, 'design-window'
            member, remainder = divmod(address - root - FLAT_BUTTONS_OFFSET, FLAT_BUTTON_SIZE)
            if parent != contract.ROOT or remainder or not 0 <= member < len(ACTION_MEMBERS):
                return None
            if memory.word(address) != button_type:
                raise ProtocolError('Unexpected original Workshop embedded FlatButton class')
            return ACTION_MEMBERS[member] or f'{parent}/child-{index}', 'flat-button'

        return native.collect(memory, root, identify)
    finally:
        memory.close()


def capture(case, args, directory):
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        (maps / 'PLANET.MP').write_bytes(STARTUP.base.arid_map())
        world = STARTUP.setup(driver, observer, vision, directory, case['input']['fixture']['reference_rng_seed'])
        prototypes = None
        trace = []
        for action in ('initial', *case['input']['actions']):
            is_open = action in contract.OPEN
            if action != 'initial':
                STARTUP.base.raw_key(driver, 'u' if is_open else 'Escape')
            frame = directory / f'{action}.png'
            screen = stock.observe(driver, frame, int(is_open), vision)
            if prototypes is None:
                prototypes = screen['prototypes']
            if screen['world'] != world or screen['prototypes'] != prototypes:
                raise ProtocolError('Original Workshop widget traversal changed world or prototype state')
            widgets = read_tree(driver)
            paint = {}
            if is_open:
                with vision.Image.open(frame) as png:
                    image = png.convert('RGB')
                    paint = geometry.painted_buttons(image, image.load(), vision.vision)
            trace.append({'action': action, 'modal_state': screen['modal_state'],
                          'widgets': widgets, 'painted_button_bounds': paint})
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
        contract.validate_output(output)
        return dict(driver.metadata, ocr_version=vision.vision.version,
                    ocr_model_sha256=vision.vision.model_sha256), output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Workshop widget tree input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='workshop-widget-tree-', dir=args.artifacts))
    print(f'Original Workshop widget tree artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Workshop widget reader changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Workshop child registry, native rectangles and labeled button paint.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Workshop widget tree failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
