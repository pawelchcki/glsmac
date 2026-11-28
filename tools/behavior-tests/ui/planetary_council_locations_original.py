#!/usr/bin/env python3
"""Record original Council availability and the first Governor ballot."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import hive_diplomacy_locations_original as dip
from ui import native_widget_tree as native
from ui import planetary_council_locations_contract as contract, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/planetary-council-locations.json'
CONTRACT = DIRECTORY / 'planetary-council-locations.md'
LIVE = dip.live
ORIGINAL = dip.ORIGINAL
COUNCIL = 0x006FEC80
COUNCIL_CLASS = 0x0066AAE8
BALLOT_BUTTONS = 0xD94
COUNCIL_PENDING = 0x00703DE8
COUNCIL_PROPOSALS = 0x00703DEC
COUNCIL_VOTES = 0x00703E0C
GOVERNOR = 0x009A6614
ORANGE_FACES = dip.ORANGE_FACES | {(232, 136, 8), (235, 92, 0)}
CONTACT_INK = ((0, 97, 235), (216, 224, 235), (255, 255, 0), (137, 166, 166), (224, 156, 28), (164, 176, 232))


def fingerprint():
    digest = hashlib.sha256(dip.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), CASES, CONTRACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def locate(image, box, colors):
    return spatial.measure_bounds(image, box, colors.__contains__)


def button_paint(image, ocr, box, label):
    bounds = locate(image, box, spatial.CONTROL_FILL)
    if dip.labels.read_label(dip.black_label(image, bounds, ocr), ocr) != label:
        raise VisionError(f'Original Council button label did not show {label}')
    return bounds


def contact_paint(image, ocr, count):
    contacts = []
    for index, (name, ink) in enumerate(zip(contract.CONTACTS[:count], CONTACT_INK[:count], strict=True)):
        y = 364 + 18 * index
        area = (893, y, 985, y + 17)
        if dip.lower.hud.text(image, area, ink, ocr) != f'{index + 1}. {name.upper()}':
            raise VisionError('Original Council contact list labels do not match the declared opening')
        contacts.append({'id': name, 'glyph_bounds': locate(image, area, {ink})})
    votes = (918, 495, 1005, 510)
    if dip.lower.hud.text(image, votes, (255, 255, 255), ocr) != 'VOTES: 1':
        raise VisionError('Original Council Commlink votes label has not settled')
    return {'contacts': contacts, 'votes_glyphs': locate(image, votes, {(255, 255, 255)}),
            'council': locate(image, (892, 470, 1019, 494), ORANGE_FACES),
            'list_frame': locate(image, (889, 361, 1022, 513), {(14, 34, 67)})}


def popup_paint(image, ocr, available):
    caption = LIVE.text(image, ocr, (414, 263, 614, 282))
    if caption != 'PROTOCOL DIRECTOR':
        raise VisionError('Original Council Protocol Director caption has not settled')
    line = LIVE.text(image, ocr, (387, 289, 841, 308))
    frames = {'caption': locate(image, (169, 256, 854, 285), {(49, 78, 44)}),
              'emblem': locate(image, (172, 284, 380, 410), {(30, 53, 30), (26, 47, 27)}),
              'message': locate(image, (379, 285, 850, 338), {(49, 78, 44)})}
    if not available:
        if 'CANNOT SUMMON' not in line or 'ALL ACTIVE PLAYERS' not in LIVE.text(image, ocr, (387, 310, 682, 328)):
            raise VisionError('Original Council contact limitation has not settled')
        return {'caption': caption, 'frames': frames, 'reason': 'all-active-players-need-commlink', 'choices': [],
                'buttons': {'ok': button_paint(image, ocr, (179, 419, 842, 444), 'OK')}}
    if 'SELECT A MOTION' not in line or 'PLANETARY COUNCIL' not in line:
        raise VisionError('Original Council motion dialog has not settled')
    option = locate(image, (179, 417, 841, 444), spatial.CONTROL_FILL)
    label_region = (185, 423, 373, 437)
    if dip.labels.read_label(dip.labels.label_mask(image, label_region, (0, 0, 0), ocr), ocr) != 'ELECT PLANETARY GOVERNOR':
        raise VisionError('Original Council default agenda label has not settled')
    buttons = {'ok': button_paint(image, ocr, (178, 447, 510, 473), 'OK'),
               'cancel': button_paint(image, ocr, (512, 447, 840, 473), 'CANCEL')}
    return {'caption': caption, 'frames': frames, 'reason': None, 'buttons': buttons,
            'choices': [{'id': 'elect-planetary-governor', 'bounds': option,
                         'glyph_bounds': locate(image, label_region, {(0, 0, 0)}),
                         'highlighted': image.getpixel((600, 425)) in dip.SELECTION_FACE}]}


def ballot_paint(image, ocr):
    text_ink = (71, 144, 161)
    proposal_box = (400, 601, 630, 625)
    proposal = dip.lower.hud.text(image, proposal_box, text_ink, ocr)
    if proposal != 'ELECT PLANETARY GOVERNOR':
        raise VisionError('Original Governor ballot proposal has not settled')
    seats = []
    for index, name in enumerate(contract.LEADERS):
        left = 153 + index * 103
        frame = locate(image, (left, 184, left + 100, 474), {(35, 59, 34)})
        portrait_region = (left + 2, 190, left + 98, 305)
        portrait = spatial.measure_bounds(image, portrait_region, lambda pixel: max(pixel) > 30)
        vote_box = (left + 14, 423, left + 90, 443)
        votes = dip.lower.hud.text(image, vote_box, text_ink, ocr)
        if votes not in ('1 VOTE', '2 VOTES'):
            raise VisionError('Original Governor ballot vote count has not settled')
        seats.append({'id': name, 'bounds': frame, 'portrait': portrait, 'votes': int(votes[0]),
                      'vote_glyphs': locate(image, vote_box, {text_ink})})
    return {'proposal': proposal, 'proposal_glyphs': locate(image, proposal_box, {text_ink}), 'seats': seats,
            'vote': button_paint(image, ocr, (267, 654, 758, 679), 'VOTE')}


def read_native(driver, step, available, vote_paint):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        map_root = memory.address(dip.map_gui.MAP_ROOT)
        council = memory.address(COUNCIL)
        if memory.word(council) != memory.address(COUNCIL_CLASS):
            raise ProtocolError('Original Governor ballot root has an unexpected native class')
        root, = native.collect(memory, council, lambda *_: ('council-window', 'council-window'))
        if memory.word(council + native.WIN_PARENT) != (map_root if root['subtree_visible'] else 0):
            raise ProtocolError('Original Governor ballot root has an unexpected map parent')
        council_fields = {'governor': memory.image_word(GOVERNOR, signed=True),
                          'pending': memory.image_word(COUNCIL_PENDING, signed=True),
                          'proposals': list(struct.unpack('<8i', memory.read(memory.address(COUNCIL_PROPOSALS), 32))),
                          'votes': list(struct.unpack('<8i', memory.read(memory.address(COUNCIL_VOTES), 32)))}
        popup, native_list, vote = [], None, None
        if step == 'open-council':
            count = memory.word(map_root + native.WIN_CHILD_COUNT)
            if not 0 <= count <= native.WIN_CHILD_CAPACITY:
                raise ProtocolError('Original Council map has an invalid registry count')
            links = [memory.word(map_root + native.WIN_CHILDREN + index * 4) for index in range(count)]
            dialogs = [address for address in links if memory.word(address) == memory.address(dip.DIALOG_CLASS)
                       and memory.word(address + native.WIN_VISIBLE) & 1]
            if len(dialogs) != 1:
                raise VisionError('Original Protocol Director popup has not registered')
            owner, = dialogs
            if memory.word(owner + native.WIN_PARENT) != map_root:
                raise ProtocolError('Original Protocol Director popup has an unexpected map owner')

            def role(address, _parent, index):
                nonlocal native_list
                if address == owner:
                    return 'protocol-director', 'modal-dialog'
                kind = memory.word(address)
                if kind == memory.address(dip.LIST_CLASS):
                    native_list = {'count': memory.word(address + dip.LIST_COUNT, signed=True),
                                   'selected': memory.word(address + dip.LIST_SELECTION, signed=True)}
                    return 'agenda-list', 'choice-list'
                if kind == memory.address(dip.lower.FLAT_BUTTON_CLASS) and index in (0, 1):
                    return ('cancel' if available and index == 0 else 'ok'), 'flat-button'
                return None

            popup = native.collect(memory, owner, role)
        if step == 'open-ballot':
            hud = memory.address(dip.lower.HUD_ROOT)
            candidates = {council + BALLOT_BUTTONS + index * dip.lower.FLAT_BUTTON_SIZE: index for index in range(6)}
            members = {}

            def identify(current, _parent, _slot):
                if current == hud:
                    return 'lower-hud', 'main-interface'
                if current not in candidates:
                    return None
                if memory.word(current) != memory.address(dip.lower.FLAT_BUTTON_CLASS):
                    raise ProtocolError('Original Governor ballot member differs from verified FlatButton class')
                name = f'council-button-{candidates[current]}'
                members[name] = current
                return name, 'flat-button'

            registered = native.collect(memory, hud, identify)
            matching = [node for node in registered if node['id'] in members and node['subtree_visible']
                        and node['viewport_bounds'] == vote_paint]
            if len(matching) != 1:
                raise VisionError('Original Governor ballot Vote control has not registered at the measured location')
            match, = matching
            vote = dict(match, id='vote')
            focus = memory.image_word(dip.faction_setup_native.FOCUSED_CONTROL)
            focused = 'vote' if focus == members[match['id']] else None
            contacts = []
        else:
            lower = dip.read_trees(driver)
            contacts = lower['commlink_widgets']
            focused = lower['focused_widget']['id']
        return {'popup_widgets': popup, 'native_list': native_list, 'council_window': root, 'vote_widget': vote,
                'commlink_widgets': contacts, 'council_fields': council_fields, 'native_focus': focused}
    finally:
        memory.close()


def observe(driver, vision, identities, frame, step, contacts):
    deadline = time.monotonic() + 35
    previous, last = None, None
    available = len(contacts) == 6
    modal = step in ('open-council', 'open-ballot')
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if diplomacy['modal'] != int(modal) or diplomacy['session'] != 0:
                raise VisionError('Original Council modal has not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(contract.SIZE):
                    raise ProtocolError('Original Council screenshot is outside its declared viewport')
                image = png.convert('RGB')
            ocr = vision.vision
            main = popup_paint(image, ocr, available) if step == 'open-council' else (
                ballot_paint(image, ocr) if step == 'open-ballot' else None)
            geometry = read_native(driver, step, available, main['vote'] if step == 'open-ballot' else None)
            if geometry['council_window']['subtree_visible'] is not (step == 'open-ballot'):
                raise VisionError('Original Council ballot runtime has not settled')
            contacts_view = contact_paint(image, ocr, len(contacts)) if geometry['commlink_widgets'] else None
        except VisionError as failure:
            previous, last = None, failure
            time.sleep(.25)
            continue
        state = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
        state['diplomacy'] = diplomacy
        point = {'id': step, 'state_sha256': contract.stamp(state), 'main_paint': main,
                 'commlink_paint': contacts_view, **geometry}
        current = state, point
        if current == previous:
            return current
        previous = current
        time.sleep(.35)
    raise ProtocolError(f'Original Council checkpoint {step} did not settle: {last}')


def click_center(driver, bounds):
    left, top, right, bottom = bounds
    driver.click((left + right) // 2, (top + bottom) // 2)


def capture(case, args, path, original_opening):
    data = case['input']
    contacts = data['gaian_known_contacts']
    setup = [{'from': source, 'to': target, 'prior_status': 0, 'initial_status': 8}
             for rival in contacts for source, target in ((1, rival), (rival, 1))]
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, path)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == '.mp':
                candidate.unlink()
        map_data = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        first = ORIGINAL.setup(driver, observer, vision, path, original_opening['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(first)
        LIVE.stage_contact(driver, setup)
        trace = []
        baseline = None
        ballot = None
        for action in ('initial', *data['actions']):
            if action == 'open-commlink':
                driver.click(*LIVE.ACTIONS['open-commlink'][0])
            elif action == 'open-council':
                click_center(driver, trace[-1]['commlink_paint']['council'])
            elif action in ('acknowledge-notice', 'open-ballot'):
                click_center(driver, trace[-1]['main_paint']['buttons']['ok'])
            state, point = observe(driver, vision, identities, path / f'{action}.png', action, contacts)
            if baseline is None:
                baseline = state
            if action == 'open-ballot':
                ballot = state
            trace.append(point)
            (path / 'location-progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'baseline': baseline,
                  'ballot_state': ballot, 'trace': trace}
        contract.validate_output(output, data)
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Council location inputs')
    initial = fingerprint()
    original_case, = LIVE.read_json(LIVE.CASES)['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='planetary-council-', dir=args.artifacts))
    print(f'Original Planetary Council location artifacts: {directory}', file=sys.stderr, flush=True)
    results = []
    first_metadata = None
    for case in request['cases']:
        identity = case['id']
        path = directory / identity
        path.mkdir()
        metadata, output = capture(case, args, path, original_case['input'])
        if first_metadata is not None and metadata != first_metadata:
            raise ProtocolError('Original Council recording sources changed between the two contact profiles')
        first_metadata = metadata
        results.append({'id': identity, 'status': 'ok', 'output': output})
    if fingerprint() != initial:
        raise ProtocolError('Original Council location recorder changed during execution')
    write_response(dict(first_metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Council availability, selected agenda and uncast Governor ballot.'), results)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Planetary Council location trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
