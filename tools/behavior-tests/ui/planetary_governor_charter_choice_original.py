#!/usr/bin/env python3
"""Observe the real Governor Yea and Veto controls on the frozen Charter ballot."""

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
from ui import planetary_governor_charter_choice_contract as contract
from ui import planetary_governor_cooldown_original as frozen
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, vote = frozen.ORIGINAL, frozen.LIVE, frozen.DIP, frozen.council, frozen.vote
elapsed, trade = frozen.elapsed, frozen.trade


def fingerprint():
    digest = hashlib.sha256(frozen.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_prefix():
    record = read_json(contract.PREFIX)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != frozen.fingerprint():
        raise ProtocolError('Original Charter choice requires the frozen repeat-verified Governor ballot')
    suite = read_json(frozen.contract.CASES)
    case, = suite['cases']
    return case, validate_observations(record, suite)[case['id']]


def result_seats(image, ocr, election):
    seats = []
    marks = {0: None, -1: 'YEA', -2: 'NAY', -3: 'ABSTAIN'}
    for index, (name, (left, right)) in enumerate(zip(frozen.RESULT_SEATS, frozen.FRAME_COLUMNS, strict=True)):
        rect = council.locate(image, (left, 186, right, 511), vote.FRAMES)
        x, _, end, bottom = rect
        seat = frozen.seat_art(image, ocr, name, rect, index == 3)
        player = council.contract.LEADERS.index(name)
        expected = marks[election['faction_votes'][player]]
        if expected is None:
            raise VisionError('Original resolved Governor Charter seat still has no vote')
        bounds = council.locate(image, (x + 2, bottom - 28, end - 2, bottom - 2), trade.VOTE_FACES[expected])
        label = DIP.labels.read_label(DIP.black_label(image, bounds, ocr), ocr)
        if label != expected:
            raise VisionError(f'Original Charter resolution seats show {label} for {name}')
        left, top, right, end = bounds
        ink = (left + 3, top + 2, right - 3, end - 2)
        seats.append({**seat, 'choice': {'text': label, 'bounds': bounds,
                                        'glyph_bounds': council.locate(image, ink, {(0, 0, 0)})}})
    return seats


def resolution_paint(image, ocr, election, variant):
    disposition, ink = contract.OUTCOMES[variant]
    motion = frozen.charter.painted_motion(image, ocr)
    effect = vote.painted_text(image, ocr, (385, 621, 640, 637), vote.CYAN, 'ATROCITY PROHIBITIONS LIFTED')
    notice = vote.painted_text(image, ocr, (369, 515, 656, 539), ink, disposition)
    notice['frame'] = council.locate(image, (364, 512, 662, 541), vote.FRAMES)
    tally = {}
    for label, area, color, code in (('yea', (265, 636, 325, 653), (0, 255, 0), -1),
                                     ('nay', (707, 636, 761, 653), vote.RED, -2)):
        count = election['faction_votes'].count(code)
        if DIP.lower.hud.text(image, area, color, ocr, compact=True) != f'{label.upper()}:{count}':
            raise VisionError(f'Original Governor Charter {label} tally has not settled')
        tally[label] = {'text': f'{label.upper()}: {count}', 'glyph_bounds': council.locate(image, area, {color})}
    return {'motion': motion, 'effect': effect, 'tally': tally, 'outcome': notice,
            'seats': result_seats(image, ocr, election),
            'buttons': {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}}


def observe(driver, vision, frame, stage, variant):
    previous, last = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        image = elapsed.image_at(driver, vision, frame)
        ocr = vision.vision
        raw, diplomacy = ORIGINAL.native(driver), LIVE.native_diplomacy(driver)
        try:
            if raw['turn'] != 11 or diplomacy['session'] or diplomacy['modal'] != int(stage != 'acknowledge-result'):
                raise VisionError('Original Governor Charter choice has not settled at MY2111')
            fields = elapsed.world_fields(driver, raw, diplomacy)
            if fields['council_window']['subtree_visible'] is not (stage == 'cast'):
                raise VisionError('Original Governor Charter choice board visibility has not settled')
            native = {}
            if stage == 'cast':
                if fields['election']['outcome_code'] == 0:
                    raise VisionError('Original Governor Charter vote remains uncast')
                paint = resolution_paint(image, ocr, fields['election'], variant)
                native['buttons'], native['focus'] = vote.registered_buttons(driver, paint['buttons'])
            elif stage == 'acknowledge-result':
                paint = elapsed.checked_map_paint(image, ocr, 2111)
                if paint['displayed_energy']['value'] != diplomacy['relationships']['player:1']['energy']:
                    raise VisionError('Original Governor Charter map treasury has not repainted')
                paint['commlink'] = DIP.map_paint(image, ocr, 'commlink-open')
                native.update(frozen.read_commlink(driver))
            else:
                native.update(frozen.recall.modal_registry(driver, agenda=True))
                motions = frozen.contract.MOTIONS[:2] + (contract.AGENDA_TERMS[variant],)
                with patch.object(frozen.contract, 'MOTIONS', motions):
                    paint = frozen.dual_agenda_paint(image, ocr, native, 0)
            point = {'id': stage, 'paint': paint, 'native': native,
                     'setup_rules_word': frozen.charter.setup_rules_word(driver), **fields}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, last = None, failure
        time.sleep(.3)
    raise ProtocolError(f'Original Governor Charter choice checkpoint {stage} did not settle: {last}')


def follow_choice(driver, vision, directory, variant, opening):
    trace = []
    before = frozen.charter.setup_rules_word(driver)
    for stage in contract.STEPS:
        if stage == 'cast':
            bounds = opening['paint']['buttons'][variant]
        elif stage == 'acknowledge-result':
            bounds = trace[-1]['paint']['buttons']['ok']
        else:
            bounds = trace[-1]['paint']['commlink']['council']
        council.click_center(driver, bounds)
        trace.append(observe(driver, vision, directory / f'choice-{stage}.png', stage, variant))
        (directory / 'choice-progress.json').write_text(json.dumps(trace, indent=2) + '\n')
    return before, trace


def capture(case, args, directory, prefix_case, prefix):
    frozen_trace_policy = frozen.trace_policy
    validate_frozen = frozen.contract.validate_output
    context = None
    continuation = None

    def retain_ballot(driver, vision, path, year, topic, target, surfaces, initial):
        nonlocal context
        points = frozen_trace_policy(driver, vision, path, year, topic, target, surfaces, initial)
        if (year, topic, surfaces[-1]) == (2111, 'charter', 'ballot'):
            context = driver, vision, path
        return points

    def continue_after_frozen_match(opening, previous, fixture):
        nonlocal continuation
        validate_frozen(opening, previous, fixture)
        if opening != prefix or context is None:
            raise ProtocolError('Original Governor Charter choice diverged from the frozen full prefix')
        continuation = follow_choice(*context, case['input']['choice'], opening['trace'][-1])

    with patch.object(frozen, 'trace_policy', retain_ballot):
        with patch.object(frozen.contract, 'validate_output', continue_after_frozen_match):
            metadata, opening = frozen.capture(prefix_case, args, directory, frozen.recall.preceding_vote())
    before, trace = continuation
    output = {'space': opening['space'], 'size': opening['size'], 'opening_sha256': council.contract.stamp(opening),
              'opening_ballot': opening['trace'][-1], 'rules_before_choice': before, 'trace': trace}
    contract.validate_output(output, prefix, case['input']['choice'])
    return dict(metadata, frozen_governor_sha256=hashlib.sha256(contract.PREFIX.read_bytes()).hexdigest()), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Governor Charter choice')
    initial = fingerprint()
    prefix_case, prefix = read_prefix()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, metadata = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"charter-{case['input']['choice']}-", dir=args.artifacts))
        print(f'Original Governor Charter artifacts: {directory}', file=sys.stderr, flush=True)
        sources, output = capture(case, args, directory, prefix_case, prefix)
        if metadata is not None and metadata != sources:
            raise ProtocolError('Original Governor Charter choices used different sources')
        metadata = sources
        results.append({'id': case['id'], 'status': 'ok', 'output': output})
    if initial != fingerprint():
        raise ProtocolError('Original Governor Charter choice recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial), results)


if __name__ == '__main__':
    main()
