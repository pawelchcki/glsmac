#!/usr/bin/env python3
"""Observe the original Hotseat Dogpile launcher, faction controls, and handoff."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_first_round_original as hotseat
from ui import classic_stock_scenario_original as stock
from ui import classic_stock_scenario_turn_original as turns
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile.json'
PREFIX = HERE / 'observations/smac-gog-classic-hotseat-first-round.json'
FILENAME = 'DOGPILE.SC'
FACTIONS = ('HUMAN HIVE', 'SPARTAN FEDERATION', "THE LORD'S BELIEVERS")
LEADERS = ('COLONEL SANTIAGO OF THE SPARTANS', 'CHAIRMAN YANG OF THE HIVE')
classic, faction, hud, landing, spatial = hotseat.classic, hotseat.faction, hotseat.hud, hotseat.landing, hotseat.spatial
editor, paint = stock.editor, stock.paint
PROMPT = (120, 164, 212)
FIELD_SELECTION = (100, 81, 63)


def restricted_roster(image, ocr, selected):
    rows = []
    for index, label in enumerate(FACTIONS):
        top = 659 + index * 19
        focus = editor.selection(image, index == selected, label, (810, top + 5))
        region = (483, top + 1, 815, top + 16)
        bounds = paint.bounds(image, region, {editor.BLACK})
        read = classic.masked_text(ocr, image, bounds, editor.BLACK).strip('_ ').replace('’', "'")
        if read != label:
            raise VisionError(f'original Dogpile faction row {index} reads {read!r}')
        rows.append({'label': label, 'selected': focus, 'name_bounds': bounds,
                     'epithet_bounds': paint.bounds(image, (819, top + 1, 1007, top + 16), {editor.BLACK}),
                     'bounds': paint.bounds(image, (481, top, 1008, top + 16),
                                            editor.SELECTED if focus else editor.NORMAL)})
    return {'view': 'scenario-roster', 'title': faction.title(ocr, image, (605, 628, 895, 646), 'CHOOSE A FACTION'),
            'frame': spatial.measure_modal_outline(image, (468, 617, 1024, 765)),
            'rows': rows, 'profile': faction.profile(image),
            'buttons': faction.footers(ocr, image, (482, 659, 836), 171, ('OTHER', 'OK', 'CANCEL'))}


def customization(image, ocr, draft, show_profile=True):
    rows = []
    values = (('NAME', 'TRACE' if draft else 'SANTIAGO'), ('FORMAL', 'SPARTAN FEDERATION'),
              ('NOUN', 'SPARTANS'), ('ADJECTIVE', 'SPARTAN'), ('TITLE', 'COLONEL'),
              ('DESCRIPTION', 'VIGILANT'), ('GENDER', 'FEMALE'))
    for index, (field, value) in enumerate(values):
        y = 552 + index * 23
        prompt_area = (347, y, 428, y + 19)
        glyphs = paint.bounds(image, prompt_area, {PROMPT})
        read = classic.masked_text(ocr, image, glyphs, PROMPT).replace(':', '').strip()
        if read != field:
            raise VisionError(f'original customization field {index} reads {read!r}')
        if index == 0 and draft:
            visible = stock.landing.caption(image, ocr, paint, (430, y, 479, y + 19), value, PROMPT)
            selection = None
        else:
            selection = paint.bounds(image, (431, y - 2, 595, y + 19), {FIELD_SELECTION})
            left, top, right, bottom = selection
            # The final letters touch the original selection edge in these two fields.
            alternate = {'FORMAL': 'SPARTAN FEDERATIOR', 'TITLE': 'COLONE'}.get(field)
            visible = hotseat.hq.text(image, ocr, (left, top + 2, right, bottom - 2), {editor.BLACK},
                                       value, alternate=alternate)
        rows.append({'label': field, 'label_bounds': glyphs, 'value': visible, 'selection': selection})
    profile = None
    if show_profile:
        profile = faction.profile(image)
    elif sum(image.getpixel((x, 50)) == spatial.FRAME_GREEN for x in range(50, 702)) > 500:
        raise VisionError('waiting for original Restore Defaults to hide the faction profile')
    return {'view': 'customize-faction',
            'title': faction.title(ocr, image, (572, 518, 792, 537), 'CUSTOMIZE YOUR FACTION'),
            'frame': paint.bounds(image, (335, 511, 1021, 763), {spatial.FRAME_GREEN}),
            'fields_frame': hud.frame(image, (341, 543, 1012, 719), editor.OUTLINE),
            'profile': profile, 'fields': rows,
            'buttons': faction.footers(ocr, image, (347, 569, 791), 215, ('RESTORE DEFAULTS', 'OK', 'CANCEL'))}


def draft_caret_phases(driver, ocr, directory, expected):
    phases = {}
    deadline = time.monotonic() + 25
    frame = directory / 'custom-name-caret.png'
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        with ocr.Image.open(frame) as screenshot:
            image = screenshot.convert('RGB')
        region = (479, 552, 486, 571)
        visible = any(image.getpixel((x, y)) == PROMPT
                      for x in range(region[0], region[2]) for y in range(region[1], region[3]))
        if visible not in phases and customization(image, ocr, True) == expected:
            phase = {'label': 'Name insertion caret', 'visible': visible}
            if visible:
                phase['bounds'] = paint.bounds(image, region, {PROMPT})
            frame.replace(directory / f'custom-name-caret-{int(visible)}.png')
            phases[visible] = phase
            if len(phases) == 2:
                return [phases[False], phases[True]]
        time.sleep(0.12)
    raise VisionError('original name field did not show both insertion caret phases')


def identity(image, ocr, leader, gender):
    selected = paint.bounds(image, (420, 682, 580, 719), {FIELD_SELECTION})
    left, top, right, bottom = selected
    return {'view': 'name', 'name': hotseat.ink(image, ocr, (left, top + 1, right, bottom - 1), leader,
                                                editor.BLACK),
            'name_selection_bounds': selected,
            'prompt': hotseat.ink(image, ocr, (349, 685, 460, 707), f'NAME ({gender}):', PROMPT),
            'title': faction.title(ocr, image, (550, 659, 812, 677), 'ENTER YOUR NAME'),
            'profile': faction.profile(image),
            'frame': spatial.measure_modal_outline(image, (329, 642, 1024, 765)),
            'field_outline': paint.bounds(image, (344, 677, 1013, 717), {editor.OUTLINE}),
            'buttons': faction.footers(ocr, image, (348, 569, 791), 215, ('CHANGE GENDER', 'OK', 'CANCEL'))}


def participants(image, ocr, count, add):
    offset = 0 if count == 1 else 10
    order = LEADERS[:1] if count == 1 else LEADERS[::-1]
    labels = [hotseat.ink(image, ocr, (196, 341 - offset + 21 * i, 825, 365 - offset + 21 * i), leader)
              for i, leader in enumerate(order)]
    options = []
    for index, name in enumerate(('NO', 'YES')):
        y = 413 + offset + 22 * index
        focus = editor.selection(image, index == int(add), name, (810, y + 6))
        text = hotseat.hq.text(image, ocr, (199, y + 2, 229, y + 17), {editor.BLACK}, name,
                               alternate='YOS' if name == 'YES' else None, scales=(4, 5, 6))
        options.append({'label': name, 'selected': focus, 'glyph_bounds': text['bounds'],
                        'bounds': paint.bounds(image, (196, y, 826, y + 20),
                                               editor.SELECTED if focus else editor.NORMAL)})
    return {'view': 'participants', 'frame': spatial.measure_modal_outline(image, (182, 254, 843, 514)),
            'title': hotseat.ink(image, ocr, (409, 271 - offset, 627, 295 - offset), 'HOTSEAT/EMAIL GAME'),
            'heading': hotseat.ink(image, ocr, (195, 302 - offset, 826, 325 - offset),
                                   'HUMAN-CONTROLLED FACTIONS CURRENTLY IN GAME:'),
            'prompt': hotseat.ink(image, ocr, (195, 380 + offset, 825, 407 + offset),
                                  'DO YOU WISH TO ADD ANOTHER HUMAN PLAYER TO THIS GAME?'),
            'leaders': labels, 'choices': options,
            'buttons': [hotseat.modal_button(image, ocr, label, region) for label, region in (
                ('OK', (196, 464 + offset, 509, 486 + offset)), ('CANCEL', (513, 464 + offset, 825, 486 + offset)),
            )]}


def details(image, ocr, briefing):
    left, top, right, bottom = (268, 305, 754, 425) if briefing else (180, 265, 846, 351)
    lines = stock.rows_of_text(image, (left, top, right, bottom))
    if len(lines) != (6 if briefing else 4):
        raise VisionError('waiting for all original Dogpile dialog lines')
    first = paint.text(image, lines[0], editor.BLUE, ocr)
    if briefing:
        if '2251' not in first:
            raise VisionError('waiting for the original scenario year in its briefing')
        result = {'view': 'briefing', 'title': editor.label(image, ocr, (401, 258, 622, 279), 'DOGPILE ON THE HIVE'),
                  'frame': hud.frame(image, (260, 284, 762, 478), editor.OUTLINE),
                  'ok': editor.button(image, ocr, (268, 478, 754, 503), (488, 482, 534, 500), 'OK')}
    else:
        if 'SANTIAGO' not in first or 'VENDETTA' not in first:
            raise VisionError('waiting for the original Spartan Vendetta alert')
        if any(sum(image.getpixel((x, y)) == editor.OUTLINE for x in range(178, 849)) < 630 for y in (267, 355)):
            raise VisionError('waiting for the original Vendetta text frame')
        result = {'view': 'vendetta', 'frame': paint.bounds(image, (177, 267, 850, 356), {editor.OUTLINE}),
                  'ok': editor.button(image, ocr, (179, 360, 843, 384), (490, 364, 532, 381), 'OK'),
                  'year': turns.caption(image, ocr, (785, 724, 900, 741), 'MISSION YEAR 2251', hud.TEAL_TEXT)}
    result['text_bounds'] = [paint.bounds(image, row, {editor.BLUE}) for row in lines]
    return result


def map_guide(image, ocr):
    panel = landing.read_tour(image, ocr, paint)
    home_text = paint.text(image, (23, 592, 475, 616), editor.BLUE, ocr)
    active_text = paint.text(image, (23, 615, 475, 635), editor.BLUE, ocr)
    if 'DISCIPLINE TUBES' not in home_text or 'PROBE TEAM' not in active_text:
        raise VisionError('waiting for the original Dogpile Probe Team tutorial')
    pixels = image.load()
    connector = []
    for y in range(307, 550):
        estimate = round(250 + (548 - y) * 1.15)
        connector.extend((x, y) for x in range(estimate - 12, estimate + 13)
                         if pixels[x, y] == (116, 192, 160))
    if len(connector) < 450:
        raise VisionError('waiting for the original Dogpile tutorial connector')
    xs, ys = zip(*connector, strict=True)
    return {'view': 'map-guide', 'frame': paint.bounds(image, (8, 554, 493, 757), {editor.OUTLINE}),
            'connector_bounds': [min(xs), min(ys), max(xs) + 1, max(ys) + 1], **panel}


def active_hive_map(image, ocr):
    ui = hotseat.map_chrome(image, ocr, False)
    unit_name = hotseat.hq.text(image, ocr, (31, 637, 115, 654), {hud.GREEN_TEXT}, 'PROBE TEAM', alternate='PROHE TEAM')
    labels = []
    for label, box, color, alternate in (
        ('THE HAND OF GOD', (230, 6, 350, 23), (224, 156, 28), None),
        ('PLEX ANTHILL', (732, 54, 809, 71), (0, 97, 235), None),
        ('DEEP PASSAGES', (235, 155, 352, 174), (0, 97, 235), None),
        ('WORKING MAN HOLD', (470, 181, 584, 199), (0, 97, 235), None),
        ('THE HIVE', (685, 223, 750, 242), (0, 97, 235), None),
        ('FACTORY MAZE', (191, 320, 284, 336), (0, 97, 235), 'FACTOR MAZE'),
        ('DISCIPLINE TUBES', (475, 323, 583, 342), (0, 97, 235), None),
        ("WORKER'S NEST", (674, 425, 769, 440), (0, 97, 235), None),
        ('IRONHOLM', (302, 521, 371, 538), (137, 166, 166), 'IRONHOLM _'),
    ):
        labels.append(hotseat.hq.text(image, ocr, box, {color}, label, alternate=alternate))
    return {'view': 'first-hive-map', 'hud': ui, 'visible_base_labels': labels,
            'campaign': turns.campaign(image, ocr, 2251, 449), 'unit_name': unit_name,
            'unit_home': turns.caption(image, ocr, (12, 681, 125, 696), 'DISCIPLINE TUBES'),
            'unit_moves': turns.caption(image, ocr, (12, 695, 100, 710), 'MOVES: 2'),
            'unit_orders': turns.caption(image, ocr, (12, 709, 104, 724), 'NO ORDERS'),
            'tile': turns.caption(image, ocr, (180, 677, 237, 698), '(20,42)')}


def capture(driver, ocr, directory, config):
    source = driver.executable.parent / 'scenarios' / config['asset']
    if hashlib.sha256(source.read_bytes()).hexdigest() != config['asset_sha256']:
        raise ProtocolError('unsupported original Dogpile file version')
    previous = read_json(hotseat.CASES)
    expected = validate_observations(read_json(PREFIX), previous)[config['prefix']]['trace'][:4]
    path = previous['cases'][0]['input']['steps'][:4]
    driver.start()
    for step, recorded in zip(path, expected, strict=True):
        if 'click' in step:
            driver.click(*step['click'])
        point = landing.settled(driver, ocr, directory / f"prior-{step['id']}.png",
                                lambda image: hotseat.read_view(image, ocr, step))
        if canonical({'id': step['id'], 'view': step['view'], **point}) != canonical(recorded):
            raise ProtocolError('fresh Dogpile run differs from the verified original Hotseat opening')
    trace = []

    def observe(identity, reader):
        locations = landing.settled(driver, ocr, directory / f'{identity}.png', reader)
        trace.append({'id': identity, 'locations': locations})
        return locations

    def picker(identity, view, labels, index, filename=None):
        if view == 'stock':
            locations = stock.selector_with_filename(driver, ocr, directory, view, labels, index, filename)
            trace.append({'id': identity, 'locations': locations})
            return locations
        return observe(identity, lambda image: stock.picker(image, ocr, view, labels, index, filename))

    original_menu = expected[-1]['paint']['buttons']
    if original_menu[1]['label'] != 'MULTIPLAYER SCENARIO':
        raise ProtocolError('missing original Multiplayer Scenario option')
    stock.click(driver, original_menu[1]['plate_bounds'], (828, 663))
    root = picker('scenario-load', 'root', ('..', stock.STOCK_FOLDER), 0)
    stock.click(driver, root['rows'][1]['bounds'], (465, 225), double=True)
    dirs = picker('stock-scenario-folders', 'stock', ('..', *stock.DIRECTORIES), 1, '1EXPLORE')
    target, = [row for row in dirs['rows'] if row['label'] == 'MP--2 PLAYERA']
    stock.click(driver, target['bounds'], (441, 357), double=True)
    file_view = picker('dogpile-selected', 'dogpile', ('..', FILENAME), 1, FILENAME)
    stock.click(driver, file_view['ok']['bounds'], (445, 521))
    difficulty = observe('difficulty', lambda image: hotseat.read_view(image, ocr, {'view': 'difficulty'}))
    stock.click(driver, difficulty['paint']['buttons'][0]['plate_bounds'], (831, 363))
    roster = observe('scenario-factions', lambda image: restricted_roster(image, ocr, 1))
    stock.click(driver, roster['buttons'][0]['plate_bounds'], (565, 739))
    custom = observe('customize-defaults', lambda image: customization(image, ocr, False))
    subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '80', 'TRACE'], env=driver.env, check=True, timeout=10)
    draft = observe('custom-name-draft', lambda image: customization(image, ocr, True))
    draft['caret_phases'] = draft_caret_phases(
        driver, ocr, directory, {key: value for key, value in draft.items() if key not in ('space', 'size')})
    stock.click(driver, draft['buttons'][0]['plate_bounds'], (453, 738))
    restored = observe('custom-restored', lambda image: customization(image, ocr, False, False))
    if restored['fields'] != custom['fields']:
        raise ProtocolError('original Restore Defaults did not restore the seven faction fields')
    stock.click(driver, custom['buttons'][2]['plate_bounds'], (901, 738))
    recovered = observe('custom-canceled', lambda image: restricted_roster(image, ocr, 1))
    if recovered != roster:
        raise ProtocolError('original customization Cancel did not restore the scenario roster')
    stock.click(driver, recovered['buttons'][1]['plate_bounds'], (742, 739))
    name = observe('santiago-name', lambda image: identity(image, ocr, 'SANTIAGO', 'FEMALE'))
    stock.click(driver, name['buttons'][1]['plate_bounds'], (676, 738))
    one = observe('one-human', lambda image: participants(image, ocr, 1, False))
    stock.click(driver, one['choices'][1]['bounds'], (240, 446))
    select = observe('add-human', lambda image: participants(image, ocr, 1, True))
    stock.click(driver, select['buttons'][0]['bounds'], (355, 475))
    second = observe('second-human-roster', lambda image: restricted_roster(image, ocr, 1))
    stock.click(driver, second['rows'][0]['bounds'], (618, 667))
    hive = observe('hive-selected', lambda image: restricted_roster(image, ocr, 0))
    stock.click(driver, hive['buttons'][1]['plate_bounds'], (742, 739))
    name = observe('yang-name', lambda image: identity(image, ocr, 'YANG', 'MALE'))
    stock.click(driver, name['buttons'][1]['plate_bounds'], (676, 738))
    seats = observe('two-humans', lambda image: participants(image, ocr, 2, False))
    stock.click(driver, seats['buttons'][0]['bounds'], (352, 485))
    briefing = observe('hive-briefing', lambda image: details(image, ocr, True))
    stock.click(driver, briefing['ok']['bounds'], (510, 491))
    handoff = observe('covered-hive-handoff', lambda image: hotseat.handoff(image, ocr, 'hive', 0))
    stock.click(driver, handoff['buttons'][1]['bounds'], (680, 484))
    overlays = observe('first-hive-turn', lambda image: {'vendetta': details(image, ocr, False),
                                                        'welcome': map_guide(image, ocr)})
    stock.click(driver, overlays['vendetta']['ok']['bounds'], (510, 370))
    welcome = observe('tour-guide-alone', lambda image: map_guide(image, ocr))
    stock.click(driver, welcome['buttons'][1]['plate_bounds'], (360, 735))
    observe('hive-map-ready', lambda image: active_hive_map(image, ocr))
    return {'prefix': config['prefix'], 'prefix_checkpoints': len(expected), 'size': config['viewport'],
            'space': spatial.VIEWPORT_SPACE, 'scenario_sha256': config['asset_sha256'], 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original Dogpile scenario case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-hotseat-dogpile-', dir=args.artifacts))
    print(f'Private original Dogpile captures: {directory}', file=sys.stderr, flush=True)
    modules = (hotseat, stock, turns, classic, faction, hud, landing, spatial, editor, paint,
               hotseat.multiplayer, hotseat.multiplayer_geometry, stock.files)
    sources = {Path(__file__), CASES, hotseat.CASES, PREFIX, *(Path(module.__file__) for module in modules)}
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sorted(sources))).hexdigest()
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        output = capture(driver, ocr, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
