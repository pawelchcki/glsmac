#!/usr/bin/env python3
"""Record the original Supreme Leader motion, affirmative ballot, and settled result."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_drop_pods_range_original as drop
from ui import planetary_council_locations_original as council
from ui import planetary_governor_vote_original as governor
from ui import planetary_supreme_leader_vote_contract as contract, spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP = council.ORIGINAL, council.LIVE, council.dip
GREEN, RED = (16, 228, 0), (255, 0, 0)
CYAN = (71, 144, 161)
FRAMES = {(35, 59, 34)}
PANEL = {(49, 78, 44)}
VOTE_FACE = {'YEA': {(116, 156, 56), (73, 108, 61)}, 'NAY': {(224, 44, 20), (136, 12, 12)}}


def fingerprint():
    digest = hashlib.sha256((governor.fingerprint() + drop.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prior_observation():
    data = read_json(contract.PRIOR)
    if data['repeat'] != 2 or data['reference']['adapter_sha256'] != council.fingerprint():
        raise ProtocolError('Original Supreme Leader motion needs the accepted Council fixture')
    return validate_observations(data, read_json(council.CASES))[contract.PRIOR_CASE]


def painted_text(image, ocr, area, ink, text):
    bounds = council.locate(image, area, {ink})
    try:
        measured = DIP.lower.hud.text(image, area, ink, ocr)
    except VisionError:
        measured = None
    if measured != text:
        crop = image.crop(bounds)
        mask = ocr.Image.new('L', crop.size, 255)
        mask.putdata([0 if pixel == ink else 255 for pixel in crop.getdata()])
        mask = ocr.ImageOps.expand(mask, 8, 255)
        votes = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.NEAREST))
                 for scale in (2, 3, 4)]
        if votes.count(text) < 2:
            raise VisionError(f'Original Supreme Leader paint differs from {text}: {measured}, {votes}')
    return {'text': text, 'glyph_bounds': bounds}


def motion_paint(image, ocr, geometry, selected):
    if geometry['native_list'] != {'count': 2, 'selected': selected}:
        raise VisionError('Original Supreme Leader agenda is not at the observed selection')
    caption = LIVE.text(image, ocr, (414, 263, 614, 282))
    line = LIVE.text(image, ocr, (387, 289, 841, 308))
    if caption != 'PROTOCOL DIRECTOR' or 'PLANETARY COUNCIL' not in line or 'SELECT A MOTION' not in line:
        raise VisionError('Original Supreme Leader agenda topic has not settled')
    nodes = {node['id']: node for node in geometry['popup_widgets']}
    left, top, right, _ = nodes['agenda-list']['viewport_bounds']
    entries = []
    for index, label in enumerate(contract.MOTIONS):
        y = top + 22 * index
        bounds = council.locate(image, (left, y, right, y + 22), spatial.CONTROL_FILL)
        region = (left + 2, bounds[1] + 2, left + 280, bounds[3] - 2)
        text = DIP.labels.read_label(DIP.labels.label_mask(image, region, (0, 0, 0), ocr), ocr)
        highlight = image.getpixel((600, y + 6)) in DIP.SELECTION_FACE
        if text != label or highlight is not (index == selected):
            raise VisionError(f'Original Supreme Leader agenda text or highlight differs at {index}: {text}')
        entries.append({'index': index, 'label': label, 'highlighted': highlight, 'bounds': bounds,
                        'glyph_bounds': council.locate(image, region, {(0, 0, 0)})})
    buttons = {name: council.button_paint(image, ocr, nodes[name]['viewport_bounds'], name.upper())
               for name in ('ok', 'cancel')}
    frames = {'caption': council.locate(image, (169, 256, 854, 285), PANEL),
              'emblem': council.locate(image, (172, 284, 380, 410), {(30, 53, 30), (26, 47, 27)}),
              'message': council.locate(image, (379, 285, 850, 338), PANEL)}
    return {'caption': caption, 'frames': frames, 'choices': entries, 'buttons': buttons}


def vote_seat(image, ocr, index, name, choice):
    left = 153 + index * 103
    frame = council.locate(image, (left, 184, left + 100, 474), FRAMES)
    portrait = spatial.measure_bounds(image, (left + 2, 190, left + 98, 305), lambda pixel: max(pixel) > 30)
    emblem = spatial.measure_bounds(image, (left + 3, 343, left + 97, 423), lambda pixel: max(pixel) > 40)
    surname = painted_text(image, ocr, (left + 5, 320, left + 95, 337), CYAN, name.upper())
    weight = contract.WEIGHTS[index]
    count = painted_text(image, ocr, (left + 14, 423, left + 90, 443), CYAN, '1 VOTE' if weight == 1 else '2 VOTES')
    response = None
    if choice:
        bounds = spatial.measure_bounds(image, (left + 4, 446, left + 99, 470), VOTE_FACE[choice].__contains__)
        if DIP.labels.read_label(DIP.black_label(image, bounds, ocr), ocr) != choice:
            raise VisionError('Original Supreme Leader seat vote differs from its displayed choice')
        response = {'label': choice, 'bounds': bounds}
    return {'id': name, 'bounds': frame, 'portrait': portrait, 'emblem': emblem, 'surname': surname,
            'weight': weight, 'weight_glyphs': count['glyph_bounds'], 'choice': response}


def ballot_paint(image, ocr, result):
    seats = [vote_seat(image, ocr, index, name, ('YEA' if result else None) if index == 0 else 'NAY')
             for index, name in enumerate(council.contract.LEADERS)]
    proposal = painted_text(image, ocr, (462, 581, 560, 599), GREEN, 'PROPOSAL')
    motion = painted_text(image, ocr, (367, 601, 661, 621), GREEN, contract.MOTIONS[1])
    candidate = painted_text(image, ocr, (451, 621, 573, 637), GREEN, 'VICTORY: DEIRDRE')
    tally = {'yea': painted_text(image, ocr, (265, 636, 317, 653), (0, 255, 0), f'YEA: {int(result)}'),
             'nay': painted_text(image, ocr, (707, 636, 761, 653), RED, 'NAY: 7')}
    if result:
        outcome = painted_text(image, ocr, (369, 515, 656, 539), RED, contract.FAILURE)
        outcome['frame'] = council.locate(image, (364, 512, 662, 541), FRAMES)
        controls = {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}
    else:
        outcome = None
        controls = {}
        for name, (left, right) in zip(('yea', 'nay', 'abstain'), ((267, 430), (430, 593), (593, 758)), strict=True):
            controls[name] = council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
    return {'proposal': proposal, 'motion': motion, 'candidate': candidate, 'tally': tally, 'seats': seats,
            'outcome': outcome, 'buttons': controls}


def registered_buttons(driver, buttons):
    registered = {}
    focus = None
    for name, bounds in buttons.items():
        geometry = council.read_native(driver, 'open-ballot', True, bounds)
        registered[name] = dict(geometry['vote_widget'], id=name)
        if geometry['native_focus'] == 'vote':
            focus = name
    return registered, focus


def observe(driver, vision, identities, frame, phase):
    previous, last = None, None
    deadline = time.monotonic() + 35
    index = contract.STEPS.index(phase)
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if diplomacy['session'] != 0 or diplomacy['modal'] != contract.MODALS[index]:
                raise VisionError('Original Supreme Leader modal has not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(contract.SIZE):
                    raise ProtocolError('Original Supreme Leader viewport dimensions changed')
                image = png.convert('RGB')
            ocr = vision.vision
            if index <= 1:
                geometry = council.read_native(driver, 'open-commlink' if index else 'initial', True, None)
                paint = {'map': DIP.map_paint(image, ocr, 'map')}
                if index:
                    paint['commlink'] = council.contact_paint(image, ocr, len(council.contract.CONTACTS))
            elif index <= 3:
                geometry = council.read_native(driver, 'open-council', True, None)
                paint = motion_paint(image, ocr, geometry, index - 2)
            else:
                root, election = governor.council_state(driver)
                geometry = {'council_window': root, 'election': election}
                if index == 6:
                    LIVE.read_ui(image, ocr, 'commlink', diplomacy)
                    lower = DIP.read_trees(driver)
                    geometry.update(commlink_widgets=lower['commlink_widgets'], focused_widget=lower['focused_widget'])
                    paint = {'map': DIP.map_paint(image, ocr, 'map'),
                             'commlink': council.contact_paint(image, ocr, len(council.contract.CONTACTS))}
                else:
                    paint = ballot_paint(image, ocr, index == 5)
                    buttons, focus = registered_buttons(driver, paint['buttons'])
                    geometry.update(buttons=buttons, focused_button=focus)
        except VisionError as failure:
            previous, last = None, failure
        else:
            state = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
            state['diplomacy'] = diplomacy
            current = {'id': phase, 'world': state, 'native': geometry, 'paint': paint}
            if current == previous:
                return current
            previous = current
        time.sleep(.3)
    raise ProtocolError(f'Original Supreme Leader checkpoint {phase} did not settle: {last}')


def capture(case, args, path, reference):
    baseline, = read_json(LIVE.CASES)['cases']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, path)
        cleanup.callback(driver.close)
        fixture = case['input']['fixture']
        source = drop.source_fixture(driver.work / 'game', fixture)
        raw = ORIGINAL.setup(driver, observer, vision, path, baseline['input']['fixture']['reference_rng_seed'])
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
            elif phase == 'highlight-supreme-leader':
                ORIGINAL.base.raw_key(driver, 'Down')
            elif phase == 'open-ballot':
                council.click_center(driver, trace[-1]['paint']['buttons']['ok'])
            elif phase == 'cast-yea':
                council.click_center(driver, trace[-1]['paint']['buttons']['yea'])
            elif phase == 'close-result':
                council.click_center(driver, trace[-1]['paint']['buttons']['ok'])
            trace.append(observe(driver, vision, identities, path / f'{phase}.png', phase))
            (path / 'progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
        contract.validate_output(output, reference, fixture)
        metadata = dict(driver.metadata, **source, council_reference_sha256=hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest(),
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
        raise ProtocolError('Undeclared original Supreme Leader vote scenario')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='supreme-leader-', dir=args.artifacts))
    print(f'Original Supreme Leader artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory, prior_observation())
    if fingerprint() != initial:
        raise ProtocolError('Original Supreme Leader recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as failure:
        print(f'Original Supreme Leader capture failed: {failure}', file=sys.stderr)
        raise
