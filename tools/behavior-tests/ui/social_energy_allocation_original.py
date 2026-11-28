#!/usr/bin/env python3
"""Read live original energy divisions and their Social Engineering geometry."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import re
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import social_widget_tree_original as tree
from ui import spatial
from ui.map_hud_locations_original import text
from ui.vision import VisionError


CASES = Path(__file__).with_name('cases') / 'social-energy-allocation.json'
STARTUP = tree.STARTUP
SOCIAL = tree.social
DISTRIBUTIONS = tree.contract.ALLOCATIONS
PSYCH_STEP_OFFSET = 0x104
LABS_STEP_OFFSET = 0x108
CAPTION_COLOR = (77, 156, 176)
CHECKED_COLORS = {(232, 64, 20), (212, 24, 24)}
ARROW_HIGHLIGHT = {(69, 122, 130), (116, 116, 200)}
ARROW_PALETTE = tree.ARROW_PALETTE | ARROW_HIGHLIGHT
FILL_COLORS = (tree.FILL[0], {(228, 104, 24), (193, 173, 26)}, tree.FILL[2])
CLOSED = {'initial', 'cancel', 'ok'}


def allocations(driver):
    memory = STARTUP.NativeMemory(driver)
    try:
        rows = {}
        for owner in range(1, 8):
            record = memory.address(SOCIAL.FACTION_ENERGY + owner * SOCIAL.FACTION_STRIDE)
            psych = memory.word(record + PSYCH_STEP_OFFSET, signed=True)
            labs = memory.word(record + LABS_STEP_OFFSET, signed=True)
            if not 0 <= psych <= 10 or not 0 <= labs <= 10 or psych + labs > 10:
                raise ProtocolError('original allocation fields are outside the observed range')
            rows[str(owner)] = {'economy': (10 - psych - labs) * 10, 'psych': psych * 10, 'labs': labs * 10}
        return rows
    finally:
        memory.close()


def area(image, box, colors):
    return spatial.measure_bounds(image, box, colors.__contains__)


def painted_allocations(image, vision, native):
    rows = {}
    for index, kind in enumerate(DISTRIBUTIONS):
        left = 14 + index * 251
        captions = (left + 42, 712, left + 200, 727)
        distribution = text(image, captions, CAPTION_COLOR, vision.vision)
        match = re.fullmatch(rf'{kind.upper()} (\d+)%', distribution)
        if match is None:
            raise VisionError(f'original {kind} allocation percentage is unreadable')
        percentage = int(match[1])
        if percentage != native['percentages']['1'][kind]:
            raise VisionError(f'original painted and live native {kind} percentages disagree')
        lock = (left, 739, left + 24, 753)
        locked = native['locks'][kind]
        lock_palette = CHECKED_COLORS if locked else tree.LOCK_PALETTE
        bar = (left + 24, 738, left + 242, 754)
        fill_palette = FILL_COLORS[index]
        arrows = {'decrease': (left, 709, left + 20, 729), 'increase': (left + 222, 709, left + 242, 729)}
        rows[kind] = {
            **{role: area(image, box, ARROW_PALETTE) for role, box in arrows.items()},
            'highlighted_arrows': [role for role, box in arrows.items()
                                   if any(pixel in ARROW_HIGHLIGHT for pixel in image.crop(box).getdata())],
            'lock': area(image, lock, lock_palette), 'locked': locked,
            'caption': {'bounds': area(image, captions, {CAPTION_COLOR}), 'text': distribution},
            'bar_track': area(image, bar, tree.EMPTY[index] | fill_palette),
            'bar_fill': area(image, bar, fill_palette) if percentage else None,
        }
    return rows


def paint(image, vision, current):
    if image.size != tuple(tree.contract.SIZE):
        raise ProtocolError('original allocation requires an unscaled viewport')
    rows = painted_allocations(image, vision, current)
    controls = tree.labeled_buttons(image, vision)
    for widget in current['controls']:
        name, role = widget['id'].split('-', 1)
        if not widget['subtree_visible'] or rows[name][role] != widget['viewport_bounds']:
            raise VisionError('original painted and native allocation control locations disagree')
    for button in current['dialog_controls']:
        if not button['subtree_visible'] or controls[button['id']]['bounds'] != button['viewport_bounds']:
            raise VisionError('original painted and native social policy locations disagree')
    return {'lanes': rows, 'buttons': controls}


def settled(driver, vision, directory, action, world, factions):
    point_id = action['id']
    path = directory / f'{point_id}.png'
    opened = point_id not in CLOSED
    previous = None
    last_error = 'no original frame'
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        driver.snapshot(path)
        visible, draft, policies = SOCIAL.read_social(driver)
        if policies != factions:
            raise ProtocolError('original allocation action changed a guarded policy or treasury')
        try:
            if visible != opened or draft != (tree.contract.BASE_DRAFT if opened else None):
                raise VisionError('original Social Engineering window has not settled')
            nodes = tree.read_trees(driver)
            view = {'percentages': allocations(driver), 'locks': nodes['allocation_locks'],
                    'controls': nodes['allocation_widgets'], 'dialog_controls': nodes['widgets'][1:],
                    'allocation_owner_entry_count': nodes['allocation_owner_entry_count']}
            with vision.Image.open(path) as file:
                if opened:
                    visible_view = paint(file.convert('RGB'), vision, view)
                else:
                    vision.require_text(file, (785, 572, 1013, 598), 'TURN COMPLETE')
                    visible_view = None
            point = {'action': action, 'view': 'social-engineering' if opened else 'map',
                     'native': view, 'paint': visible_view}
            if point == previous:
                if STARTUP.native(driver) != world:
                    raise ProtocolError('original allocation action changed the guarded all-player world')
                return point
            previous = point
            last_error = 'original allocation point has not repeated'
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    raise ProtocolError(f'original allocation did not settle at {point_id}: {last_error}')


def dispatch(driver, step, prior):
    if 'key' in step:
        STARTUP.base.raw_key(driver, step['key'])
        return
    name = step['control']
    if name in tree.contract.FOOTER:
        box = prior['paint']['buttons'][name]['bounds']
    else:
        kind, role = name.split('-', 1)
        box = prior['paint']['lanes'][kind][role]
    x, y = step['click']
    if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
        raise ProtocolError('declared original allocation click falls outside its independently measured control')
    driver.click(x, y)


def capture(driver, observer, vision, config, directory):
    source = SOCIAL.prepare_game(driver, config['profile'])
    world = STARTUP.setup(driver, observer, vision, directory, config['seed'])
    _, _, faction_state = SOCIAL.read_social(driver)
    trace = []
    for action in ({'id': 'initial'}, *config['actions']):
        if trace:
            dispatch(driver, action, trace[-1])
        trace.append(settled(driver, vision, directory, action, world, faction_state))
    return source, {'space': spatial.VIEWPORT_SPACE, 'size': tree.contract.SIZE, 'world': world,
                    'factions': faction_state, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original energy allocation case')
    case, = request['cases']
    digest = hashlib.sha256(tree.fingerprint().encode('ascii'))
    for path in (Path(__file__), CASES, Path(spatial.__file__)):
        digest.update(path.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='allocation-', dir=args.artifacts))
    print(f'Private original allocation captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = STARTUP.base.FactionVision()
        close.callback(observer.vision.close)
        vision = STARTUP.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, result = capture(driver, observer, vision, case['input'], directory)
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest.hexdigest(),
                        fixture=source, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
