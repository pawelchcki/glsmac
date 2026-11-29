#!/usr/bin/env python3
"""Observe the original Global Trade Pact motion, unweighted tally, and return to map."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import first_contact_maps_original as maps
from ui import energy_market_original as market
from ui import planetary_global_trade_vote_contract as contract
from ui import planetary_supreme_leader_vote_original as vote
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, governor = vote.ORIGINAL, vote.LIVE, vote.DIP, vote.council, vote.governor
VOTE_FACES = dict(vote.VOTE_FACE, ABSTAIN={(193, 173, 26), (228, 104, 24)})


def fingerprint():
    digest = hashlib.sha256((vote.fingerprint() + market.fingerprint() + maps.fingerprint()).encode())
    for source in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def motion_paint(image, ocr, native, selected):
    if native['native_list'] != {'count': 2, 'selected': selected}:
        raise VisionError('Original trade agenda selection has not settled')
    heading = vote.painted_text(image, ocr, (414, 263, 614, 282), (92, 124, 188), 'PROTOCOL DIRECTOR')
    message = LIVE.text(image, ocr, (387, 289, 841, 308))
    if 'SELECT A MOTION' not in message or 'PLANETARY COUNCIL' not in message:
        raise VisionError('Original trade agenda prompt has not settled')
    nodes = {row['id']: row for row in native['popup_widgets']}
    left, top, right, _ = nodes['agenda-list']['viewport_bounds']
    rows = []
    for index, (label, effect) in enumerate(zip(contract.MOTIONS, contract.AGENDA_EFFECTS, strict=True)):
        y = top + 22 * index
        bounds = council.locate(image, (left, y, right, y + 22), spatial.CONTROL_FILL)
        start, high, _, low = bounds
        region = (start + 2, high + 2, start + 280, low - 2)
        reading = DIP.labels.read_label(DIP.labels.label_mask(image, region, (0, 0, 0), ocr), ocr)
        selected_face = image.getpixel((600, y + 6)) in DIP.SELECTION_FACE
        effect_area = (650, high + 2, right, low - 2)
        effect_mask = DIP.labels.label_mask(image, effect_area, (0, 0, 0), ocr)
        actual_effect = DIP.labels.read_label(effect_mask, ocr)
        if reading != label or selected_face != (index == selected) or effect not in actual_effect:
            raise VisionError(f'Original trade agenda row text or highlight differs: {reading}, {actual_effect}')
        rows.append({'index': index, 'label': label, 'highlighted': selected_face, 'bounds': bounds,
                     'glyph_bounds': council.locate(image, region, {(0, 0, 0)}),
                     'effect_fragment': effect, 'effect_glyph_bounds': council.locate(image, effect_area, {(0, 0, 0)})})
    buttons = {name: council.button_paint(image, ocr, nodes[name]['viewport_bounds'], name.upper())
               for name in ('ok', 'cancel')}
    frames = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (172, 284, 380, 410), {(30, 53, 30), (26, 47, 27)}),
              'message': council.locate(image, (379, 285, 850, 338), vote.PANEL)}
    return {'caption': heading, 'frames': frames, 'choices': rows, 'buttons': buttons}


def seat_paint(image, ocr, index, name, title, choice):
    left = 153 + index * 103
    frame = council.locate(image, (left, 184, left + 100, 474), vote.FRAMES)
    portrait = spatial.measure_bounds(image, (left + 2, 190, left + 98, 305), lambda pixel: max(pixel) > 30)
    emblem = spatial.measure_bounds(image, (left + 3, 343, left + 97, 423), lambda pixel: max(pixel) > 40)
    title = vote.painted_text(image, ocr, (left + 5, 306, left + 95, 321), vote.CYAN, title)
    surname = vote.painted_text(image, ocr, (left + 5, 321, left + 95, 337), vote.CYAN, name.upper())
    if vote.CYAN in image.crop((left + 14, 423, left + 90, 443)).getdata():
        raise VisionError('Original trade board painted unexpected per-seat vote weights')
    mark = None
    if choice:
        bounds = council.locate(image, (left + 4, 446, left + 99, 470), VOTE_FACES[choice])
        region = (bounds[0] + 3, bounds[1] + 2, bounds[2] - 3, bounds[3] - 2)
        label = DIP.labels.read_label(DIP.labels.label_mask(image, region, (0, 0, 0), ocr), ocr)
        if label != choice:
            raise VisionError(f'Original trade seat {name} vote reads {label}')
        mark = {'label': label, 'bounds': bounds, 'glyph_bounds': council.locate(image, region, {(0, 0, 0)})}
    else:
        uncast = set(image.crop((left + 4, 446, left + 99, 470)).getdata())
        if any(uncast & colors for colors in VOTE_FACES.values()):
            raise VisionError('Original trade seat shows a vote before the human casts')
    return {'id': name, 'bounds': frame, 'portrait': portrait, 'emblem': emblem, 'title': title,
            'surname': surname, 'weight_glyphs': None, 'choice': mark}


def ballot_paint(image, ocr, result):
    labels = ('YEA' if result else None, 'NAY', 'NAY', 'ABSTAIN', 'NAY', 'NAY', 'NAY')
    seats = [seat_paint(image, ocr, index, *values) for index, values in
             enumerate(zip(council.contract.LEADERS, contract.TITLES, labels, strict=True))]
    proposal = vote.painted_text(image, ocr, (462, 581, 560, 599), vote.CYAN, 'PROPOSAL')
    motion = vote.painted_text(image, ocr, (330, 601, 690, 620), vote.CYAN, 'GLOBAL TRADE PACT')
    description = vote.painted_text(image, ocr, (422, 621, 603, 637), vote.CYAN, 'COMMERCE RATES DOUBLED')
    tally = {'yea': vote.painted_text(image, ocr, (265, 636, 325, 653), (0, 255, 0), f'YEA: {int(result)}'),
             'nay': vote.painted_text(image, ocr, (707, 636, 761, 653), vote.RED, 'NAY: 5')}
    if result:
        outcome = vote.painted_text(image, ocr, (369, 515, 656, 539), vote.RED, 'MEASURE FAILS')
        outcome['frame'] = council.locate(image, (364, 512, 662, 541), vote.FRAMES)
        buttons = {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}
    else:
        outcome = None
        buttons = {}
        for name, (left, right) in zip(('yea', 'nay', 'abstain'), ((267, 430), (430, 593), (593, 758)), strict=True):
            buttons[name] = council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
    return {'proposal': proposal, 'motion': motion, 'description': description, 'tally': tally, 'seats': seats,
            'outcome': outcome, 'buttons': buttons}


def map_census(driver, geometry):
    native = maps.LOCATIONS.tiles_at_checkpoint(driver, geometry)
    tiles = native['tiles']
    masks = [row[6] for row in tiles]
    return {'tile_count': len(tiles),
            'visible_tile_count_by_player': [sum(bool(mask & (1 << owner)) for mask in masks) for owner in range(1, 8)],
            'tile_visibility_sha256': hashlib.sha256(canonical(masks).encode()).hexdigest(),
            'other_tile_fields_sha256': hashlib.sha256(canonical([row[:6] + row[7:] for row in tiles]).encode()).hexdigest()}


def observe(driver, vision, identities, frame, phase):
    previous, last = None, None
    deadline = time.monotonic() + 35
    index = contract.STEPS.index(phase)
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if diplomacy['session'] != 0 or diplomacy['modal'] != contract.MODALS[index]:
                raise VisionError('Original trade vote modal has not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(contract.SIZE):
                    raise ProtocolError('Original trade vote viewport dimensions changed')
                image = png.convert('RGB')
            ocr = vision.vision
            if index <= 1:
                native = council.read_native(driver, 'open-commlink' if index else 'initial', True, None)
                paint = {'map': DIP.map_paint(image, ocr, 'map')}
                if index:
                    paint['commlink'] = council.contact_paint(image, ocr, len(council.contract.CONTACTS))
            elif index <= 3:
                native = council.read_native(driver, 'open-council', True, None)
                paint = motion_paint(image, ocr, native, index - 2)
            else:
                root, election = governor.council_state(driver)
                native = {'council_window': root, 'election': election}
                if index == 6:
                    LIVE.read_ui(image, ocr, 'commlink', diplomacy)
                    lower = DIP.read_trees(driver)
                    native.update(commlink_widgets=lower['commlink_widgets'], focused_widget=lower['focused_widget'])
                    paint = {'map': DIP.map_paint(image, ocr, 'map'),
                             'commlink': council.contact_paint(image, ocr, len(council.contract.CONTACTS))}
                else:
                    paint = ballot_paint(image, ocr, index == 5)
                    buttons, focus = vote.registered_buttons(driver, paint['buttons'])
                    native.update(buttons=buttons, focused_button=focus)
        except VisionError as failure:
            previous, last = None, failure
        else:
            world = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
            world['diplomacy'] = diplomacy
            current = {'id': phase, 'world': world, 'native': native, 'paint': paint, 'map_census': map_census(driver, world['map'])}
            if current == previous:
                return current
            previous = current
        time.sleep(.3)
    raise ProtocolError(f'Original trade vote checkpoint {phase} did not settle: {last}')


def capture(case, args, directory, prior):
    baseline, = read_json(LIVE.CASES)['cases']
    fixture = case['input']['fixture']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        source = market.setup_source(driver)
        raw = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(raw)
        contacts = [{'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for owner, peer in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        trace = []
        for phase in case['input']['actions']:
            if phase == 'open-commlink':
                council.click_center(driver, trace[-1]['paint']['map']['commlink_button'])
            elif phase == 'open-agenda':
                council.click_center(driver, trace[-1]['paint']['commlink']['council'])
            elif phase == 'highlight-trade-pact':
                ORIGINAL.base.raw_key(driver, 'Down')
            elif phase in ('open-ballot', 'cast-yea', 'close-result'):
                control = 'yea' if phase == 'cast-yea' else 'ok'
                council.click_center(driver, trace[-1]['paint']['buttons'][control])
            trace.append(observe(driver, vision, identities, directory / f'{phase}.png', phase))
            (directory / 'progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
        contract.validate_output(output, prior, fixture)
        metadata = dict(driver.metadata, **source,
                        council_reference_sha256=hashlib.sha256(vote.contract.PRIOR.read_bytes()).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Global Trade Pact vote')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='global-trade-vote-', dir=args.artifacts))
    print(f'Original Global Trade Pact artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory, vote.prior_observation())
    if initial != fingerprint():
        raise ProtocolError('Original Global Trade Pact adapter changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
