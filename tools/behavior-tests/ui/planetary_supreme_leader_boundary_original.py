#!/usr/bin/env python3
"""Record the original 17–7 refusal and 18–7 Supreme Leader victory."""

import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_supreme_leader_below_threshold_original as preceding
from ui import planetary_supreme_leader_boundary_contract as contract
from ui import planetary_supreme_leader_success_original as success
from ui.vision import VisionError


LIVE, DIP, council, governor, vote = success.LIVE, success.DIP, success.council, success.governor, success.vote
original_badge_reader = success.city.population_badge


def fingerprint():
    digest = hashlib.sha256(preceding.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def reference():
    record = read_json(contract.PRIOR)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != preceding.fingerprint():
        raise ProtocolError('Original Supreme Leader boundary needs the accepted 20-vote passage')
    return validate_observations(record, read_json(preceding.contract.CASES))[contract.PRIOR_CASE]


def badge_reader(image, ocr, box, population):
    if population != 17:
        return original_badge_reader(image, ocr, box, population)
    bounds = council.locate(image, box, {success.city.POPULATION_GREEN})
    left, top, right, bottom = bounds
    inner = (left + 1, top + 1, right - 1, bottom - 1)
    digits = council.locate(image, inner, {(0, 0, 0)})
    crop = image.crop(digits)
    mask = ocr.Image.new('L', crop.size, 255)
    mask.putdata([0 if color == (0, 0, 0) else 255 for color in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 8, 255)
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.BILINEAR))
                for scale in (2, 3, 4)]
    if readings.count('17') < 2:
        raise VisionError(f'Original 17-population badge text differs: {readings}')
    return {'population': 17, 'bounds': bounds, 'digit': {'label': '17', 'bounds': digits}}


def failure_paint(image, ocr):
    seats = [success.gaian_seat(image, ocr, True)]
    seats.extend(vote.vote_seat(image, ocr, index, name, 'NAY')
                 for index, name in enumerate(council.contract.LEADERS[1:], start=1))
    tally = {'yea': vote.painted_text(image, ocr, (265, 636, 325, 653), (0, 255, 0), 'YEA: 17'),
             'nay': vote.painted_text(image, ocr, (707, 636, 761, 653), vote.RED, 'NAY: 7')}
    outcome = vote.painted_text(image, ocr, (369, 515, 656, 539), vote.RED, contract.FAILURE)
    outcome['frame'] = council.locate(image, (364, 512, 662, 541), vote.FRAMES)
    return {'proposal': vote.painted_text(image, ocr, (462, 581, 560, 599), vote.GREEN, 'PROPOSAL'),
            'motion': vote.painted_text(image, ocr, (367, 601, 661, 621), vote.GREEN, vote.contract.MOTIONS[1]),
            'candidate': vote.painted_text(image, ocr, (451, 621, 573, 637), vote.GREEN, 'VICTORY: DEIRDRE'),
            'tally': tally, 'seats': seats, 'outcome': outcome,
            'buttons': {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}}


def observe_return(driver, vision, directory):
    frame = directory / 'close-failed-result.png'
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            point = success.original_world(driver)
            root, election = governor.council_state(driver)
            if root['subtree_visible'] or election['outcome_code'] != -1:
                raise VisionError('Original failed boundary vote has not returned to the map')
            with vision.Image.open(frame) as screen:
                if screen.size != tuple(contract.SIZE):
                    raise ProtocolError('Original boundary return requires the declared viewport')
                image = screen.convert('RGB')
            LIVE.read_ui(image, vision.vision, 'commlink', point['diplomacy'])
            paint = success.map_paint(image, vision.vision, True)
            paint['population'] = success.city.population_badge(image, vision.vision, (141, 706, 173, 728), 17)
            lower = DIP.read_trees(driver)
        except VisionError as failure:
            previous, error = None, failure
        else:
            native = {'council_window': root, 'election': election, 'commlink_widgets': lower['commlink_widgets'],
                      'focused_widget': lower['focused_widget']}
            point.update(id='close-failed-result', paint=paint, native=native)
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f'Original failed boundary vote did not restore the map: {error}')


def capture(case, args, directory, prior, failure_reference):
    population = case['input']['fixture']['capital_population']
    fails = population == 17
    actions = deepcopy(case)
    if fails:
        # Both outcomes acknowledge the same measured OK; the retained helper calls this action victory-notice.
        actions['input']['actions'][-1] = 'victory-notice'
    observe = success.observe
    paint_ballot = success.ballot_paint

    def observe_phase(driver, vision, path, phase):
        if fails and phase == 'victory-notice':
            return observe_return(driver, vision, path)
        return observe(driver, vision, path, phase)

    def paint_phase(image, ocr, result):
        if fails and result:
            return failure_paint(image, ocr)
        return paint_ballot(image, ocr, result)

    def validate(output, opening, fixture):
        contract.validate_output(output, prior, opening, fixture)

    baseline = success.contract
    profile = SimpleNamespace(POPULATION=population, MODALS=baseline.MODALS, SIZE=baseline.SIZE,
                              SUCCESS=baseline.SUCCESS, VICTORY_LINE=baseline.VICTORY_LINE,
                              CHRONICLE_TOPICS=baseline.CHRONICLE_TOPICS, PRIOR=baseline.PRIOR,
                              validate_output=validate)
    with (
        patch.object(success, 'contract', profile),
        patch.object(success, 'observe', observe_phase),
        patch.object(success, 'ballot_paint', paint_phase),
        patch.object(success.city, 'population_badge', badge_reader),
    ):
        metadata, output = success.capture(actions, args, directory, failure_reference)
    metadata['preceding_twenty_vote_sha256'] = hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest()
    return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Supreme Leader boundary pair')
    initial = fingerprint()
    prior = reference()
    failure_reference = success.prior_observation()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, metadata = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        print(f'Original Supreme Leader boundary artifacts: {directory}', file=sys.stderr, flush=True)
        current, result = capture(case, args, directory, prior, failure_reference)
        if metadata is not None and metadata != current:
            raise ProtocolError('Original Supreme Leader boundary changed runtime or map source')
        metadata = current
        rows.append({'id': case['id'], 'status': 'ok', 'output': result})
    contract.compare_cases(rows)
    if initial != fingerprint():
        raise ProtocolError('Original Supreme Leader boundary recorder changed during capture')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial), rows)


if __name__ == '__main__':
    main()
