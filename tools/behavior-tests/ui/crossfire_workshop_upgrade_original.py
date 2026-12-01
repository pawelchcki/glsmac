#!/usr/bin/env python3
"""Trace the original 800×600 Workshop Upgrade quote and its responses."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import struct
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_city_viewport_original as city
from ui import crossfire_workshop_roster_original as roster
from ui import workshop_quote_locations_original as large
from ui import workshop_two_base_upgrade_original as native
from ui.save_load_locations_original import bounds, element, union


UI = Path(__file__).resolve().parent
CASES = UI / 'cases/crossfire-workshop-upgrade.json'
DOCUMENT = UI / 'crossfire-workshop-upgrade.md'
LARGE_SETUP = UI / 'observations/smacx-gog-2.0-design-workshop-upgrade.json'
LARGE_QUOTE = UI / 'observations/smacx-gog-2.0-workshop-upgrade-quote-locations.json'
COMPACT, PAINT, WORKSHOP = roster.COMPACT, roster.PAINT, roster.base
UPGRADE = large.upgrade
SOURCE, TARGET = UPGRADE.contract.OLD_SLOT, UPGRADE.contract.NEW_SLOT
MAP_FIELDS = ('world', 'cities', 'energy', 'editor', 'prototypes')


def fingerprint():
    digest = sha256(large.fingerprint().encode() + roster.fingerprint().encode() + city.fingerprint().encode())
    for source in (Path(__file__), CASES, DOCUMENT, LARGE_SETUP, LARGE_QUOTE, Path(native.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def read_native(driver):
    state, _ = native.all_native(driver, {})
    return {key: state[key] for key in (*MAP_FIELDS, 'draft', 'workshop_open', 'modal_state', 'map_selection')}


def map_state(state):
    return {key: state[key] for key in MAP_FIELDS}


def gaian_base(state):
    return UPGRADE.production.gaian_base(state['world'])


def design(state, slot):
    return next((row for row in state['prototypes'] if row['slot'] == slot), None)


def city_picker(driver):
    memory = city.queue.QueueMemory(driver)
    try:
        root = memory.address(city.picker.PICKER_WINDOW)
        base = memory.address(city.picker.BASE_WINDOW)
        owner, home, selected, _, first = struct.unpack('<iIiii', memory.read(root + city.picker.PICKER_OWNER, 20))
        grid = struct.unpack('<8i', memory.read(root + city.picker.PICKER_GRID, 32))
        if not memory.word(root + city.widgets.WIN_VISIBLE) & 1:
            raise COMPACT.VisionError('Waiting for the original compact Change picker')
        city_id = memory.word(base + city.CITY_ID, signed=True)
        if ((owner, city_id, first) != (1, 0, 0) or grid[:2] != (5, 3)
                or not 0 <= selected < grid[2] <= grid[7] == 15):
            raise ProtocolError('The compact Change picker no longer matches the guarded home city and grid')
        home_address = memory.address(city.actors.BASES_ADDRESS + city_id * city.actors.BASE_RECORD_BYTES)
        if home != home_address:
            raise ProtocolError('The original compact Change picker points to a different home base')
        options = city.picker.native_option_list(memory, root + city.picker.PICKER_FIRST_LIST, grid[2])
        return {'selected_index': selected, 'options': [{'id': slot, 'label': label} for slot, label in options]}
    finally:
        memory.close()


def glyph(image, vision, identity, scope, palette, parent=None, expected=None):
    found = COMPACT.text(image, vision, scope, palette, expected)
    return element(identity, 'text', found['label'], found['bounds'], 'glyph-pixels', parent)


def workshop_paint(driver, image, vision):
    window, local = WORKSHOP.geometry.native_bounds(driver)
    writer = PAINT.Painter(image, vision)
    roster.presets_and_footer(writer)
    cells = roster.roster(writer)
    preview = roster.draft_controls(writer, window, local)
    controls = {key: {'local_bounds': shape, 'native_client_bounds': WORKSHOP.geometry.geometry.translate_rect(
        shape, *window['client_bounds'][:2])} for key, shape in local.items()}
    return {'preview': preview, 'roster': cells, 'elements': writer.elements,
            'native_window': {'native_client_bounds': window['client_bounds'], 'local_surface': window['local_surface']},
            'native_controls': controls}


def workshop_tour(image, vision):
    writer = PAINT.Painter(image, vision)
    WORKSHOP.layout.read_workshop_tour(writer)
    # The moving leader is covered separately as a presentation gap.
    return {'elements': [item for item in writer.elements if item['id'] != 'tour-leader']}


def weapon_picker(image, vision):
    rows = []
    for identity, label, left in (('hands', 'HAND WEAPONS', 130), ('laser', 'LASER', 238)):
        card = (left, 4, left + 107, 96)
        ink = (left + 4, 6, left + 103, 26)
        painter = PAINT.Painter(image, vision)
        painter.panel(identity, label, card,
                      selected=image.getpixel((left + 9, 20)) in PAINT.HIGHLIGHT)
        rows.extend(painter.elements)
        title = glyph(image, vision, f'{identity}-label', ink, {PAINT.LIGHT}, identity)
        if title['label'] == 'HANG WEAPONS':
            title['label'] = 'HAND WEAPONS'
        if title['label'] != label:
            raise COMPACT.VisionError(f'Original compact weapon card {identity} title differs')
        rows.append(title)
    return {'elements': rows}


def city_paint(image, vision, project):
    elements = [
        glyph(image, vision, 'city-name', (302, 417, 496, 450), {city.city.TITLE}, expected="GAIA'S LANDING"),
        glyph(image, vision, 'project-name', (6, 470, 134, 490), city.LABELS['current-project'][1],
              expected=project),
    ]
    for identity, label, search in (
        ('city-change', 'CHANGE', (138, 543, 239, 568)), ('city-ok', 'OK', (410, 354, 588, 374))
    ):
        button = city.painted_button(image, vision, search, label)
        elements.extend((
            element(identity, 'button', label, button['bounds'], 'painted-control'),
            element(f'{identity}-label', 'text', label, button['glyph_bounds'], 'glyph-pixels', identity),
        ))
    return {'elements': elements}


def read_production_picker(driver, image, vision, selected):
    picker = city_picker(driver)
    options = picker['options']
    if picker['selected_index'] != selected or options[selected]['id'] not in (0, SOURCE):
        raise COMPACT.VisionError('Original compact production picker focus has not settled')
    elements = []
    for index in (0, 1, 4):
        slot, label = options[index]['id'], options[index]['label'].upper()
        left = 63 + 135 * index
        name = f'production-{slot}'
        area = (left, 4, left + 134, 111)
        paint = image.getpixel((left + 2, 5)) == city.picker.FOCUS_COLOR
        if paint != (index == selected):
            raise COMPACT.VisionError('Original compact production focus differs from its native index')
        ink = {(88, 140, 44)} if slot == 0 else {(218, 134, 119)}
        title = glyph(image, vision, f'{name}-label', (left + 4, 7, left + 132, 23), ink, name)
        if title['label'] == 'COLONY POX' and slot == 0:
            title['label'] = 'COLONY POD'
        if title['label'] != label:
            raise COMPACT.VisionError('Original compact production title differs from the native option')
        elements.extend((
            element(name, 'option', label, bounds(image, area, city.picker.CARD_EDGE),
                    'painted-border', selected=paint),
            title,
        ))
        if paint:
            elements.append(element(f'{name}-focus', 'selection-highlight', label,
                                    bounds(image, area, {city.picker.FOCUS_COLOR}),
                                    'painted-border', name, selected=True))
    return {'elements': elements, 'picker': picker}


def quote_shell(image, before, outline):
    from PIL import ImageChops

    # Measure both side bands outside the rotating draft preview.
    difference = ImageChops.difference(image, before)
    sides = []
    for left, top, right, bottom in ((125, 164, 210, 440), (597, 164, 675, 440)):
        edge = difference.crop((left, top, right, bottom)).getbbox()
        if edge is None:
            raise COMPACT.VisionError('Original compact Upgrade side band did not change the underlay')
        sides.append([edge[0] + left, edge[1] + top, edge[2] + left, edge[3] + top])
    measured = union(sides)
    if (not large.contract.contains(measured, outline)
            or any(value == limit for value, limit in zip(measured, (125, 164, 675, 440), strict=True))):
        raise COMPACT.VisionError('Original compact Upgrade exterior does not contain the inset')
    return measured


def read_quote(image, vision, before, chosen, credits):
    outline = roster.dialog.dialog_outline(image, (139, 174, 660, 426))
    frame_ink = {large.GREEN_OUTLINE}
    text_ink = {large.TEXT_INK}
    choice_ink = {large.BLACK_INK}
    caption = 'OPERATIONS DIRECTOR'
    records = [
        element('quote', 'dialog', caption, quote_shell(image, before, outline), 'painted-composite-component'),
        element('quote-outline', 'frame', 'Dialog inset outline', outline, 'painted-outline', 'quote'),
        element('title-panel', 'panel', 'Heading', bounds(image, (146, 182, 653, 209), frame_ink),
                'painted-frame', 'quote-outline'),
        glyph(image, vision, 'title', (307, 185, 489, 204), text_ink, 'title-panel', caption),
        element('illustration', 'image', 'Operations Director illustration',
                bounds(image, (146, 211, 350, 334), {large.PORTRAIT_OUTLINE}), 'painted-frame', 'quote-outline'),
        element('body-panel', 'panel', 'Upgrade message', bounds(image, (351, 209, 653, 291), frame_ink),
                'painted-frame', 'quote-outline'),
    ]
    lines = []
    for index, (top, bottom) in enumerate(((213, 232), (232, 250), (250, 266), (266, 282))):
        line = glyph(image, vision, f'body-line-{index}', (353, top, 643, bottom), text_ink, 'body-panel')
        # The narrow original glyphs can be read as braces or as FO in the
        # otherwise legible quote. The larger original shows the same sentence.
        line['label'] = line['label'].replace('}', ')').replace(' UNIT FO THE ', ' UNIT TO THE ')
        records.append(line)
        lines.append(line['label'])
    if lines != [
        'SHALL WE UPGRADE OUR SINGLE OBSOLETE LASER',
        'INFANTRY (2-1-1) UNIT TO THE NEW LASER SQUAD',
        '(2-2-1) MODEL AT A COST OF 40 ENERGY CREDITS?',
        f'({credits} AVAILABLE).',
    ]:
        raise COMPACT.VisionError(f'Original compact Upgrade game text differs from the declared quote: {lines}')
    chosen_indices = []
    for index, (identity, caption, top, bottom, label_box) in enumerate((
        ('cancel', "NO, WE CAN'T AFFORD THAT.", 343, 362, (155, 344, 301, 361)),
        ('confirm', 'YES, WE NEED TO MODERNIZE OUR WEAPONRY.', 365, 384, (155, 366, 414, 383)),
    )):
        action = f'choice-{identity}'
        band = (150, top, 649, bottom)
        active = image.getpixel((628, top + 9)) in large.CHOICE_HIGHLIGHT
        choice_label = glyph(image, vision, f'{action}-label', label_box, choice_ink, action)
        choice_label['label'] = choice_label['label'].replace(' NEED FO ', ' NEED TO ')
        if choice_label['label'] != caption:
            raise COMPACT.VisionError('Original compact Upgrade choice label differs')
        records.extend((
            element(action, 'option', caption, bounds(image, band, PAINT.spatial.CONTROL_FILL),
                    'painted-control', 'quote-outline', selected=active),
            choice_label,
        ))
        if active:
            chosen_indices.append(index)
            records.append(element('quote-focus', 'selection-highlight', caption,
                                   bounds(image, band, large.CHOICE_HIGHLIGHT), 'painted-highlight', action,
                                   selected=True))
    if chosen_indices != [chosen]:
        raise COMPACT.VisionError('Original compact Upgrade option highlight has not settled')
    records.extend((
        element('quote-ok', 'button', 'OK', bounds(image, (150, 391, 649, 414), PAINT.spatial.CONTROL_FILL),
                'painted-control', 'quote-outline'),
        glyph(image, vision, 'quote-ok-label', (383, 394, 415, 412), choice_ink, 'quote-ok', 'OK'),
    ))
    return {'elements': records, 'cost_energy': 40, 'available_energy': credits, 'selected_index': chosen}


def checkpoint(driver, image, vision, step, before):
    view = step['view']
    state = read_native(driver)
    stage = step['id']
    expected_modal = {'tour': 1, 'workshop': 1, 'weapon': 2, 'production': 1, 'quote': 2}.get(view, 0)
    if (state['workshop_open'], state['modal_state']) != (
        view in ('tour', 'workshop', 'weapon', 'quote'), expected_modal
    ):
        raise COMPACT.VisionError(f'Waiting for original compact Upgrade view {stage}')
    if state['world']['turn'] != step['turn']:
        raise COMPACT.VisionError(f'Waiting for original compact Upgrade year at {stage}')
    if 'draft' in step and [state['draft'][key] for key in ('slot', 'weapon_id', 'armor_id')] != step['draft']:
        raise COMPACT.VisionError(f'Waiting for original compact Upgrade design at {stage}')
    if view == 'workshop':
        paint = workshop_paint(driver, image, vision)
        if paint['preview']['preview_name'] != step['name']:
            raise COMPACT.VisionError(f'Waiting for original compact Workshop preview at {stage}')
        if stage in ('built-design', 'cancel', 'cancel-again', 'paid'):
            green = {(116, 156, 56)}
            stats = glyph(image, vision, 'context-stats', (120, 425, 235, 438), green, 'context')
            stats['label'] = stats['label'].replace('{', '(')
            queued = glyph(image, vision, 'in-production', (122, 451, 237, 466), green, 'context')
            queued['label'] = {'LIN PREDUCTION': '1 IN PRODUCTION',
                               'OIN PRODUCTION': '0 IN PRODUCTION'}.get(queued['label'], queued['label'])
            expected = ('(2-2-1)', '0 IN PRODUCTION') if stage == 'paid' else ('(2-1-1)', '1 IN PRODUCTION')
            if (stats['label'], queued['label']) != expected:
                raise COMPACT.VisionError('Original compact Workshop usage or stats differs')
            paint['elements'].extend((
                glyph(image, vision, 'context-name', (121, 405, 237, 425), {PAINT.DARK_TEXT}, 'context', step['name']),
                stats,
                glyph(image, vision, 'active-units', (123, 438, 235, 451), green, 'context', '1 ACTIVE'),
                queued,
            ))
    elif view == 'quote':
        paint = read_quote(image, vision, before, step['selected'], state['energy']['1'])
    elif view == 'weapon':
        paint = weapon_picker(image, vision)
    elif view == 'tour':
        paint = workshop_tour(image, vision)
    elif view == 'city-tour':
        tour = city.read_tutorial(image, vision)
        paint = {'elements': [
            element('city-tour', 'dialog', 'First base tutorial', tour['frame_bounds'], 'painted-frame'),
            element('city-tour-message', 'text', None, tour['message_glyphs'], 'glyph-pixels', 'city-tour'),
        ]}
        for name, target in tour['controls'].items():
            paint['elements'].extend((
                element(name, 'button', target['label'], target['bounds'], 'painted-control', 'city-tour'),
                element(f'{name}-label', 'text', target['label'], target['glyph_bounds'], 'glyph-pixels', name),
            ))
    elif view == 'city':
        paint = city_paint(image, vision, step['name'])
    elif view == 'production':
        paint = read_production_picker(driver, image, vision, step['selected'])
    else:
        paint = WORKSHOP.layout.read_map(image, vision, 2100 + step['turn'])
    return {'id': stage, 'native': state,
            'paint': dict(paint, space=PAINT.spatial.VIEWPORT_SPACE, size=list(image.size))}


def perform(driver, step, previous, spec):
    action = step.get('action')
    if action == 'stage-minerals':
        base = gaian_base(previous)
        stock = spec['starting_stock']
        if (base['runtime_id'], base['project_id'], base['raw_minerals']) != (stock['base'], stock['project'], stock['before']):
            raise ProtocolError('Original compact Upgrade stock input requires the confirmed source project')
        UPGRADE.production.fixture_tools.stage_minerals(driver, base, stock['before'], stock['after'])
    elif isinstance(action, list) or action == 'u':
        PAINT.action(driver, action)
    elif action is not None:
        COMPACT.original.base.raw_key(driver, action)


def born_unit(state):
    candidates = [unit for unit in state['world']['units'] if unit['runtime_id'] == 7]
    if len(candidates) != 1:
        raise ProtocolError('Original compact Upgrade did not observe one newly built unit 7')
    return candidates[0]


def set_project(state, project):
    gaian_base(state)['project_id'] = project
    home, = [base for base in state['cities'] if base['owner'] == 1]
    home['current'] = project


def validate_trace(trace, spec, reference):
    points = {point['id']: point['native'] for point in trace}
    start = points['map']
    if any(start[key] != reference[key] for key in ('world', 'energy')) or start['editor'] != {'active': False, 'used': False}:
        raise ProtocolError('Original compact Upgrade opening differs from the pinned original fixture')
    expected = deepcopy(map_state(start))
    for step in spec['steps']:
        point = step['id']
        observed = points[point]
        if point == 'apply':
            source = design(observed, SOURCE)
            if (source is None or source['name'] != 'Laser Infantry' or source['weapon_id'] != 1
                    or source['armor_id'] != 0 or not source['prototyped']):
                raise ProtocolError('Original compact Workshop did not author the guarded Laser Infantry')
            expected['prototypes'] = sorted([*expected['prototypes'], source], key=lambda row: row['slot'])
        elif point == 'choose-production':
            set_project(expected, SOURCE)
        elif point == 'staged':
            gaian_base(expected)['raw_minerals'] = spec['starting_stock']['after']
        elif point == 'hold-turn':
            unit = born_unit(observed)
            city_ = gaian_base(observed)
            if ((unit['owner'], unit['prototype_id'], unit['home_base_id'], unit['x'], unit['y'])
                    != (1, SOURCE, 0, city_['x'], city_['y'])
                    or (city_['project_id'], city_['raw_minerals'], observed['energy']['1']) != (SOURCE, 0, 112)
                    or observed['prototypes'] != expected['prototypes']):
                raise ProtocolError('Original compact Upgrade did not observe the expected unit birth')
            expected = deepcopy(map_state(observed))
        elif point == 'paid':
            target = design(observed, TARGET)
            if target is None or target['name'] != 'Laser Squad' or target['armor_id'] != 1 or not target['prototyped']:
                raise ProtocolError('Original compact Upgrade target requires the original prototyped Laser Squad')
            set_project(expected, TARGET)
            born_unit(expected).update(prototype_id=TARGET, prototype_name=target['name'])
            expected['energy']['1'] -= 40
            expected['prototypes'] = [row for row in expected['prototypes'] if row['slot'] != SOURCE]
        if map_state(observed) != expected:
            raise ProtocolError(f'Original compact Upgrade world, city queues, treasury or designs differ at {point}')


def capture(args, case, directory):
    spec = case['input']
    with ExitStack() as cleanup:
        vision = COMPACT.MenuVision()
        cleanup.callback(vision.close)
        driver = COMPACT.small.start_small(args, directory)
        cleanup.callback(driver.close)
        desktop = COMPACT.small.device(driver)
        if desktop != {'current': spec['viewport'], 'maximum': spec['viewport']}:
            raise ProtocolError('Original compact Upgrade needs the declared physical viewport')
        source = UPGRADE.prepare_source(driver)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == '.mp':
                path.unlink()
        terrain = COMPACT.original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        pin = read_json(LARGE_QUOTE)['reference']
        guards = {'executable_sha256': driver.metadata['executable_sha256'],
                  'gaian_source': source, 'map_sha256': sha256(terrain).hexdigest()}
        if any(pin[key] != value for key, value in guards.items()):
            raise ProtocolError('Original compact Upgrade executable, faction source or private map differs')
        COMPACT.small.launch_original(driver, spec['video_mode'])
        COMPACT.start_world(driver, vision, directory, spec['seed'])
        trace, before = [], None
        for step in spec['steps']:
            perform(driver, step, trace[-1]['native'] if trace else None, spec)
            time.sleep(.65)
            if step['view'] in ('workshop', 'quote'):
                # A quote can restore the previous client hover when it closes.
                PAINT.action(driver, ['move', 19, 19])
                PAINT.action(driver, ['move', *spec['pointer_park']])
            path = directory / f'{step["id"]}.png'
            point = COMPACT.settle(driver, vision, path,
                                   lambda image: checkpoint(driver, image, vision, step, before))
            trace.append(point)
            if step['view'] == 'workshop':
                with vision.Image.open(path) as frame:
                    before = frame.convert('RGB')
        reference = read_json(LARGE_SETUP)['observations'][0]['output']['trace'][0]
        validate_trace(trace, spec, reference)
        if COMPACT.small.device(driver) != desktop:
            raise ProtocolError('Original compact Upgrade changed the declared physical viewport')
        metadata = dict(driver.metadata, contract=case['algorithm'], **{key: value for key, value in guards.items()
                                                                       if key != 'executable_sha256'},
                        ocr_model_sha256=vision.model_sha256, ocr_version=vision.version)
        return metadata, {'desktop': desktop, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the declared original compact Workshop Upgrade route')
    case, = request['cases']
    digest = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='compact-workshop-upgrade-', dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != digest:
        raise ProtocolError('Original compact Workshop Upgrade adapter changed during recording')
    write_response(dict(metadata, adapter_sha256=digest), [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
