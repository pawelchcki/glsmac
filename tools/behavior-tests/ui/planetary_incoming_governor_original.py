#!/usr/bin/env python3
"""Observe an original rival-initiated Governor election during Turn Complete."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_rival_expansion_stock_original as stock
from ui import planetary_council_cooldown_original as recall
from ui import planetary_global_trade_vote_original as trade
from ui import planetary_incoming_governor_contract as contract
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = trade.ORIGINAL, trade.LIVE, trade.DIP, trade.council, trade.vote
governor = trade.governor
NOTICE_INK = (92, 124, 188)


def fingerprint():
    digest = hashlib.sha256((recall.fingerprint() + stock.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def replay_trade(driver, vision, identities, directory, prior):
    prefix = []
    for phase, expected in zip(trade.contract.STEPS, prior['trace'], strict=True):
        if phase == 'open-commlink':
            council.click_center(driver, point['paint']['map']['commlink_button'])
        elif phase == 'open-agenda':
            council.click_center(driver, point['paint']['commlink']['council'])
        elif phase == 'highlight-trade-pact':
            ORIGINAL.base.raw_key(driver, 'Down')
        elif phase in ('open-ballot', 'cast-yea', 'close-result'):
            control = 'yea' if phase == 'cast-yea' else 'ok'
            council.click_center(driver, point['paint']['buttons'][control])
        point = trade.observe(driver, vision, identities, directory / f'prior-{phase}.png', phase)
        if point != expected:
            raise ProtocolError(f'Original incoming election changed the frozen Trade Pact at {phase}')
        prefix.append({'id': phase, 'sha256': council.contract.stamp(point)})
    return prefix, point


def notice_paint(image, ocr, native):
    heading = vote.painted_text(image, ocr, (414, 263, 614, 282), NOTICE_INK, 'PROTOCOL DIRECTOR')
    message = []
    areas = ((387, 288, 842, 308), (387, 329, 842, 350), (387, 369, 842, 390))
    for area, text in zip(areas, contract.NOTICE, strict=True):
        reading = DIP.lower.hud.text(image, area, NOTICE_INK, ocr)
        if reading == 'CHAIRMAN YANG CONVENES THE PLANETARY COUNCILL':
            reading = 'CHAIRMAN YANG CONVENES THE PLANETARY COUNCIL!'
        if reading != text:
            raise VisionError(f'Original incoming election notice reads {reading}')
        message.append({'text': reading, 'glyph_bounds': council.locate(image, area, {NOTICE_INK})})
    panels = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (171, 284, 380, 411), recall.EMBLEM_INK),
              'message': council.locate(image, (379, 285, 850, 399), vote.PANEL)}
    ok = next(row for row in native['popup_widgets'] if row['id'] == 'ok')
    return {'caption': heading, 'message': message, 'frames': panels,
            'ok': council.button_paint(image, ocr, ok['viewport_bounds'], 'OK'),
            'mission_year': trade.market.paint_map(image, ocr)['mission_year']}


def turn_paint(image, ocr):
    hud = DIP.lower.hud
    paint = trade.market.paint_map(image, ocr)
    paint['turn_button'] = hud.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT})
    paint['commlink_button'] = DIP.map_paint(image, ocr, 'map')['commlink_button']
    return paint


def native_board_buttons(driver, paint, control):
    buttons, focus = vote.registered_buttons(driver, {control: paint[control]})
    return {'buttons': buttons, 'focused_button': focus}


def observe(driver, vision, frame, phase):
    previous, last = None, None
    deadline = time.monotonic() + 35
    index = contract.STEPS.index(phase)
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        raw = ORIGINAL.native(driver)
        try:
            if (raw['turn'] != contract.TURNS[index] or diplomacy['modal'] != contract.MODALS[index]
                    or diplomacy['session'] or diplomacy['commlink']):
                raise VisionError('Original incoming Governor turn or modal has not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(contract.SIZE):
                    raise ProtocolError('Original incoming Governor viewport dimensions changed')
                image = png.convert('RGB')
            ocr = vision.vision
            root, election = governor.council_state(driver)
            if root['subtree_visible'] is not (3 <= index <= 6):
                raise VisionError('Original incoming Governor board has not settled')
            native = {'council_window': root, 'election': election}
            if index in (0, 1, 7):
                paint = turn_paint(image, ocr)
            elif index == 2:
                native.update(recall.modal_registry(driver, agenda=False))
                paint = notice_paint(image, ocr, native)
            elif index == 3:
                paint = council.ballot_paint(image, ocr)
                native.update(native_board_buttons(driver, paint, 'vote'))
            elif index in (4, 5):
                paint = governor.picker_paint(image, ocr, index - 4)
            else:
                paint = governor.result_paint(image, ocr)
                native.update(native_board_buttons(driver, paint, 'ok'))
        except VisionError as failure:
            previous, last = None, failure
        else:
            world = stock.colony_state(driver, raw)
            world['diplomacy'] = diplomacy
            current = {'id': phase, 'world': world, 'native': native, 'paint': paint,
                       'map_census': trade.map_census(driver, world['map'])}
            if current == previous:
                return current
            previous = current
        time.sleep(.3)
    raise ProtocolError(f'Original incoming election checkpoint {phase} did not settle: {last}')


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
        source = trade.market.setup_source(driver)
        initial = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(initial)
        contacts = [{'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for owner, peer in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        prefix, returned = replay_trade(driver, vision, identities, directory, prior)
        trace = []
        for phase in case['input']['actions']:
            if phase == 'close-commlink':
                council.click_center(driver, returned['paint']['map']['commlink_button'])
            elif phase == 'hold-scout':
                ORIGINAL.timing.hold_units(driver)
            elif phase == 'select-deirdre':
                ORIGINAL.base.raw_key(driver, 'Down')
            else:
                previous = trace[-1]['paint']
                control = {
                    'turn-complete-yang-call': 'turn_button', 'acknowledge-call': 'ok',
                    'open-candidate-picker': 'vote', 'acknowledge-election': 'ok',
                }
                bounds = previous['buttons']['ok'] if phase == 'cast-deirdre-vote' else previous[control[phase]]
                council.click_center(driver, bounds)
            trace.append(observe(driver, vision, directory / f'{phase}.png', phase))
            (directory / 'progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'shared_prefix': prefix, 'trace': trace}
        contract.validate_output(output, prior, fixture)
        return dict(driver.metadata, **source, prior_trade_sha256=hashlib.sha256(recall.contract.PRIOR.read_bytes()).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original incoming Governor election')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='incoming-governor-', dir=args.artifacts))
    print(f'Original incoming Governor election artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory, recall.preceding_vote())
    if initial != fingerprint():
        raise ProtocolError('Original incoming Governor recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
