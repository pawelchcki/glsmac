#!/usr/bin/env python3
"""Record original candidate selection, Governor tally, and return to map."""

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

from compare import validate_observations
from protocol import ProtocolError, load_request, write_response
from ui import native_widget_tree as native, planetary_council_locations_original as council
from ui import planetary_governor_vote_contract as contract, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/planetary-governor-vote.json'
CONTRACT = DIRECTORY / 'planetary-governor-vote.md'
PRIOR_RECORD = DIRECTORY / 'observations/smacx-gog-2.0-planetary-council-locations.json'
ORIGINAL = council.ORIGINAL
LIVE = council.LIVE
DIP = council.dip
PROPOSAL = 0xA1C
FACTION_VOTES = 0xA54
VOTE_WEIGHTS = 0xA74


def fingerprint():
    digest = hashlib.sha256(council.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), CASES, CONTRACT, PRIOR_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def council_state(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        address = memory.address(council.COUNCIL)
        if (memory.word(address) != memory.address(council.COUNCIL_CLASS)
                or memory.word(address + native.WIN_PARENT) != memory.address(DIP.map_gui.MAP_ROOT)):
            raise ProtocolError('Original Governor result window has an unexpected native class or owner')

        def row(offset):
            return list(struct.unpack('<8i', memory.read(address + offset, 32)))

        proposal, candidate, outcome, old_governor = struct.unpack('<4i', memory.read(address + PROPOSAL, 16))
        current = {'governor': memory.image_word(council.GOVERNOR, signed=True), 'proposal_code': proposal,
                   'candidate_slot': candidate, 'outcome_code': outcome, 'previous_governor': old_governor,
                   'faction_votes': row(FACTION_VOTES)[1:], 'vote_weights': row(VOTE_WEIGHTS)[1:],
                   'pending': memory.image_word(council.COUNCIL_PENDING, signed=True),
                   'proposal_slots': list(struct.unpack('<8i', memory.read(memory.address(council.COUNCIL_PROPOSALS), 32))),
                   'vote_slots': list(struct.unpack('<8i', memory.read(memory.address(council.COUNCIL_VOTES), 32)))}
        root, = native.collect(memory, address, lambda *_: ('council-window', 'council-window'))
        return root, current
    finally:
        memory.close()


def picker_paint(image, ocr, selected):
    caption = LIVE.text(image, ocr, (418, 200, 611, 222))
    if caption != 'ELIGIBLE CANDIDATES':
        raise VisionError('Original Governor candidate picker title has not settled')
    frames = {'caption': council.locate(image, (171, 198, 850, 224), {(49, 78, 44)}),
              'emblem': council.locate(image, (175, 224, 382, 349), {(30, 53, 30), (26, 47, 27)}),
              'message': council.locate(image, (380, 226, 852, 353), {(49, 78, 44)})}
    choices = []
    for index, name in enumerate(contract.CANDIDATES):
        y = 355 + 22 * index
        bounds = council.locate(image, (178, y - 2, 842, y + 21), spatial.CONTROL_FILL)
        region = (185, bounds[1] + 2, 337, bounds[3] - 2)
        text = DIP.labels.read_label(DIP.labels.label_mask(image, region, (0, 0, 0), ocr), ocr)
        highlighted = image.getpixel((785, y + 10)) in DIP.SELECTION_FACE
        if text != name.upper() or highlighted is not (index == selected):
            raise VisionError('Original Governor candidate label or highlight has not settled')
        choices.append({'id': name, 'index': index, 'bounds': bounds, 'highlighted': highlighted,
                        'glyph_bounds': council.locate(image, region, {(0, 0, 0)})})
    buttons = {'ok': council.button_paint(image, ocr, (180, 541, 511, 570), 'OK'),
               'cancel': council.button_paint(image, ocr, (512, 541, 843, 570), 'CANCEL')}
    return {'caption': caption, 'frames': frames, 'choices': choices, 'buttons': buttons}


def result_paint(image, ocr):
    region = (441, 517, 588, 535)
    winner = LIVE.text(image, ocr, region)
    if winner != 'LAL ELECTED':
        raise VisionError('Original Governor election result has not settled')
    outcome = {'text': winner, 'glyph_bounds': council.locate(image, region, {(164, 176, 232)}),
               'frame': council.locate(image, (364, 512, 662, 541), {(35, 59, 34)})}
    columns = ((149, 251), (251, 351), (351, 451), (451, 573), (573, 673), (673, 773), (773, 873))
    seats = []
    for name, (left, right) in zip(contract.RESULT_SEATS, columns, strict=True):
        bounds = council.locate(image, (left, 186, right, 511), {(35, 59, 34)})
        seats.append({'id': name, 'bounds': bounds})
    return {'outcome': outcome, 'seats': seats, 'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}


def observe(driver, vision, identities, frame, step):
    deadline = time.monotonic() + 35
    previous, last = None, None
    index = contract.STEPS.index(step)
    modal = (2, 2, 1, 0)[index]
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = LIVE.native_diplomacy(driver)
        try:
            if diplomacy['modal'] != modal or diplomacy['session'] != 0:
                raise VisionError('Original Governor vote modal has not settled')
            root, election = council_state(driver)
            if root['subtree_visible'] is not (index < 3) or election != contract.election_state(index >= 2):
                raise VisionError('Original Governor native election fields have not settled')
            with vision.Image.open(frame) as png:
                if png.size != tuple(contract.SIZE):
                    raise ProtocolError('Original Governor vote viewport dimensions changed')
                image = png.convert('RGB')
            ocr = vision.vision
            result_button = None
            returned_commlink = None
            if index < 2:
                paint = picker_paint(image, ocr, index)
            elif index == 2:
                paint = result_paint(image, ocr)
                found = council.read_native(driver, 'open-ballot', True, paint['ok'])
                result_button = dict(found['vote_widget'], id='ok')
            else:
                LIVE.read_ui(image, ocr, 'commlink', diplomacy)
                paint = DIP.map_paint(image, ocr, 'returned-to-map')
                lower = DIP.read_trees(driver)
                returned_commlink = {'commlink_widgets': lower['commlink_widgets'],
                                     'commlink_paint': council.contact_paint(image, ocr, len(council.contract.CONTACTS)),
                                     'focused_widget': lower['focused_widget']}
        except VisionError as failure:
            previous, last = None, failure
            time.sleep(.25)
            continue
        state = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
        state['diplomacy'] = diplomacy
        point = {'id': step, 'state_sha256': council.contract.stamp(state), 'election': election,
                 'council_window': root, 'result_button': result_button, 'paint': paint,
                 'returned_commlink': returned_commlink}
        current = point, state
        if current == previous:
            return current
        previous = current
        time.sleep(.35)
    raise ProtocolError(f'Original Governor vote checkpoint {step} did not settle: {last}')


def reference(case):
    suite = LIVE.read_json(council.CASES)
    name = case['input']['opening_reference']
    sources = validate_observations(LIVE.read_json(PRIOR_RECORD), suite)
    scenario = next(row['input'] for row in suite['cases'] if row['id'] == name)
    return scenario, sources[name]


def matching_ballot(driver, vision, identities, path, scenario, source):
    prefix = []
    contacts = scenario['gaian_known_contacts']
    for action, expected in zip(('initial', *scenario['actions']), source['trace'], strict=True):
        if action == 'open-commlink':
            driver.click(*LIVE.ACTIONS['open-commlink'][0])
        elif action == 'open-council':
            council.click_center(driver, point['commlink_paint']['council'])
        elif action == 'open-ballot':
            council.click_center(driver, point['main_paint']['buttons']['ok'])
        state, point = council.observe(driver, vision, identities, path / f'{action}.png', action, contacts)
        if point != expected:
            raise ProtocolError(f'Original Governor vote shared Council prefix differs at {action}')
        prefix.append({'id': action, 'sha256': council.contract.stamp(point)})
    if state != source['ballot_state']:
        raise ProtocolError('Original Governor vote does not start from the frozen Council world')
    return prefix, point


def capture(case, args, path):
    scenario, source = reference(case)
    contacts = [{'from': owner, 'to': target, 'prior_status': 0, 'initial_status': 8}
                for rival in scenario['gaian_known_contacts'] for owner, target in ((1, rival), (rival, 1))]
    baseline, = LIVE.read_json(LIVE.CASES)['cases']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, path)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        terrain = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        initial = ORIGINAL.setup(driver, observer, vision, path, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(initial)
        LIVE.stage_contact(driver, contacts)
        prefix, ballot = matching_ballot(driver, vision, identities, path, scenario, source)
        _, election = council_state(driver)
        trace = []
        for step in case['input']['actions']:
            if step == 'open-vote':
                council.click_center(driver, ballot['main_paint']['vote'])
            elif step == 'select-deirdre':
                ORIGINAL.base.raw_key(driver, 'Down')
            elif step == 'cast-vote':
                council.click_center(driver, trace[-1]['paint']['buttons']['ok'])
            else:
                council.click_center(driver, trace[-1]['paint']['ok'])
            point, state = observe(driver, vision, identities, path / f'{step}.png', step)
            trace.append(point)
            (path / 'vote-progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'shared_prefix': prefix, 'ballot': ballot,
                  'ballot_election': election, 'trace': trace, 'returned_state': state}
        contract.validate_output(output, source)
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(),
                    council_reference_sha256=hashlib.sha256(PRIOR_RECORD.read_bytes()).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Governor vote location input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='governor-vote-', dir=args.artifacts))
    print(f'Original Governor vote artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Governor vote recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Governor candidate selection, tally, and return to map.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Governor vote failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
