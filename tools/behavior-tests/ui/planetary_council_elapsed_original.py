#!/usr/bin/env python3
"""Record the original Trade Pact retry after nineteen and twenty elapsed years."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import energy_market_victory_original as research
from ui import planetary_council_cooldown_original as recall
from ui import planetary_council_elapsed_contract as contract
from ui import planetary_incoming_governor_original as incoming
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = incoming.ORIGINAL, incoming.LIVE, incoming.DIP, incoming.council, incoming.vote
trade, governor, stock = incoming.trade, incoming.governor, incoming.stock


def fingerprint():
    digest = hashlib.sha256((incoming.fingerprint() + research.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.INCOMING_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def accepted_incoming():
    record = read_json(contract.INCOMING_RECORD)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != incoming.fingerprint():
        raise ProtocolError('Original elapsed Council requires the repeat-verified Yang election')
    suite = read_json(incoming.contract.CASES)
    case, = suite['cases']
    return case, validate_observations(record, suite)[case['id']]


def image_at(driver, vision, frame):
    driver.snapshot(frame)
    with vision.Image.open(frame) as png:
        if png.size != tuple(contract.SIZE):
            raise ProtocolError('Original elapsed Council viewport dimensions changed')
        return png.convert('RGB')


def world_at(driver, raw, diplomacy):
    world = stock.colony_state(driver, raw)
    world['diplomacy'] = diplomacy
    return world


def world_fields(driver, raw, diplomacy):
    world = world_at(driver, raw, diplomacy)
    root, election = governor.council_state(driver)
    return {'world': world, 'map_census': trade.map_census(driver, world['map']),
            'council_window': root, 'election': election}


def workshop_offer(image, ocr):
    ink = (92, 124, 188)
    title = vote.painted_text(image, ocr, (413, 263, 632, 283), ink, 'OPERATIONS DIRECTOR')
    body = vote.painted_text(image, ocr, (176, 309, 845, 328), ink, 'THE NEW UNITS OUR ENGINEERS ARE PROPOSING?')
    row = council.locate(image, (181, 339, 841, 361), spatial.CONTROL_FILL)
    label = DIP.labels.read_label(DIP.black_label(image, row, ocr), ocr)
    if label != 'NO.' or image.getpixel((600, row[1] + 6)) not in DIP.SELECTION_FACE:
        raise VisionError('Original Workshop offer has not selected No')
    return {'title': title, 'body': body, 'selected': {'label': label, 'bounds': row},
            'second_row': council.locate(image, (181, 361, 841, 383), spatial.CONTROL_FILL),
            'control': research.button(image, ocr, (181, 390, 841, 414))}


def dismissible_paint(image, ocr, stage):
    if stage == 'research-priorities':
        paint = research.priorities(image, ocr)
        return {**paint, 'control': paint['ok']}
    if stage in ('biogenetics', 'doctrine-mobility'):
        technology, ink = {'biogenetics': ('BIOGENETICS', (173, 196, 192)),
                           'doctrine-mobility': ('DOCTRINE: MOBILITY', (88, 140, 44))}[stage]
        return {'caption': research.caption(image, ocr, (314, 99, 711, 124),
                                            'OUR RESEARCHERS HAVE MADE A BREAKTHROUGH', research.BLUE),
                'technology': research.caption(image, ocr, (374, 130, 651, 177), technology, {ink}),
                'control': research.button(image, ocr, (249, 647, 774, 673))}
    if stage == 'biogenetics-chronicle':
        chronicle = trade.market.glyph(image, ocr, (252, 128, 767, 147), research.GREEN)
        if '2112' not in chronicle['label'] or 'GAIAN SCIENTISTS DISCOVER BIOGENETICS' not in chronicle['label']:
            raise VisionError('Original MY2112 Biogenetics chronicle has not settled')
        return {'chronicle': chronicle, 'control': research.button(image, ocr, (822, 745, 1024, 768), 'BACK',
                                                                   {(32, 8, 6), (136, 12, 12)})}
    if stage == 'biogenetics-memorial':
        return research.gallery(image, ocr, 'research-memorial', 2112)
    return workshop_offer(image, ocr)


def checked_map_paint(image, ocr, year):
    paint = incoming.turn_paint(image, ocr)
    if paint['mission_year']['label'] != f'MISSION YEAR {year}':
        raise VisionError(f'Original painted HUD year is not MY{year}')
    return paint


def advance(driver, vision, directory, year):
    ORIGINAL.timing.hold_units(driver)
    before = directory / f'{year}-ready.png'
    LIVE.opening.wait_turn_complete(driver, vision, before)
    control = checked_map_paint(image_at(driver, vision, before), vision.vision, year - 1)['turn_button']
    council.click_center(driver, control)
    scheduled = contract.DISMISSALS.get(year, ())
    prompts = []
    previous, last = None, None
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        frame = directory / f'{year}-{len(prompts)}.png'
        image = image_at(driver, vision, frame)
        raw, diplomacy = ORIGINAL.native(driver), LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] > year - 2100:
                raise ProtocolError(f'Original Council skipped expected MY{year}')
            if diplomacy['modal'] and len(prompts) < len(scheduled):
                event = scheduled[len(prompts)]
                paint = dismissible_paint(image, vision.vision, event)
                prompts.append({'id': event, 'paint': paint})
                council.click_center(driver, paint['control']['bounds'])
                previous = None
                time.sleep(.5)
                continue
            if (raw['turn'] != year - 2100 or any(diplomacy[key] for key in ('commlink', 'modal', 'session'))
                    or len(prompts) != len(scheduled)):
                raise VisionError(f'Original turn or expected prompt did not settle at MY{year}')
            paint = checked_map_paint(image, vision.vision, year)
            energy = diplomacy['relationships']['player:1']['energy']
            if paint['displayed_energy']['value'] != energy:
                raise VisionError(f'Original Gaian treasury HUD has not repainted for MY{year}')
            current = (raw, diplomacy, paint)
            if current == previous:
                fields = world_fields(driver, raw, diplomacy)
                return calendar_entry(year, control, prompts, paint, fields)
            previous = current
        except VisionError as failure:
            previous, last = None, failure
        time.sleep(.3)
    raise ProtocolError(f'Original elapsed turn MY{year} did not settle: {last}')


def calendar_entry(year, control, prompts, paint, fields):
    world = fields['world']
    owners = [row['id'] for row in world['players']]
    return {'year': year, 'turn': world['turn'], 'turn_button': control, 'prompts': prompts, 'paint': paint,
            'state_sha256': council.contract.stamp(world), 'map_census': fields['map_census'],
            'election': fields['election'],
            'actors': [{'owner': owner, 'units': sum(row['owner'] == owner for row in world['units']),
                        'bases': sum(row['owner'] == owner for row in world['bases']),
                        'energy': world['diplomacy']['relationships'][owner]['energy']} for owner in owners]}


def settled_seats(image, ocr):
    positions = ((149, 251), (251, 351), (351, 451), (451, 573), (573, 673), (673, 773), (773, 873))
    seats = []
    for index, (name, (left, right), choice) in enumerate(zip(governor.contract.RESULT_SEATS, positions,
                                                            contract.BALLOT_CHOICES, strict=True)):
        rect = council.locate(image, (left, 186, right, 511), vote.FRAMES)
        x, y, r, bottom = rect
        tall = index == 3
        title_y = y + (147 if tall else 117)
        title = contract.SEAT_TITLES[name]
        title_paint = vote.painted_text(image, ocr, (x + 4, title_y, r - 3, title_y + 15), vote.CYAN, title)
        surname = vote.painted_text(image, ocr, (x + 4, title_y + 13, r - 3, title_y + 29), vote.CYAN, name.upper())
        portrait = spatial.measure_bounds(image, (x + 2, y + 1, r - 2, title_y - 1), lambda color: max(color) > 30)
        emblem = spatial.measure_bounds(image, (x + 4, title_y + 37, r - 4, bottom - 43), lambda color: max(color) > 40)
        mark_area = (x + 2, bottom - 30, r - 2, bottom - 2)
        vote_mark = None
        if choice:
            bounds = council.locate(image, mark_area, trade.VOTE_FACES[choice])
            label = DIP.labels.read_label(DIP.black_label(image, bounds, ocr), ocr)
            if label != choice:
                raise VisionError(f'Original elapsed Council painted {label} for {name}')
            vote_mark = {'label': label, 'bounds': bounds}
        elif set(image.crop(mark_area).getdata()) & set().union(*trade.VOTE_FACES.values()):
            raise VisionError('Original elapsed Council painted the human seat before voting')
        seats.append({'id': name, 'bounds': rect, 'title': title_paint, 'surname': surname,
                      'portrait': portrait, 'emblem': emblem, 'choice': vote_mark})
    return seats


def ballot_paint(image, ocr):
    tally = {}
    for choice, area, ink, value in (('yea', (265, 636, 325, 653), (0, 255, 0), 1),
                                    ('nay', (707, 636, 761, 653), vote.RED, 5)):
        if DIP.lower.hud.text(image, area, ink, ocr, compact=True) != f'{choice.upper()}:{value}':
            raise VisionError('Original elapsed Council tally has not settled')
        tally[choice] = {'text': f'{choice.upper()}: {value}', 'glyph_bounds': council.locate(image, area, {ink})}
    buttons = {name: council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
               for name, (left, right) in zip(('yea', 'nay', 'abstain'),
                                              ((267, 430), (430, 593), (593, 758)), strict=True)}
    return {'motion': vote.painted_text(image, ocr, (330, 601, 690, 620), vote.CYAN, 'GLOBAL TRADE PACT'),
            'effect': vote.painted_text(image, ocr, (422, 621, 603, 637), vote.CYAN, 'COMMERCE RATES DOUBLED'),
            'tally': tally, 'buttons': buttons, 'seats': settled_seats(image, ocr)}


def boundary_point(driver, vision, frame, year, surface):
    previous, last = None, None
    deadline = time.monotonic() + 35
    wanted_modal = int(surface in ('agenda', 'selected', 'notice', 'ballot'))
    while time.monotonic() < deadline:
        image = image_at(driver, vision, frame)
        ocr = vision.vision
        raw, diplomacy = ORIGINAL.native(driver), LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != year - 2100 or diplomacy['modal'] != wanted_modal or diplomacy['session']:
                raise VisionError('Original Council elapsed-boundary modal has not settled')
            fields = world_fields(driver, raw, diplomacy)
            if fields['council_window']['subtree_visible'] is not (surface == 'ballot'):
                raise VisionError('Original Council elapsed-boundary board has not settled')
            native = {}
            if surface in ('commlink', 'acknowledged'):
                paint = DIP.map_paint(image, ocr, 'commlink-open')
                lower = DIP.read_trees(driver)
                native = {key: lower[key] for key in ('commlink_widgets', 'focused_widget')}
            elif surface in ('agenda', 'selected'):
                native = recall.modal_registry(driver, agenda=True)
                paint = trade.motion_paint(image, ocr, native, int(surface == 'selected'))
            elif surface == 'notice':
                native = recall.modal_registry(driver, agenda=False)
                paint = recall.notice_paint(image, ocr, native)
            else:
                paint = ballot_paint(image, ocr)
                native['buttons'], native['focus'] = vote.registered_buttons(driver, paint['buttons'])
            current = {'id': f'{year}-{surface}', 'paint': paint, 'native': native, **fields}
            if current == previous:
                return current
            previous = current
        except VisionError as failure:
            previous, last = None, failure
        time.sleep(.25)
    raise ProtocolError(f'Original elapsed Council point MY{year}-{surface} did not settle: {last}')


def trace_boundary(driver, vision, directory, year, map_paint):
    points = []
    steps = ('commlink', 'agenda', 'selected', 'notice', 'acknowledged') if year == 2120 else (
        'commlink', 'agenda', 'selected', 'ballot')
    for surface in steps:
        last = points[-1]['paint'] if points else map_paint
        if surface == 'selected':
            ORIGINAL.base.raw_key(driver, 'Down')
        else:
            actions = {'commlink': 'commlink_button', 'agenda': 'council'}
            bounds = last[actions[surface]] if surface in actions else last['buttons']['ok']
            council.click_center(driver, bounds)
        frame = directory / f'boundary-{year}-{surface}.png'
        points.append(boundary_point(driver, vision, frame, year, surface))
    if year == 2120:
        council.click_center(driver, points[-1]['paint']['commlink_button'])
    return points


def continuation(driver, vision, directory):
    calendar, boundary = [], []
    for year in range(2103, 2122):
        year_entry = advance(driver, vision, directory, year)
        calendar.append(year_entry)
        (directory / 'calendar.json').write_text(json.dumps(calendar, indent=2) + '\n')
        if year >= 2120:
            boundary.extend(trace_boundary(driver, vision, directory, year, year_entry['paint']))
            (directory / 'boundary.json').write_text(json.dumps(boundary, indent=2) + '\n')
    return calendar, boundary


def capture(args, directory):
    predecessor, prior = accepted_incoming()
    observe_incoming = incoming.observe
    index = 0
    calendar, boundary = None, None

    def observe(driver, vision, frame, phase):
        nonlocal index, calendar, boundary
        point = observe_incoming(driver, vision, frame, phase)
        if point != prior['trace'][index]:
            raise ProtocolError(f'Original elapsed Council changed the verified incoming election at {phase}')
        index += 1
        if phase == incoming.contract.STEPS[-1]:
            calendar, boundary = continuation(driver, vision, directory)
        return point

    with patch.object(incoming, 'observe', observe):
        metadata, opening = incoming.capture(predecessor, args, directory, recall.preceding_vote())
    if opening != prior:
        raise ProtocolError('Original elapsed Council opening differs from the frozen shared route')
    result = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'incoming_sha256': council.contract.stamp(opening),
              'calendar': calendar, 'boundary': boundary}
    contract.validate_output(result, prior)
    return dict(metadata, incoming_reference_sha256=hashlib.sha256(contract.INCOMING_RECORD.read_bytes()).hexdigest()), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original elapsed Council boundary')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='elapsed-council-', dir=args.artifacts))
    print(f'Original elapsed Council artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(args, directory)
    if initial != fingerprint():
        raise ProtocolError('Original elapsed Council recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
