#!/usr/bin/env python3
"""Observe a real Deirdre election and the original Governor Council interval."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_charter_vote_original as charter
from ui import planetary_council_cooldown_original as recall
from ui import planetary_council_elapsed_original as elapsed
from ui import planetary_global_trade_vote_original as trade
from ui import planetary_governor_cooldown_contract as contract
from ui import planetary_supreme_leader_success_original as editor
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = trade.ORIGINAL, trade.LIVE, trade.DIP, trade.council, trade.vote
governor, stock = elapsed.governor, elapsed.stock
BLUE = (164, 176, 232)
GREEN = (16, 228, 0)
POPULATION = 3
RESULT_SEATS = ('morgan', 'yang', 'zakharov', 'deirdre', 'santiago', 'miriam', 'lal')
FRAME_COLUMNS = ((149, 251), (251, 351), (351, 451), (451, 573), (573, 673), (673, 773), (773, 873))


def fingerprint():
    digest = hashlib.sha256((elapsed.fingerprint() + editor.fingerprint() + charter.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, recall.contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def picker_paint(image, ocr, selected):
    title = vote.painted_text(image, ocr, (416, 255, 608, 280), (92, 124, 188), 'ELIGIBLE CANDIDATES')
    rows = []
    for index, expected in enumerate(('ABSTAIN', 'DEIRDRE', 'LAL')):
        y = 409 + 22 * index
        bounds = council.locate(image, (180, y, 841, y + 22), spatial.CONTROL_FILL)
        x, top, _, bottom = bounds
        area = (x + 2, top + 2, x + 150, bottom - 2)
        label = DIP.labels.read_label(DIP.labels.label_mask(image, area, (0, 0, 0), ocr), ocr)
        highlighted = image.getpixel((785, top + 6)) in DIP.SELECTION_FACE
        if label != expected or highlighted != (index == selected):
            raise VisionError(f'Original three-row Governor candidate or selection differs: {label}')
        rows.append({'label': label, 'bounds': bounds, 'highlighted': highlighted,
                     'glyph_bounds': council.locate(image, area, {(0, 0, 0)})})
    buttons = {'ok': council.button_paint(image, ocr, (181, 487, 510, 514), 'OK'),
               'cancel': council.button_paint(image, ocr, (510, 487, 841, 514), 'CANCEL')}
    return {'title': title, 'rows': rows, 'buttons': buttons}


def seat_art(image, ocr, name, rect, tall):
    left, top, right, _ = rect
    title_y = top + (147 if tall else 117)
    title = elapsed.contract.SEAT_TITLES[name]
    return {
        'id': name, 'bounds': rect,
        'title': vote.painted_text(image, ocr, (left + 4, title_y, right - 3, title_y + 15), vote.CYAN, title),
        'surname': vote.painted_text(image, ocr, (left + 4, title_y + 13, right - 3, title_y + 29),
                                    vote.CYAN, name.upper()),
        'portrait': spatial.measure_bounds(image, (left + 2, top + 1, right - 2, title_y - 1), lambda c: max(c) > 30),
        'emblem': spatial.measure_bounds(image, (left + 4, title_y + 37, right - 4, title_y + 105),
                                         lambda c: max(c) > 40),
    }


def election_seats(image, ocr, result):
    leaders = RESULT_SEATS if result else council.contract.LEADERS
    columns = FRAME_COLUMNS if result else tuple((153 + index * 103, 253 + index * 103) for index in range(7))
    seats = []
    for index, (name, (left, right)) in enumerate(zip(leaders, columns, strict=True)):
        rect = council.locate(image, (left, 186, right, 511 if result else 474), vote.FRAMES)
        x, _, r, bottom = rect
        seat = seat_art(image, ocr, name, rect, result and index == 3)
        weight = {'deirdre': 3, 'lal': 2}.get(name, 1)
        seat['weight'] = weight
        seat['weight_paint'] = vote.painted_text(image, ocr, (x + 10, bottom - 44, r - 10, bottom - 27),
                                                 vote.CYAN, '1 VOTE' if weight == 1 else f'{weight} VOTES')
        mark_area = (x + 2, bottom - 26, r - 2, bottom - 2)
        if name == 'lal' or (name == 'deirdre' and result):
            ink = BLUE if name == 'lal' else GREEN
            mark = vote.painted_text(image, ocr, mark_area, ink, name.upper())
        elif name == 'deirdre':
            mark = None
        else:
            face = council.locate(image, mark_area, trade.VOTE_FACES['ABSTAIN'])
            label = DIP.labels.read_label(DIP.black_label(image, face, ocr), ocr)
            if label != 'ABSTAIN':
                raise VisionError(f'Original Governor seat has an unexpected mark: {label}')
            mark = {'text': label, 'bounds': face}
        seat['choice'] = mark
        seats.append(seat)
    return seats


def election_paint(image, ocr, result):
    count = 3 if result else 0
    area = (266, 636, 365, 654)
    if DIP.lower.hud.text(image, area, GREEN, ocr, compact=True) != f'DEIRDRE:{count}':
        raise VisionError('Original painted Deirdre candidate total has not settled')
    button = 'ok' if result else 'vote'
    paint = {
        'motion': vote.painted_text(image, ocr, (400, 601, 630, 624), vote.CYAN, 'ELECT PLANETARY GOVERNOR'),
        'seats': election_seats(image, ocr, result),
        'tally': {'deirdre': {'text': f'DEIRDRE: {count}', 'glyph_bounds': council.locate(image, area, {GREEN})},
                  'lal': vote.painted_text(image, ocr, (694, 636, 762, 654), BLUE, 'LAL: 2')},
        'buttons': {button: council.button_paint(image, ocr, (267, 654, 758, 680), button.upper())},
    }
    if result:
        paint['outcome'] = vote.painted_text(image, ocr, (410, 517, 628, 535), GREEN, 'DEIRDRE ELECTED')
    return paint


def prepare_electorate(driver, vision, directory):
    points, populations = [], []
    with patch.object(editor.contract, 'POPULATION', POPULATION):
        for phase in editor.contract.STEPS[:9]:
            if phase in ('editor-warning', 'editor-off'):
                ORIGINAL.base.raw_key(driver, 'ctrl+k')
            elif phase == 'editor-consent':
                council.click_center(driver, points[-1]['paint']['choices'][1]['bounds'])
            elif phase == 'editor-enabled':
                council.click_center(driver, points[-1]['paint']['ok'])
            elif phase == 'base-before-growth':
                ORIGINAL.base.raw_key(driver, 'Return')
            elif phase == 'population-menu':
                council.click_center(driver, points[-1]['paint']['edit_base'])
            elif phase == 'grown-base':
                increase = points[-1]['paint']['menu']['increase']['bounds']
                edit_button = points[-2]['paint']['edit_base']
                populations.append(editor.populated_city(points[-1]['world'])['population'])
                for population in (2, 3):
                    if population != 2:
                        council.click_center(driver, edit_button)
                    council.click_center(driver, increase)
                    time.sleep(.35)
                    observed = editor.populated_city(ORIGINAL.native(driver))['population']
                    if observed != population:
                        raise ProtocolError('Original Governor route did not increase population by one')
                    populations.append(observed)
            elif phase == 'map-before-editor-off':
                ORIGINAL.base.raw_key(driver, 'Escape')
            points.append(editor.observe(driver, vision, directory, phase))
    return points, populations


def governor_welcome(image, ocr, native):
    ink = (92, 124, 188)
    caption = vote.painted_text(image, ocr, (416, 259, 608, 283), ink, 'PLANETARY GOVERNOR')
    lines = []
    for top, content in zip(range(289, 429, 20), contract.WELCOME, strict=True):
        area = (386, top, 852, top + 20)
        lines.append(vote.painted_text(image, ocr, area, ink, content))
    frames = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (171, 284, 380, 411), recall.EMBLEM_INK),
              'message': council.locate(image, (379, 285, 850, 439), vote.PANEL)}
    ok = next(node for node in native['popup_widgets'] if node['id'] == 'ok')
    return {'caption': caption, 'message': lines, 'frames': frames,
            'buttons': {'ok': council.button_paint(image, ocr, ok['viewport_bounds'], 'OK')}}


def election_surface(driver, image, ocr, step, native):
    if step in ('open-commlink', 'acknowledge-governor'):
        with patch.object(editor.contract, 'POPULATION', POPULATION):
            panel = editor.commlink_paint(image, ocr)
        paint = DIP.map_paint(image, ocr, 'commlink')
        paint['commlink'] = panel
        native.update(DIP.read_trees(driver))
        return paint
    if step == 'open-agenda':
        native.update(council.read_native(driver, 'open-council', True, None))
        return dual_agenda_paint(image, ocr, native, 0)
    if step == 'governor-welcome':
        native.update(recall.modal_registry(driver, agenda=False))
        root, ok = native['popup_widgets']
        native['popup_widgets'] = [dict(root, id='governor-welcome'), dict(ok, parent='governor-welcome')]
        return governor_welcome(image, ocr, native)
    if step in ('open-candidate-picker', 'highlight-deirdre'):
        return picker_paint(image, ocr, int(step == 'highlight-deirdre'))
    paint = election_paint(image, ocr, step == 'cast-deirdre')
    native['buttons'], native['focus'] = vote.registered_buttons(driver, paint['buttons'])
    return paint


def observe_election(driver, vision, frame, step):
    previous, last = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        image = elapsed.image_at(driver, vision, frame)
        raw, diplomacy = ORIGINAL.native(driver), LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != 1 or diplomacy['modal'] != contract.ELECTION_MODALS[step] or diplomacy['session']:
                raise VisionError('Original human Governor election surface has not settled')
            native = {}
            if step not in ('open-commlink', 'open-agenda'):
                root, election = governor.council_state(driver)
                native.update(council_window=root, election=election)
            paint = election_surface(driver, image, vision.vision, step, native)
            world = elapsed.world_at(driver, raw, diplomacy)
            current = {'id': step, 'world': world, 'native': native, 'paint': paint,
                       'map_census': trade.map_census(driver, world['map']), 'editor': editor.editor.native(driver)['editor']}
            if current == previous:
                return current
            previous = current
        except VisionError as failure:
            previous, last = None, failure
        time.sleep(.3)
    raise ProtocolError(f'Original Governor election point {step} did not settle: {last}')


def elect_deirdre(driver, vision, directory, commlink_control):
    trace = []
    for step in contract.ELECTION_STEPS:
        previous = trace[-1]['paint'] if trace else {}
        if step == 'open-commlink':
            council.click_center(driver, commlink_control)
        elif step == 'open-agenda':
            council.click_center(driver, previous['commlink']['council'])
        elif step == 'highlight-deirdre':
            ORIGINAL.base.raw_key(driver, 'Down')
        else:
            button = 'vote' if step == 'open-candidate-picker' else 'ok'
            council.click_center(driver, previous['buttons'][button])
        trace.append(observe_election(driver, vision, directory / f'election-{step}.png', step))
        (directory / 'election.json').write_text(json.dumps(trace, indent=2) + '\n')
    return trace


def policy_ballot(image, ocr, election, result):
    labels = {-3: 'ABSTAIN', -2: 'NAY', -1: 'YEA', 0: None}
    rows = []
    for index, (name, (left, right)) in enumerate(zip(RESULT_SEATS, FRAME_COLUMNS, strict=True)):
        rect = council.locate(image, (left, 186, right, 511), vote.FRAMES)
        x, _, r, bottom = rect
        seat = seat_art(image, ocr, name, rect, index == 3)
        owner = council.contract.LEADERS.index(name)
        choice = labels[election['faction_votes'][owner]]
        mark = None
        area = (x + 2, bottom - 28, r - 2, bottom - 2)
        if choice is not None:
            bounds = council.locate(image, area, trade.VOTE_FACES[choice])
            label = DIP.labels.read_label(DIP.black_label(image, bounds, ocr), ocr)
            if label != choice:
                raise VisionError(f'Original Governor policy mark for {name} reads {label}')
            mark = {'text': label, 'bounds': bounds}
        elif set(image.crop(area).getdata()) & set().union(*trade.VOTE_FACES.values()):
            raise VisionError('Original Governor uncast policy seat has a painted vote')
        rows.append({**seat, 'choice': mark})
    tally = {}
    facts = (('yea', (265, 636, 325, 653), (0, 255, 0), -1), ('nay', (707, 636, 761, 653), vote.RED, -2))
    for name, area, ink, value in facts:
        count = election['faction_votes'].count(value)
        if DIP.lower.hud.text(image, area, ink, ocr, compact=True) != f'{name.upper()}:{count}':
            raise VisionError(f'Original Governor policy totals did not paint {name} {count}')
        tally[name] = {'text': f'{name.upper()}: {count}', 'glyph_bounds': council.locate(image, area, {ink})}
    if result:
        buttons = {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}
        outcome = vote.painted_text(image, ocr, (369, 515, 656, 539), vote.RED, 'MEASURE FAILS')
    else:
        buttons = {name: council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
                   for name, (left, right) in zip(('yea', 'veto', 'abstain'),
                                                  ((267, 430), (430, 593), (593, 758)), strict=True)}
        outcome = None
    if election['proposal_code'] == 8:
        motion = charter.painted_motion(image, ocr)
        effect = vote.painted_text(image, ocr, (385, 621, 640, 637), vote.CYAN, 'ATROCITY PROHIBITIONS LIFTED')
    else:
        motion = vote.painted_text(image, ocr, (330, 601, 690, 620), vote.CYAN, 'GLOBAL TRADE PACT')
        effect = vote.painted_text(image, ocr, (422, 621, 603, 637), vote.CYAN, 'COMMERCE RATES DOUBLED')
    return {'motion': motion, 'effect': effect, 'seats': rows, 'tally': tally, 'buttons': buttons, 'outcome': outcome}


def read_commlink(driver):
    tree = council.native
    memory = ORIGINAL.NativeMemory(driver)
    try:
        contacts = memory.address(DIP.COMMLINK_LIST)
        hud = memory.address(DIP.lower.HUD_ROOT)
        council_button = memory.address(DIP.COUNCIL)
        focus = memory.image_word(DIP.faction_setup_native.FOCUSED_CONTROL)
        if (memory.word(contacts) != memory.address(DIP.COMMLINK_LIST_CLASS)
                or memory.word(contacts + tree.WIN_PARENT) != hud
                or memory.word(hud) != memory.address(DIP.lower.HUD_CLASS)):
            raise ProtocolError('Original Governor Commlink has an unexpected native class or owner')

        def role(address, _parent, _index):
            if address == contacts:
                return 'commlink-list', 'contacts-window'
            if address == council_button and memory.word(address) == memory.address(DIP.lower.FLAT_BUTTON_CLASS):
                return 'council', 'flat-button'
            return None

        widgets = tree.collect(memory, contacts, role)
        if {node['id'] for node in widgets} != {'commlink-list', 'council'} or not all(
            node['subtree_visible'] for node in widgets
        ):
            raise VisionError('Original Governor Commlink registry has not settled')
        return {'commlink_widgets': widgets,
                'commlink_focus': {contacts: 'commlink-list', council_button: 'council'}.get(focus)}
    finally:
        memory.close()


def observe_policy(driver, vision, frame, year, topic, surface, target):
    modal = int(surface not in ('commlink', 'return'))
    deadline = time.monotonic() + 35
    previous, last = None, None
    while time.monotonic() < deadline:
        image = elapsed.image_at(driver, vision, frame)
        raw, diplomacy = ORIGINAL.native(driver), LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != year - 2100 or diplomacy['modal'] != modal or diplomacy['session']:
                raise VisionError('Original human Governor policy surface has not settled')
            fields = elapsed.world_fields(driver, raw, diplomacy)
            if fields['council_window']['subtree_visible'] is not (surface in ('ballot', 'veto')):
                raise VisionError('Original human Governor policy board has not settled')
            native, ocr = {}, vision.vision
            if surface in ('commlink', 'return'):
                paint = DIP.map_paint(image, ocr, 'commlink-open')
                native.update(read_commlink(driver))
            elif surface in ('agenda', 'selected'):
                native.update(recall.modal_registry(driver, agenda=True))
                paint = dual_agenda_paint(image, ocr, native, target if surface == 'selected' else 0)
            elif surface in ('notice', 'proposal-notice'):
                native.update(recall.modal_registry(driver, agenda=False))
                paint = recall.notice_paint(image, ocr, native) if surface == 'notice' else repeat_notice(image, ocr, native)
            else:
                paint = policy_ballot(image, ocr, fields['election'], surface == 'veto')
                native['buttons'], native['focus'] = vote.registered_buttons(driver, paint['buttons'])
            current = {'id': f'{year}-{topic}-{surface}', 'paint': paint, 'native': native, **fields}
            if current == previous:
                return current
            previous = current
        except VisionError as failure:
            previous, last = None, failure
        time.sleep(.3)
    raise ProtocolError(f'Original human Governor policy MY{year}-{surface} did not settle: {last}')


def starvation_paint(driver, vision, directory, image, year):
    ocr = vision.vision
    ink = (92, 124, 188)
    title = vote.painted_text(image, ocr, (425, 262, 613, 281), ink, 'PSYCH CHAPLAIN')
    area = (386, 289, 846, 309)
    text = DIP.lower.hud.text(image, area, ink, ocr).replace('’', "'")
    if text != "OUR CITIZENS ARE STARVING AT GAIA'S LANDING! FACTORIES ABANDONED":
        raise VisionError('Original Gaian starvation notice has not settled')
    glyphs = {'text': text, 'glyph_bounds': council.locate(image, area, {ink})}
    rows = []
    for top, label in ((420, 'ZOOM TO BASE CONTROL'), (442, 'PROCEED')):
        bounds = council.locate(image, (180, top - 1, 841, top + 21), spatial.CONTROL_FILL)
        left, y, _, bottom = bounds
        mask = DIP.labels.label_mask(image, (left + 2, y + 2, left + 190, bottom - 2), (0, 0, 0), ocr)
        if label == 'ZOOM TO BASE CONTROL':
            readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.NEAREST))
                        for scale in (3, 4, 5)]
            matched = sum(reading.endswith('OOM TO BASE CONTROL') for reading in readings) >= 2
        else:
            matched = DIP.labels.read_label(mask, ocr) == label
        if not matched:
            raise VisionError(f'Original Gaian starvation choice did not show {label}')
        rows.append({'label': label, 'bounds': bounds, 'highlighted': image.getpixel((600, y + 6)) in DIP.SELECTION_FACE})
    if [row['highlighted'] for row in rows] != [True, False]:
        raise VisionError('Original Gaian starvation notice initially chose a different action')
    ORIGINAL.base.raw_key(driver, 'Down')
    frame = directory / f'{year}-starvation-proceed.png'
    selected = elapsed.image_at(driver, vision, frame)
    x, y = 600, rows[1]['bounds'][1] + 6
    deadline = time.monotonic() + 12
    while selected.getpixel((x, y)) not in DIP.SELECTION_FACE:
        if time.monotonic() >= deadline:
            raise ProtocolError('Original Gaian starvation Proceed never selected')
        time.sleep(.2)
        selected = elapsed.image_at(driver, vision, frame)
    buttons = {'ok': elapsed.research.button(selected, ocr, (512, 470, 841, 494)),
               'dismiss-popup': council.locate(selected, (181, 470, 510, 494), spatial.CONTROL_FILL)}
    return {'caption': title, 'message': glyphs, 'choices': rows, 'highlighted_after': 'PROCEED',
            'buttons': buttons, 'control': buttons['ok']}


def advance(driver, vision, directory, year):
    delegate = elapsed.dismissible_paint

    def event(image, ocr, stage):
        if stage == 'starvation-proceed':
            return starvation_paint(driver, vision, directory, image, year)
        if stage == 'biogenetics-chronicle':
            reading = trade.market.glyph(image, ocr, (252, 128, 767, 147), elapsed.research.GREEN)
            if '2108' not in reading['label'] or 'GAIAN SCIENTISTS DISCOVER BIOGENETICS' not in reading['label']:
                raise VisionError('Original MY2108 Gaian Biogenetics chronicle has not settled')
            button = elapsed.research.button(image, ocr, (822, 745, 1024, 768), 'BACK', {(32, 8, 6), (136, 12, 12)})
            return {'chronicle': reading, 'control': button}
        return delegate(image, ocr, stage)

    with patch.object(elapsed.contract, 'DISMISSALS', contract.DISMISSALS), patch.object(elapsed, 'dismissible_paint', event):
        point = elapsed.advance(driver, vision, directory, year)
    point['capital_population'] = editor.populated_city(ORIGINAL.native(driver))['population']
    return point


def trace_policy(driver, vision, directory, year, topic, target, surfaces, initial_paint):
    trace = []
    for surface in surfaces:
        paint = trace[-1]['paint'] if trace else initial_paint
        if surface == 'selected':
            for _ in range(target):
                ORIGINAL.base.raw_key(driver, 'Down')
        elif surface in ('commlink', 'agenda'):
            council.click_center(driver, paint['commlink_button'] if surface == 'commlink' else paint['council'])
        else:
            council.click_center(driver, paint['buttons']['veto' if surface == 'veto' else 'ok'])
        frame = directory / f'policy-{year}-{topic}-{surface}.png'
        trace.append(observe_policy(driver, vision, frame, year, topic, surface, target))
    return trace


def dual_agenda_paint(image, ocr, native, selected):
    if native['native_list'] != {'count': 3, 'selected': selected}:
        raise VisionError('Original Governor dual-motion agenda highlight has not settled')
    ink = (92, 124, 188)
    nodes = {row['id']: row for row in native['popup_widgets']}
    offset = nodes['protocol-director']['viewport_bounds'][1]
    heading = vote.painted_text(image, ocr, (414, offset + 8, 614, offset + 27), ink, 'PROTOCOL DIRECTOR')
    line = LIVE.text(image, ocr, (387, offset + 34, 841, offset + 53))
    if 'SELECT A MOTION' not in line or 'PLANETARY COUNCIL' not in line:
        raise VisionError('Original Governor dual-motion agenda prompt has not settled')
    left, top, right, _ = nodes['agenda-list']['viewport_bounds']
    choices = []
    for index, (label, effect) in enumerate(contract.MOTIONS):
        y = top + 22 * index
        bounds = council.locate(image, (left, y, right, y + 22), spatial.CONTROL_FILL)
        x, high, _, low = bounds
        name_area = (x + 2, high + 2, x + 280, low - 2)
        effect_area = (595 if index == 2 else 650, high + 2, right, low - 2)
        name = DIP.labels.read_label(DIP.labels.label_mask(image, name_area, (0, 0, 0), ocr), ocr)
        painted_effect = DIP.labels.read_label(DIP.labels.label_mask(image, effect_area, (0, 0, 0), ocr), ocr)
        highlight = image.getpixel((530, y + 6)) in DIP.SELECTION_FACE
        if name != label or effect not in painted_effect or highlight != (index == selected):
            raise VisionError(f'Original agenda motion, effect or highlight differs: {name}, {painted_effect}')
        choices.append({'index': index, 'label': name, 'effect': effect, 'highlighted': highlight,
                        'bounds': bounds, 'glyph_bounds': council.locate(image, name_area, {(0, 0, 0)}),
                        'effect_glyph_bounds': council.locate(image, effect_area, {(0, 0, 0)})})
    buttons = {name: council.button_paint(image, ocr, nodes[name]['viewport_bounds'], name.upper())
               for name in ('ok', 'cancel')}
    return {'caption': heading, 'choices': choices, 'buttons': buttons}


def repeat_notice(image, ocr, native):
    ink = (92, 124, 188)
    title = vote.painted_text(image, ocr, (414, 263, 614, 282), ink, 'PROTOCOL DIRECTOR')
    witness = []
    for area, expected in zip(((386, 289, 848, 309), (386, 309, 848, 329)), contract.REPEAT_NOTICE, strict=True):
        actual = DIP.lower.hud.text(image, area, ink, ocr).replace('M.¥.', 'M.Y.')
        if actual != expected:
            raise VisionError(f'Original same-measure notice reads {actual}')
        witness.append({'text': expected, 'glyph_bounds': council.locate(image, area, {ink})})
    ok = next(row for row in native['popup_widgets'] if row['id'] == 'ok')
    frames = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (171, 284, 380, 411), recall.EMBLEM_INK),
              'message': council.locate(image, (379, 285, 850, 359), vote.PANEL)}
    return {'caption': title, 'message': witness, 'frames': frames,
            'buttons': {'ok': council.button_paint(image, ocr, ok['viewport_bounds'], 'OK')}}


def source_fixture(driver):
    base = trade.market.setup_source(driver)
    faction, = (path for path in (driver.work / 'game').iterdir() if path.name.casefold() == 'gaians.txt')
    source = faction.read_bytes()
    marker = b'TECH, Ecology, TECH, PlaEcon, SOCIAL,'
    if source.count(marker) != 1:
        raise ProtocolError('Original dual-motion source could not establish Advanced Military Algorithms')
    adjusted = source.replace(marker, b'TECH, Ecology, TECH, PlaEcon, TECH, MilAlg, SOCIAL,')
    faction.write_bytes(adjusted)
    return dict(base, gaian_fixture_sha256=hashlib.sha256(adjusted).hexdigest())


def capture(case, args, directory, prior):
    fixture = case['input']['fixture']
    baseline, = read_json(LIVE.CASES)['cases']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        sources = source_fixture(driver)
        initial = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(initial)
        contacts = [{'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for owner, peer in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        before = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
        before['diplomacy'] = LIVE.native_diplomacy(driver)
        contract.check_opening(before, prior)
        setup, populations = prepare_electorate(driver, vision, directory)
        trace = elect_deirdre(driver, vision, directory, setup[-1]['paint']['commlink_button'])
        policy = trace_policy(driver, vision, directory, 2101, 'trade', 1, contract.POLICY_STEPS[2101],
                              trace[-1]['paint']['commlink'])
        trace.extend(policy)
        council.click_center(driver, trace[-1]['paint']['commlink_button'])
        calendar = []
        for year in contract.YEARS:
            point = advance(driver, vision, directory, year)
            calendar.append(point)
            (directory / 'calendar.json').write_text(json.dumps(calendar, indent=2) + '\n')
            if year == 2110:
                policy = trace_policy(driver, vision, directory, year, 'charter', 2, contract.POLICY_STEPS[year],
                                      point['paint'])
                trace.extend(policy)
                council.click_center(driver, trace[-1]['paint']['commlink_button'])
            if year == 2111:
                policy = trace_policy(driver, vision, directory, year, 'trade', 1, contract.POLICY_STEPS[year],
                                      point['paint'])
                trace.extend(policy)
                trace.extend(trace_policy(driver, vision, directory, year, 'charter', 2, ('agenda', 'selected', 'ballot'),
                                          trace[-1]['paint']))
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'pre_editor': before,
                  'setup': setup, 'population_increments': populations, 'calendar': calendar, 'trace': trace}
        (directory / 'observed.json').write_text(json.dumps(output, indent=2) + '\n')
        contract.validate_output(output, prior, fixture)
        return dict(driver.metadata, **sources, prior_trade_sha256=hashlib.sha256(recall.contract.PRIOR.read_bytes()).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Governor Council boundary')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='governor-cooldown-', dir=args.artifacts))
    print(f'Original Governor cooldown artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory, recall.preceding_vote())
    if initial != fingerprint():
        raise ProtocolError('Original human Governor recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
