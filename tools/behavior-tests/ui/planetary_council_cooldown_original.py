#!/usr/bin/env python3
"""Observe a same-year Council recall after an original failed Trade Pact."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_council_cooldown_contract as contract
from ui import planetary_global_trade_vote_original as trade
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = trade.ORIGINAL, trade.LIVE, trade.DIP, trade.council, trade.vote
NOTICE_INK = (92, 124, 188)
NOTICE_AREAS = ((386, 290, 841, 308), (386, 310, 841, 329), (386, 330, 841, 350))
EMBLEM_INK = {(53, 61, 115), (0, 0, 128)}


def fingerprint():
    digest = hashlib.sha256(trade.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def preceding_vote():
    record = read_json(contract.PRIOR)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != trade.fingerprint():
        raise ProtocolError('Original Council cooldown needs the repeat-verified failed Trade Pact')
    return validate_observations(record, read_json(trade.contract.CASES))[contract.PRIOR_CASE]


def modal_registry(driver, agenda):
    tree = council.native
    memory = ORIGINAL.NativeMemory(driver)
    try:
        map_root = memory.address(DIP.map_gui.MAP_ROOT)
        if memory.word(map_root) != memory.address(DIP.map_gui.MAP_ROOT_CLASS):
            raise ProtocolError('Original Council cooldown has an unexpected map class')
        count = memory.word(map_root + tree.WIN_CHILD_COUNT)
        if not 0 <= count <= tree.WIN_CHILD_CAPACITY:
            raise ProtocolError('Original Council cooldown map has an invalid registry count')
        links = [memory.word(map_root + tree.WIN_CHILDREN + index * 4) for index in range(count)]
        dialogs = [address for address in links if memory.word(address) == memory.address(DIP.DIALOG_CLASS)
                   and memory.word(address + tree.WIN_VISIBLE) & 1]
        if len(dialogs) != 1:
            raise VisionError('Original Council cooldown needs one visible dialog in the map registry')
        owner, = dialogs
        if memory.word(owner + tree.WIN_PARENT) != map_root:
            raise ProtocolError('Original Council cooldown dialog has an unexpected map parent')

        native_list = None

        def role(address, parent, index):
            nonlocal native_list
            if address == owner:
                return 'protocol-director', 'modal-dialog'
            kind = memory.word(address)
            if parent == 'protocol-director' and kind == memory.address(DIP.LIST_CLASS):
                native_list = {'count': memory.word(address + DIP.LIST_COUNT, signed=True),
                               'selected': memory.word(address + DIP.LIST_SELECTION, signed=True)}
                return 'agenda-list', 'choice-list'
            if parent == 'protocol-director' and kind == memory.address(DIP.lower.FLAT_BUTTON_CLASS) and index in (0, 1):
                return ('cancel' if agenda and index == 0 else 'ok'), 'flat-button'
            return None

        nodes = tree.collect(memory, owner, role)
        expected = {'protocol-director', 'ok', 'cancel', 'agenda-list'} if agenda else {'protocol-director', 'ok'}
        if {node['id'] for node in nodes} != expected:
            raise VisionError('Original Council cooldown dialog controls have not settled')
        return {'popup_widgets': nodes, 'native_list': native_list}
    finally:
        memory.close()


def notice_paint(image, ocr, native):
    caption = vote.painted_text(image, ocr, (414, 263, 614, 282), NOTICE_INK, 'PROTOCOL DIRECTOR')
    message = []
    for area, expected in zip(NOTICE_AREAS, contract.NOTICE, strict=True):
        reading = DIP.lower.hud.text(image, area, NOTICE_INK, ocr).replace('M.¥.', 'M.Y.')
        if reading != expected:
            raise VisionError(f'Original Council cooldown notice line differs: {reading}')
        message.append({'text': expected, 'glyph_bounds': council.locate(image, area, {NOTICE_INK})})
    frames = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (171, 284, 380, 411), EMBLEM_INK),
              'message': council.locate(image, (379, 285, 850, 358), vote.PANEL)}
    ok = next(row for row in native['popup_widgets'] if row['id'] == 'ok')
    return {'caption': caption, 'message': message, 'frames': frames, 'choices': [],
            'buttons': {'ok': council.button_paint(image, ocr, ok['viewport_bounds'], 'OK')}}


def observe(driver, vision, identities, frame, step):
    index = contract.ADDITIONAL_STEPS.index(step)
    modal = index < 3
    previous, last = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if diplomacy['modal'] != int(modal) or diplomacy['session'] != 0:
                raise VisionError('Original Council cooldown modal has not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(trade.contract.SIZE):
                    raise ProtocolError('Original Council cooldown viewport dimensions changed')
                image = png.convert('RGB')
            ocr = vision.vision
            root, election = trade.governor.council_state(driver)
            if root['subtree_visible']:
                raise VisionError('Original Council cooldown unexpectedly shows a ballot')
            native = {'council_window': root, 'election': election}
            if modal:
                native.update(modal_registry(driver, agenda=index < 2))
                paint = trade.motion_paint(image, ocr, native, index) if index < 2 else notice_paint(image, ocr, native)
            else:
                LIVE.read_ui(image, ocr, 'commlink', diplomacy)
                lower = DIP.read_trees(driver)
                native.update(commlink_widgets=lower['commlink_widgets'], focused_widget=lower['focused_widget'])
                paint = {'map': DIP.map_paint(image, ocr, 'map'),
                         'commlink': council.contact_paint(image, ocr, len(council.contract.CONTACTS))}
        except VisionError as failure:
            previous, last = None, failure
        else:
            world = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
            world['diplomacy'] = diplomacy
            current = {'id': step, 'world': world, 'native': native, 'paint': paint,
                       'map_census': trade.map_census(driver, world['map'])}
            if current == previous:
                return current
            previous = current
        time.sleep(.3)
    raise ProtocolError(f'Original Council cooldown checkpoint {step} did not settle: {last}')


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
        raw = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(raw)
        contacts = [{'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for owner, peer in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        trace = []
        for phase in case['input']['actions']:
            if phase == 'open-commlink':
                council.click_center(driver, trace[-1]['paint']['map']['commlink_button'])
            elif phase in ('open-agenda', 'reopen-agenda'):
                council.click_center(driver, trace[-1]['paint']['commlink']['council'])
            elif phase in ('highlight-trade-pact', 'highlight-repeated-trade-pact'):
                ORIGINAL.base.raw_key(driver, 'Down')
            elif phase == 'select-blocked-trade-pact':
                ORIGINAL.base.raw_key(driver, 'Return')
            elif phase in ('open-ballot', 'cast-yea', 'close-result', 'close-cooldown-notice'):
                control = 'yea' if phase == 'cast-yea' else 'ok'
                council.click_center(driver, trace[-1]['paint']['buttons'][control])
            observe_step = trade.observe if phase in trade.contract.STEPS else observe
            trace.append(observe_step(driver, vision, identities, directory / f'{phase}.png', phase))
            (directory / 'progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': trade.contract.SIZE, 'trace': trace}
        contract.validate_output(output, prior, fixture)
        metadata = dict(driver.metadata, **source, prior_trade_sha256=hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest(),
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
        raise ProtocolError('Undeclared original Council cooldown vote')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='council-cooldown-', dir=args.artifacts))
    print(f'Original Council cooldown artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory, preceding_vote())
    if initial != fingerprint():
        raise ProtocolError('Original Council cooldown adapter changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
