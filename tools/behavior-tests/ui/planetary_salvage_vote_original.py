#!/usr/bin/env python3
"""Record the original Unity Fusion Core vote and the seven-faction credit award."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_global_trade_vote_original as trade
from ui import planetary_salvage_vote_contract as contract
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = trade.ORIGINAL, trade.LIVE, trade.DIP, trade.council, trade.vote


def fingerprint():
    digest = hashlib.sha256(trade.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def preceding_vote():
    data = read_json(contract.PRIOR)
    if data['repeat'] != 2 or data['reference']['adapter_sha256'] != trade.fingerprint():
        raise ProtocolError('Original salvage vote needs the verified Global Trade Pact observation')
    return validate_observations(data, read_json(trade.contract.CASES))[contract.PRIOR_CASE]


def source_fixture(driver):
    result = trade.market.setup_source(driver)
    game = driver.work / 'game'
    faction, = (path for path in game.iterdir() if path.name.casefold() == 'gaians.txt')
    source = faction.read_bytes()
    marker = b'TECH, Ecology, TECH, PlaEcon, SOCIAL,'
    if source.count(marker) != 1:
        raise ProtocolError('Original salvage cannot establish its sole Orbital Spaceflight grant')
    adjusted = source.replace(marker, b'TECH, Ecology, TECH, Orbital, SOCIAL,')
    faction.write_bytes(adjusted)
    return dict(result, gaian_fixture_sha256=hashlib.sha256(adjusted).hexdigest())


def motion_paint(image, ocr, native, selected):
    if native['native_list'] != {'count': 2, 'selected': selected}:
        raise VisionError('Original salvage agenda selection has not settled')
    heading = vote.painted_text(image, ocr, (414, 263, 614, 282), (92, 124, 188), 'PROTOCOL DIRECTOR')
    message = LIVE.text(image, ocr, (387, 289, 841, 308))
    if 'SELECT A MOTION' not in message or 'PLANETARY COUNCIL' not in message:
        raise VisionError('Original salvage agenda prompt has not settled')
    nodes = {row['id']: row for row in native['popup_widgets']}
    left, top, right, _ = nodes['agenda-list']['viewport_bounds']
    rows = []
    for index, (label, effect) in enumerate(zip(contract.MOTIONS, contract.AGENDA_EFFECTS, strict=True)):
        y = top + 22 * index
        bounds = council.locate(image, (left, y, right, y + 22), spatial.CONTROL_FILL)
        x, high, _, low = bounds
        label_area = (x + 2, high + 2, x + 280, low - 2)
        effect_area = (595, high + 2, right, low - 2)
        recognized = DIP.labels.read_label(DIP.labels.label_mask(image, label_area, (0, 0, 0), ocr), ocr)
        read_effect = DIP.labels.read_label(DIP.labels.label_mask(image, effect_area, (0, 0, 0), ocr), ocr)
        highlighted = image.getpixel((530, y + 6)) in DIP.SELECTION_FACE
        matches = recognized == label or (index == 1 and recognized == 'SALVAGE UNITY FUSION GORE')
        if not matches or effect not in read_effect or highlighted != (index == selected):
            raise VisionError(f'Original salvage row text or highlight differs: {recognized}, {read_effect}')
        rows.append({'index': index, 'label': label, 'highlighted': highlighted, 'bounds': bounds,
                     'glyph_bounds': council.locate(image, label_area, {(0, 0, 0)}),
                     'effect_fragment': effect, 'effect_glyph_bounds': council.locate(image, effect_area, {(0, 0, 0)})})
    buttons = {name: council.button_paint(image, ocr, nodes[name]['viewport_bounds'], name.upper())
               for name in ('ok', 'cancel')}
    frames = {'caption': council.locate(image, (169, 256, 854, 285), vote.PANEL),
              'emblem': council.locate(image, (172, 284, 380, 410), {(30, 53, 30), (26, 47, 27)}),
              'message': council.locate(image, (379, 285, 850, 338), vote.PANEL)}
    return {'caption': heading, 'frames': frames, 'choices': rows, 'buttons': buttons}


def ballot_paint(image, ocr, result):
    labels = ('YEA' if result else None, *contract.RIVAL_CHOICES)
    seats = [trade.seat_paint(image, ocr, index, *values) for index, values in
             enumerate(zip(council.contract.LEADERS, trade.contract.TITLES, labels, strict=True))]
    proposal = vote.painted_text(image, ocr, (462, 581, 560, 599), vote.CYAN, 'PROPOSAL')
    motion = vote.painted_text(image, ocr, (330, 601, 690, 620), vote.CYAN, contract.MOTIONS[1])
    description = vote.painted_text(image, ocr, (385, 621, 640, 637), vote.CYAN, contract.EFFECT)
    tallies = (('yea', (265, 636, 325, 653), (0, 255, 0), 5 + int(result)),
               ('nay', (707, 636, 761, 653), vote.RED, 0))
    tally = {}
    for choice, area, ink, count in tallies:
        compact = DIP.lower.hud.text(image, area, ink, ocr, compact=True)
        if compact != f'{choice.upper()}:{count}':
            raise VisionError(f'Original salvage tally differs for {choice}: {compact}')
        tally[choice] = {'text': f'{choice.upper()}: {count}', 'glyph_bounds': council.locate(image, area, {ink})}
    if result:
        outcome = vote.painted_text(image, ocr, (369, 515, 656, 539), (0, 255, 0), 'MEASURE PASSES')
        outcome['frame'] = council.locate(image, (364, 512, 662, 541), vote.FRAMES)
        buttons = {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}
    else:
        outcome = None
        buttons = {name: council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
                   for name, (left, right) in zip(('yea', 'nay', 'abstain'),
                                                  ((267, 430), (430, 593), (593, 758)), strict=True)}
    return {'proposal': proposal, 'motion': motion, 'description': description, 'tally': tally, 'seats': seats,
            'outcome': outcome, 'buttons': buttons}


def observe_energy(frame, vision, amount):
    with vision.Image.open(frame) as png:
        image = png.convert('RGB')
    return vote.painted_text(image, vision.vision, (785, 740, 885, 756), (60, 148, 124), f'ENERGY: {amount}')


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
        source = source_fixture(driver)
        raw = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(raw)
        contacts = [{'from': owner, 'to': peer, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for owner, peer in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        trace = []
        with (
            patch.object(trade, 'contract', contract),
            patch.object(trade, 'motion_paint', motion_paint),
            patch.object(trade, 'ballot_paint', ballot_paint),
        ):
            for phase in case['input']['actions']:
                if phase == 'open-commlink':
                    council.click_center(driver, trace[-1]['paint']['map']['commlink_button'])
                elif phase == 'open-agenda':
                    council.click_center(driver, trace[-1]['paint']['commlink']['council'])
                elif phase == 'highlight-salvage':
                    ORIGINAL.base.raw_key(driver, 'Down')
                elif phase in ('open-ballot', 'cast-yea', 'close-result'):
                    control = 'yea' if phase == 'cast-yea' else 'ok'
                    council.click_center(driver, trace[-1]['paint']['buttons'][control])
                frame = directory / f'{phase}.png'
                point = trade.observe(driver, vision, identities, frame, phase)
                if phase in ('initial', 'open-commlink', 'close-result'):
                    credits = point['world']['diplomacy']['relationships']['player:1']['energy']
                    point['paint']['energy'] = observe_energy(frame, vision, credits)
                trace.append(point)
                (directory / 'progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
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
        raise ProtocolError('Undeclared original Salvage Unity Fusion Core vote')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='unity-core-vote-', dir=args.artifacts))
    print(f'Original Salvage Unity Fusion Core artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, result = capture(case, args, directory, preceding_vote())
    if initial != fingerprint():
        raise ProtocolError('Original salvage adapter changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
