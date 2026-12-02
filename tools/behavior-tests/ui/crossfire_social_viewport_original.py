#!/usr/bin/env python3
"""Measure original compact Alien Crossfire allocations, locks and Reset."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_social_viewport_original as layout
from ui import crossfire_game_map_preferences_original as prefs
from ui import social_energy_allocation_original as allocation
from ui import social_widget_tree_original as registry


CASES = Path(__file__).with_name('cases') / 'crossfire-social-viewport.json'
SETUP, SMALL = prefs.setup, prefs.small
PAINT = layout.social
SOCIAL = allocation.SOCIAL
RATINGS = (('ECONOMY', '0'), ('EFFIC', '+2'), ('SUPPORT', '0'), ('MORALE', '-1'),
           ('POLICE', '-1'), ('GROWTH', '0'), ('PLANET', '+1'), ('PROBE', '0'),
           ('INDUSTRY', '0'), ('RESEARCH', '0'))


def ratings(image, vision):
    rows = []
    for index, (name, value) in enumerate(RATINGS):
        top = 61 + 22 * index
        rows.append({
            'label': SETUP.text(image, vision, (661, top + 2, 743, top + 20), {PAINT.DARK}, name),
            'value': SETUP.text(image, vision, (746, top + 2, 770, top + 20), {PAINT.DARK}, value),
            'icon': PAINT.bounds(image, (632, top + 1, 660, top + 21), PAINT.ICON),
            'plate': PAINT.bounds(image, (625, top, 772, top + 23), prefs.spatial.CONTROL_FILL),
        })
    return {'heading': SETUP.text(image, vision, (648, 41, 755, 59), {PAINT.TEAL}, 'SOCIETY'),
            'frame': PAINT.bounds(image, (622, 36, 773, 284), PAINT.FRAME), 'ratings': rows}


def read_panel(image, vision, step, locks):
    result = {
        'panel_frame': PAINT.bounds(image, (18, 33, 781, 337), {(73, 108, 61)}),
        'footer': [PAINT.button(image, vision, face, ink, label) for label, face, ink in (
            ('OK', (149, 345, 318, 373), (214, 348, 257, 368)),
            ('RESET', (318, 345, 482, 373), (366, 348, 433, 368)),
            ('CANCEL', (482, 345, 645, 373), (529, 348, 604, 368)),
        )],
    }
    if step['view'] == 'tour':
        result['elements'] = layout.read_tour(image, vision)
        return result
    display = layout.read_allocations(image, vision)
    if [value['percent'] for value in display.values()] != step['rates']:
        raise SETUP.VisionError('Original compact allocation paint has not settled')
    if {name: item['locked'] for name, item in display.items()} != locks:
        raise SETUP.VisionError('Original compact allocation lock paint differs from native flags')
    return dict(result, policies=layout.policy_locations(image, vision), society=ratings(image, vision),
                allocations=display, lower_panel=layout.lower_panel(image, vision))


def observe(driver, image, vision, baseline, rates, step):
    opened, draft, factions = SOCIAL.read_social(driver)
    current = allocation.allocations(driver)
    expected = {**rates, '1': dict(zip(('economy', 'psych', 'labs'), step['rates'], strict=True))}
    if current != expected or factions != baseline or opened != (step['view'] != 'map'):
        raise SETUP.VisionError('Original compact Social Engineering state has not settled')
    if not opened:
        paint = prefs.read_map(image, vision, True)
        return {'allocations': current, 'draft': draft, 'paint': paint}
    tree = registry.read_trees(driver)
    locks = tree['allocation_locks']
    if step['view'] == 'social' and locks['labs'] != step['labs_lock']:
        raise SETUP.VisionError('Original compact Labs lock has not settled')
    for node in [*tree['widgets'], *tree['allocation_widgets'], tree['allocation_owner']]:
        node['native_client_bounds'] = node.pop('viewport_bounds')
    paint = read_panel(image, vision, step, locks)
    return {'allocations': current, 'draft': draft, 'registration': tree, 'paint': paint}


def capture(args, case, folder):
    spec = case['input']
    if spec['viewport'] != list(SETUP.SIZE):
        raise ProtocolError('Expected the original compact Social Engineering trace')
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
        terrain = prefs.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        SMALL.launch_original(driver, spec['video_mode'])
        SETUP.start_world(driver, vision, folder, spec['seed'])
        world = prefs.original.native(driver)
        if world != SETUP.baselines()[0]:
            raise ProtocolError('Original compact Social Engineering fixture differs from its pinned opening')
        opened, _, factions = SOCIAL.read_social(driver)
        if opened:
            raise ProtocolError('Original compact Social Engineering is already open')
        rates = allocation.allocations(driver)
        trace = []
        for step in spec['steps']:
            if action := step.get('action'):
                if isinstance(action, list):
                    driver.click(*action)
                else:
                    prefs.original.base.raw_key(driver, action)
            phase = step['id']
            state = SETUP.settle(driver, vision, folder / f'{phase}.png',
                                 lambda image: observe(driver, image, vision, factions, rates, step))
            if prefs.original.native(driver) != world:
                raise ProtocolError(f'Original compact Social Engineering changed the opening world at {phase}')
            trace.append({'id': phase, **state})
        if SMALL.device(driver) != desktop:
            raise ProtocolError('Original compact Social Engineering changed the display')
        metadata = dict(driver.metadata, contract=case['algorithm'], map_sha256=sha256(terrain).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'space': prefs.spatial.VIEWPORT_SPACE, 'size': list(SETUP.SIZE), 'desktop': desktop,
                          'world': world, 'native_factions': factions, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Social Engineering trace')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-social-', dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(layout.__file__).read_bytes()
                    + prefs.fingerprint().encode() + Path(allocation.__file__).read_bytes()
                    + registry.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
