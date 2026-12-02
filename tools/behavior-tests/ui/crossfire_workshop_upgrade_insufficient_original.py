#!/usr/bin/env python3
"""Trace the original 800×600 Workshop Upgrade with insufficient credits."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import re
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_workshop_upgrade_original as funded
from ui import workshop_individual_upgrade_original as individual
from ui.save_load_locations_original import bounds, element


UI = Path(__file__).resolve().parent
CASES = UI / 'cases/crossfire-workshop-upgrade-insufficient.json'
FUNDED = UI / 'observations/smacx-gog-2.0-crossfire-workshop-upgrade.json'
LARGE = UI / 'observations/smacx-gog-2.0-design-workshop-queued-upgrade-shortfall.json'
COMPACT, PAINT = funded.COMPACT, funded.PAINT
QUOTE = funded.large
ALGORITHM = 'ui.crossfire_workshop_upgrade_insufficient.v1'


def fingerprint():
    digest = sha256(funded.fingerprint().encode() + individual.fingerprint().encode())
    for path in (Path(__file__), CASES, FUNDED, LARGE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def references(spec):
    funded_suite = read_json(funded.CASES)
    record = read_json(FUNDED)
    output, = validate_observations(record, funded_suite).values()
    if record['repeat'] != 2 or read_json(LARGE)['repeat'] != 2:
        raise ProtocolError('Original insufficient Upgrade requires both repeated references')
    shared = funded_suite['cases'][0]['input']
    if spec['matched_fixture'] != {key: shared[key] for key in (
        'seed', 'video_mode', 'viewport', 'pointer_park', 'starting_stock'
    )} or spec['opening_energy_bonus'] != 0:
        raise ProtocolError('Original insufficient Upgrade does not match the funded fixture')
    limit = next(index for index, step in enumerate(shared['steps']) if step['id'] == spec['prefix_through'])
    if shared['steps'][limit]['id'] != 'built-design' or len(output['trace']) <= limit:
        raise ProtocolError('Original insufficient Upgrade requires the source unit and selected Workshop design')
    return shared, output['trace'][:limit + 1], record['reference'], read_json(LARGE)['reference']


def park_pointer(driver, spec):
    PAINT.action(driver, ['move', 19, 19])
    PAINT.action(driver, ['move', *spec['pointer_park']])


def prepare_unit(driver, vision, directory, spec, original):
    points = []
    previous = None
    omitted_bonus = funded.UPGRADE.contract.FIXTURE['energy_bonus']
    setup_dir = directory / 'paired-setup'
    setup_dir.mkdir()
    for step, expected in zip(spec['steps'][:len(original)], original, strict=True):
        name = step['id']
        path = setup_dir / f'{name}.png'
        funded.perform(driver, step, previous, spec)
        time.sleep(.65)
        if step['view'] == 'workshop':
            park_pointer(driver, spec)
        point = COMPACT.settle(driver, vision, path,
                               lambda image: funded.checkpoint(driver, image, vision, step, None))
        previous = point['native']
        normalized = dict(previous, energy=dict(previous['energy']))
        normalized['energy']['1'] += omitted_bonus
        if name != expected['id'] or normalized != expected['native']:
            raise ProtocolError(f'Original insufficient Upgrade diverged from the funded native prefix at {name}')
        if name in ('map', 'hold-turn', 'built-design'):
            points.append(point)
    with vision.Image.open(setup_dir / 'built-design.png') as frame:
        underlay = frame.convert('RGB')
    return points, underlay


def execute(driver, step, previous, fixture):
    if step['action'] == 'notice-ok':
        target, = [row['bounds'] for row in previous['paint']['elements'] if row['id'] == 'notice-ok']
        COMPACT.click(driver, target)
    else:
        funded.perform(driver, step, previous['native'], fixture)
    time.sleep(.65)
    if step['view'] in ('notice', 'workshop'):
        park_pointer(driver, fixture)


def observe(driver, image, vision, step, baseline, underlay):
    if step['view'] == 'notice':
        state = funded.read_native(driver)
        if not state['workshop_open'] or state['modal_state'] != 2:
            raise COMPACT.VisionError('Waiting for the original insufficient-credit notice')
        paint = read_notice(image, vision, underlay, state['energy']['1'])
        point = {'id': step['id'], 'native': state,
                 'paint': dict(paint, space=PAINT.spatial.VIEWPORT_SPACE, size=list(image.size))}
    else:
        point = funded.checkpoint(driver, image, vision, step, underlay)
    state = point['native']
    if funded.map_state(state) != funded.map_state(baseline):
        raise ProtocolError('Original declined Upgrade changed an observed world or design field')
    if state['workshop_open'] and state['draft'] != baseline['draft']:
        raise ProtocolError('Original declined Upgrade changed the selected Workshop design')
    return point


def read_notice(image, vision, underlay, available):
    caption = 'OPERATIONS DIRECTOR'
    frame_ink = {QUOTE.GREEN_OUTLINE}
    text_ink = {QUOTE.TEXT_INK}
    outline = funded.roster.dialog.dialog_outline(image, (139, 196, 660, 405))
    items = [
        element('notice', 'dialog', caption, funded.quote_shell(image, underlay, outline),
                'painted-difference'),
        element('notice-inset', 'frame', 'Dialog inset', outline, 'painted-outline', 'notice'),
        element('notice-heading', 'panel', 'Heading', bounds(image, (144, 205, 655, 234), frame_ink),
                'painted-frame', 'notice-inset'),
        funded.glyph(image, vision, 'notice-title', (298, 205, 504, 235), text_ink, 'notice-heading', caption),
        element('notice-portrait', 'image', 'Operations Director illustration',
                bounds(image, (145, 234, 349, 359), {QUOTE.PORTRAIT_OUTLINE}), 'painted-frame', 'notice-inset'),
        element('notice-body', 'panel', 'Upgrade price and reserve',
                bounds(image, (350, 234, 655, 315), frame_ink), 'painted-frame', 'notice-inset'),
    ]
    lines = []
    for index, top in enumerate((240, 257, 274, 291)):
        label = funded.glyph(image, vision, f'notice-line-{index}', (353, top, 649, top + 17),
                             text_ink, 'notice-body')
        label['label'] = label['label'].replace('}', ')')
        items.append(label)
        lines.append(label['label'])
    price = re.search(r'WOULD COST (\d+) ENERGY CREDITS', lines[2])
    reserve = re.search(r'ONLY (\d+) CREDITS IN RESERVE', lines[3])
    if (price is None or reserve is None or int(price[1]) != 40 or int(reserve[1]) != available
            or available >= int(price[1]) or 'LASER INFANTRY' not in lines[0] or 'LASER SQUAD' not in lines[1]):
        raise COMPACT.VisionError(f'Original compact insufficient Upgrade quote differs: {lines}')
    # Inspect the full response area below the illustration. The original
    # paints a single fill band with an OK label and no selectable rows.
    palette = PAINT.spatial.CONTROL_FILL
    rows = [y for y in range(356, 396) if image.getpixel((623, y)) in palette]
    if not rows or rows != list(range(rows[0], rows[-1] + 1)) or any(
        image.getpixel((623, y)) in QUOTE.CHOICE_HIGHLIGHT for y in rows
    ):
        raise COMPACT.VisionError('Original compact insufficient Upgrade does not show a single OK control')
    scope = (149, 357, 650, 396)
    button = bounds(image, scope, palette)
    if button[1::2] != [rows[0], rows[-1] + 1]:
        raise COMPACT.VisionError('Original compact insufficient Upgrade has another response in the notice')
    items.extend((
        element('notice-ok', 'button', 'OK', button, 'painted-control', 'notice-inset'),
        funded.glyph(image, vision, 'notice-ok-label', (384, 371, 415, 387),
                     {QUOTE.BLACK_INK}, 'notice-ok', 'OK'),
    ))
    return {'elements': items, 'cost_energy': int(price[1]), 'available_energy': int(reserve[1]), 'responses': ['OK']}


def capture(args, case, directory):
    spec = case['input']
    shared, prefix, funded_meta, large_meta = references(spec)
    with ExitStack() as cleanup:
        vision = COMPACT.MenuVision()
        cleanup.callback(vision.close)
        driver = COMPACT.small.start_small(args, directory)
        cleanup.callback(driver.close)
        desktop = COMPACT.small.device(driver)
        if desktop != {'current': shared['viewport'], 'maximum': shared['viewport']}:
            raise ProtocolError('Original insufficient Upgrade needs the declared physical viewport')
        source = individual.prepare_source(driver, spec['opening_energy_bonus'])
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = COMPACT.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        map_digest = sha256(terrain).hexdigest()
        if (source != large_meta['gaian_source'] or map_digest != funded_meta['map_sha256']
                or map_digest != large_meta['map_sha256'] or any(
                    driver.metadata[key] != funded_meta[key] or driver.metadata[key] != large_meta[key]
                    for key in ('executable_sha256', 'assets_sha256', 'engine_version')
                )):
            raise ProtocolError('Original insufficient Upgrade executable, map or low-credit source differs')
        COMPACT.small.launch_original(driver, shared['video_mode'])
        COMPACT.start_world(driver, vision, directory, shared['seed'])
        setup, underlay = prepare_unit(driver, vision, directory, shared, prefix)
        baseline = setup[-1]['native']
        trace = [*setup]
        for step in spec['steps']:
            execute(driver, step, trace[-1], shared)
            point = COMPACT.settle(driver, vision, directory / f'{step["id"]}.png',
                                   lambda image: observe(driver, image, vision, step, baseline, underlay))
            trace.append(point)
        if COMPACT.small.device(driver) != desktop:
            raise ProtocolError('Original insufficient Upgrade changed the physical viewport')
        metadata = dict(driver.metadata, contract=ALGORITHM, map_sha256=map_digest, gaian_source=source,
                        funded_reference_sha256=sha256(FUNDED.read_bytes()).hexdigest(),
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        output = {'desktop': desktop, 'matched_prefix': [row['id'] for row in prefix], 'trace': trace}
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the declared original compact insufficient Upgrade route')
    case, = request['cases']
    if case['algorithm'] != ALGORITHM:
        raise ProtocolError('Original compact insufficient Upgrade algorithm differs')
    digest = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='compact-workshop-upgrade-insufficient-', dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != digest:
        raise ProtocolError('Original compact insufficient Upgrade adapter changed during recording')
    write_response(dict(metadata, adapter_sha256=digest), [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
