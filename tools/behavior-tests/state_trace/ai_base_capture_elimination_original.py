#!/usr/bin/env python3
"""Record original city capture under the real Do or Die rules control."""

import argparse
from copy import deepcopy
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_base_capture_elimination_contract as contract, ai_base_capture_original as capture
from state_trace import ai_opening_original as opening, ai_rival_expansion_stock_original as stock, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import classic_custom_rules_locations_original as palette, multiplayer_setup_original as ui, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-base-capture-elimination-contract.md'


def fingerprint():
    digest = hashlib.sha256(capture.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.BASELINE, CONTRACT_DOC, Path(palette.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def rules_paint(image, vision):
    if image.size != (1024, 768):
        raise VisionError('Original Do or Die rule requires its unscaled viewport')
    image = image.convert('RGB')
    blue, black = palette.BLUE_TEXT, palette.BLACK
    title_search, label_search, button_search = (540, 285, 845, 305), (375, 429, 1004, 446), (634, 731, 724, 747)
    title = text(image, title_search, blue, vision.vision)
    label = text(image, label_search, black, vision.vision)
    button = text(image, button_search, black, vision.vision)
    if title != 'CUSTOMIZE GAME RULES' or not label.startswith('DO OR DIE:') or button != 'OK':
        raise VisionError(f'Original Do or Die setup controls have not settled: {title}, {label}, {button}')
    rows = []
    for top in range(318, 693, 22):
        matches = [checked for checked, colors in palette.FILL.items()
                   if all(image.getpixel((981, y)) in colors for y in range(top, top + 19))]
        if len(matches) != 1:
            raise VisionError('Original rule list row has ambiguous checked paint')
        rows.append(matches[0])
    checked = rows[contract.RULE_ROW]
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'title': title,
            'title_bounds': bounds(image, title_search, {blue}), 'checked_rows': rows,
            'do-or-die': {'label': label, 'checked': checked,
                          'row_bounds': bounds(image, (374, 428, 1010, 447), palette.FILL[checked]),
                          'checkbox_bounds': bounds(image, (350, 428, 374, 447), palette.CHECKBOX[checked]),
                          'label_bounds': bounds(image, label_search, {black})},
            'ok': {'label': 'OK', 'bounds': bounds(image, (569, 724, 787, 750), palette.FILL[False])}}


def configure_rules(driver, observer, vision, directory, timeout):
    original.base.choose(driver, observer, 'CUSTOMIZE RULES', directory / 'rules-menu.png', timeout)

    def check(frame, checked):
        panel = rules_paint(frame, vision)
        if panel['do-or-die']['checked'] != checked:
            raise VisionError('Original Do or Die checkbox has not reached its requested paint state')
        return panel

    before = vision.wait(driver, lambda image: check(image, False), directory / 'rule-before.png', timeout)
    driver.click(*contract.TOGGLE_CLICK)
    after = vision.wait(driver, lambda image: check(image, True), directory / 'rule-after.png', timeout)
    projection = {'before': before, 'after': after}
    contract.validate_rule(projection)
    driver.click(*contract.OK_CLICK)
    return projection


def setup(driver, observer, vision, directory, seed):
    source = inspect.getsource(original.base.setup)
    choice = "    choose(driver, observer, 'PLAY WITH STANDARD RULES', directory / 'rules.png', timeout)"
    seed_at = ("    driver.key('Enter')\n    vision.wait(driver, lambda image: opening_dialog(observer, image), "
               "directory / 'opening.png', timeout); driver.key('Enter')")
    if source.count(choice) != 1 or source.count(seed_at) != 1:
        raise ProtocolError('Original capture setup no longer exposes the pinned rules and PRNG inputs')
    source = source.replace(choice, '    configure(driver, observer, vision, directory, timeout)')
    source = source.replace(seed_at, '    apply_seed(driver)\n' + seed_at)
    evidence = []

    def configure(*args):
        evidence.append(configure_rules(*args))

    namespace = dict(vars(original.base), configure=configure,
                     apply_seed=lambda owner: original.seed_control(owner, seed), settled=original.stable)
    exec(compile(source, '<declared-seeded-original-do-or-die-setup>', 'exec'), namespace)
    namespace['setup'](driver, observer, vision, directory, 45)
    return evidence[0]


def snapshot(driver, raw):
    inactive = {player['id'] for player in raw['players'] if not player['alive']}
    if inactive - {3}:
        raise ProtocolError('Original elimination trace found an unexpected inactive faction')
    if not inactive:
        return capture.snapshot(driver, raw)
    # The existing census uses liveness as a fixed-roster input guard. Its
    # resource and entity readers still operate on every loaded faction slot.
    loaded = deepcopy(raw)
    for player in loaded['players']:
        player['alive'] = True
    state = capture.snapshot(driver, loaded)
    for row, player in zip(state['players'], raw['players'], strict=True):
        row['alive'] = player['alive']
    return state


def notice_paint(path, vision):
    with vision.Image.open(path) as frame:
        if frame.size != (1024, 768):
            raise VisionError('Original University elimination notice requires its unscaled viewport')
        image = frame.convert('RGB')
    blue = (92, 124, 188)
    elements = {}
    for role, expected, box in (
        ('caption', 'SECURITY CHIEF', (399, 260, 621, 281)),
        ('report-line-1', 'THE HIVE HAS ERADICATED THE UNIVERSITY! PROVOST ZAKHAROV HAS', (383, 288, 843, 311)),
        ('report-line-2', 'BEEN CAPTURED AND INTERROGATED.', (383, 311, 658, 330)),
    ):
        label = text(image, box, blue, vision.vision)
        if label != expected:
            raise VisionError(f'Original University elimination expected {expected}, read {label}')
        elements[role] = {'label': label, 'bounds': bounds(image, box, {blue}), 'measurement': 'glyph-pixels'}
    button = ui.contrasted(vision.vision, image, (490, 422, 532, 442), dark=True)
    if button != 'OK':
        raise VisionError('Original University elimination confirmation control is not visible')
    elements['ok'] = {'label': button, 'bounds': bounds(image, (175, 417, 853, 451), spatial.CONTROL_FILL),
                      'measurement': 'painted-control'}
    elements['illustration'] = {'bounds': bounds(image, (175, 285, 383, 410), {(30, 53, 30)}),
                                'measurement': 'painted-illustration-frame'}
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def wait_notice(driver, vision, directory):
    frame = directory / 'university-eliminated.png'
    deadline = time.monotonic() + 40
    last_error = None
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        try:
            notice = notice_paint(frame, vision)
        except VisionError as error:
            last_error = error
            time.sleep(.2)
            continue
        state = snapshot(driver, original.native(driver))
        state['elimination_dialog'] = notice
        return capture.point('university-eliminated', 'end-turn', state)
    raise ProtocolError(f'Original University elimination notice did not settle: {last_error}')


def capture_return(driver, directory):
    marker = directory / 'capture-return.json'
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline and driver.process.poll() is None:
        if marker.is_file():
            state = snapshot(driver, original.native(driver))
            driver.snapshot(directory / 'capture-return.png')
            state['capture_event'] = {'event_index': read_json(marker)['event_index']}
            (directory / 'capture-return.ack').touch()
            return capture.point('capture-return', 'acknowledge-elimination', state)
        time.sleep(.025)
    raise ProtocolError('Original elimination did not reach the verified capture return edge')


def capture_case(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = capture.CaptureDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        editor = setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held.png')
        held = original.stable(driver, vision, directory / 'held-stable.png', 45, 1)
        before = snapshot(driver, held)
        baseline = read_json(contract.BASELINE)
        if before['capture_context']['rules_bits'] != contract.baseline_world(baseline)[0]['capture_context']['rules_bits'] | 1:
            raise ProtocolError('Original gameplay native rules word differs from the paired Do or Die toggle')
        before['rule_editor'] = editor
        points = [capture.point('held', 'held', before)]
        raw = capture.stage(driver, held, fixture)
        points.append(capture.point('prepared', 'prepared', snapshot(driver, raw)))
        driver.arm_after_hold(1)
        driver.click(890, 584)
        points.append(capture.paused_point(driver, directory, 'capture-entry', 'end-turn'))
        points.append(wait_notice(driver, vision, directory))
        driver.click(*contract.NOTICE_OK_CLICK)
        points.append(capture_return(driver, directory))
        raw = capture.settled_round(driver, vision, directory, 2102)
        points.append(capture.point('year-2102', 'acknowledge-elimination', snapshot(driver, raw)))
        raw = stock.advance_round(driver, vision, directory, 'year-2103', 3)
        points.append(capture.point('year-2103', 'follow-up-turn', snapshot(driver, raw)))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events}, indent=2) + '\n')
        points[-1]['state']['elimination_trace'] = contract.normalize(points, fixture, events, baseline)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Do or Die base capture input')
    case, = request['cases']
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='original-do-or-die-', dir=args.artifacts))
    reference, output = capture_case(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original elimination observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=case['input']['fixture']['profile'], adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Do or Die base capture failed: {error}', file=sys.stderr)
        raise
