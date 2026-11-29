#!/usr/bin/env python3
"""Record an actual original technology grant and subsequent positive Eco Damage."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ecology_bloom_original as bloom, ecology_compute_original as compute
from state_trace import ecology_compute_win as guest, ecology_positive_contract as contract, original
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
EDITOR_STATE = 0x009A64C0
BLUE, BLACK, RED = (92, 124, 188), (0, 0, 0), (176, 20, 20)
SELECTED = {(104, 140, 196), (120, 164, 212)}


def fingerprint():
    digest = hashlib.sha256(compute.fingerprint().encode())
    for path in (Path(__file__), DIRECTORY / 'ecology-positive-contract.md', contract.SOURCE, contract.CASES, contract.BASELINE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def sample(driver):
    world, census = compute.snapshot(driver)
    memory = original.NativeMemory(driver)
    try:
        flags = memory.image_word(EDITOR_STATE)
        rank = {f'player:{owner}': memory.image_word(guest.TECH_RANKING + guest.bloom.FACTION_STRIDE * owner, signed=True)
                for owner in range(1, 8)}
    finally:
        memory.close()
    world['technology_context'] = {'editor_active': bool(flags & 0x40), 'editor_use_marked': bool(flags & 0x20),
                                   'research_ranking': rank}
    return world, census


def viewport(elements):
    return {'space': spatial.VIEWPORT_SPACE, 'size': [1024, 768], 'elements': elements}


def frame(driver, vision, path, observer):
    def read(image):
        if image.size != (1024, 768):
            raise VisionError('Original technology and ecology paint needs the unscaled viewport')
        return observer(image.convert('RGB'))
    return vision.wait(driver, read, path, 30)


def named_row(image, vision, discovered):
    if image.getpixel((740, 376)) not in SELECTED:
        raise VisionError('Original Advanced Subatomic Theory row is not selected')
    glyph = bloom.glyph
    return viewport({
        'title': glyph(image, vision, 'EDIT TECHNOLOGIES (GAIANS)', (389, 236, 634, 260), BLUE),
        'selected-technology': glyph(image, vision, contract.TECHNOLOGY, (131, 368, 410, 380), BLACK),
        'status': glyph(image, vision, 'DISCOVERED' if discovered else 'DISTANT', (775, 368, 876, 380), BLACK),
        'toggle': glyph(image, vision, 'TOGGLE', (477, 513, 542, 530), BLACK),
        'selected-row': {'bounds': bounds(image, (124, 365, 875, 382), SELECTED), 'measurement': 'painted-control',
                         'selected': True},
    })


def notice(image, vision):
    glyph = bloom.glyph
    return viewport({
        'headline': glyph(image, vision, 'OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!', (281, 96, 744, 121), (104, 140, 196)),
        'technology': glyph(image, vision, contract.TECHNOLOGY, (282, 130, 742, 182), (173, 196, 192)),
        'ok': glyph(image, vision, 'OK', (494, 650, 532, 668), BLACK),
    })


def observed_view(driver, vision, path, observer):
    paint = frame(driver, vision, path, observer)
    state, tiles = sample(driver)
    state['ecology_presentation'] = paint
    return state, tiles


def grant(driver, vision, directory):
    original.base.raw_key(driver, 'ctrl+k')
    frame(driver, vision, directory / 'warning.png',
          lambda image: bloom.glyph(image, vision, 'SCENARIO EDITOR', (405, 260, 618, 284), BLUE))
    driver.click(229, 373)
    driver.click(510, 402)
    for control in ((25, 538), (25, 466), (289, 131), (225, 373)):
        driver.click(*control)
    observed = {
        'tech-focused': observed_view(driver, vision, directory / 'technology-focused.png',
                                      lambda image: named_row(image, vision, False))
    }
    driver.click(511, 521)
    observed['breakthrough'] = observed_view(driver, vision, directory / 'technology-breakthrough.png',
                                             lambda image: notice(image, vision))
    driver.click(509, 659)
    observed['grant-confirmed'] = observed_view(driver, vision, directory / 'technology-confirmed.png',
                                                lambda image: named_row(image, vision, True))
    driver.click(770, 520)
    original.base.raw_key(driver, 'ctrl+k')
    original.stable(driver, vision, directory / 'editor-closed.png', 20, 1)
    observed['editor-closed'] = sample(driver)
    return observed


def city_paint(image, vision, damage):
    title_box = (396, 585, 633, 618)
    title = text(image, title_box, (16, 228, 0), vision.vision).replace('’', "'")
    if title != "GAIA'S LANDING":
        raise VisionError('Original displayed city does not match its native identity')
    glyph = bloom.glyph
    return viewport({
        'city-name': {'label': title, 'bounds': bounds(image, title_box, {(16, 228, 0)}), 'measurement': 'glyph-pixels'},
        'damage-caption': glyph(image, vision, 'ECO-DAMAGE:', (181, 486, 262, 501), RED),
        'damage-value': glyph(image, vision, str(damage), (262, 486, 283, 501), RED),
        'minerals-intake-and-consumption': glyph(image, vision, '037 - 000', (452, 352, 511, 367), (144, 184, 228)),
    })


def capture_case(args, case, directory, baseline):
    observer = original.base.FactionVision()
    vision = compute.stock.ColonyVision()
    fixture = case['input']['fixture']
    driver = None
    try:
        driver = compute.ComputeDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        initial, initial_tiles = sample(driver)
        frames = {'stock-city': (initial, initial_tiles), **grant(driver, vision, directory)}
        contract.check_grant([world[0] for world in frames.values()])
        compute.stage(driver, fixture)
        original.timing.hold_units(driver)
        compute.opening.wait_turn_complete(driver, vision, directory / 'held.png')
        frames['prepared'] = sample(driver)
        driver.arm_after_hold(0)
        driver.click(890, 584)
        bloom.capture.settled_round(driver, vision, directory, 2102)
        settled, settled_tiles = sample(driver)
        frames['settled-2102'] = settled, settled_tiles
        damage = settled['ecology']['cities'][contract.CITY]['damage']
        for control in ((60, 540), (25, 376), (280, 570)):
            driver.click(*control)
        frame(driver, vision, directory / 'base-operations.png',
              lambda image: vision.require_text(image, (190, 5, 834, 30), 'BASE OPERATIONS') or True)
        compute.ui.double_click(driver, 300, 75)
        frames['city-positive-eco-damage'] = observed_view(driver, vision, directory / 'city-positive.png',
                                                          lambda image: city_paint(image, vision, damage))
        checkpoints = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['ecology']['terrain'] = bloom.contract.terrain(initial_tiles, tiles)
            checkpoints.append({**spec, 'state': state})
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': checkpoints, 'events': events}, indent=2) + '\n')
        checkpoints[-1]['state']['positive_ecology_trace'] = contract.normalize(checkpoints, fixture, events, baseline)
        output = {'checkpoints': checkpoints}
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
        raise ProtocolError('Undeclared original positive Eco Damage input')
    case, = request['cases']
    initial = fingerprint()
    baseline = read_json(contract.BASELINE)
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='original-positive-eco-', dir=args.artifacts))
    reference, output = capture_case(args, case, directory, baseline)
    if fingerprint() != initial:
        raise ProtocolError('Original positive ecology observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original positive Eco Damage capture failed: {error}', file=sys.stderr)
        raise
