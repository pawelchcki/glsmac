#!/usr/bin/env python3
"""Observe focus and scrolling in the original Dogpile intelligence page."""

import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import ImageChops

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_dogpile_believer_original as believer
from ui import classic_hotseat_dogpile_seeded_original as seeded
from ui import classic_hotseat_dogpile_world_original as world
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile-intelligence.json'
PRIOR = HERE / 'observations/smac-gog-classic-hotseat-dogpile-believer.json'
TECHNOLOGIES = (*believer.TECHNOLOGIES, 'FUSION POWER (*)', 'ADVANCED SUBATOMIC THEORY',
                'HIGH ENERGY CHEMISTRY', 'SUPERSTRING THEORY (*)', 'ADVANCED MILITARY ALGORITHMS',
                'POLYMORPHIC SOFTWARE', 'PRE-SENTIENT ALGORITHMS (*)', 'PLANETARY NETWORKS',
                'DOCTRINE: INITIATIVE', 'DOCTRINE: FLEXIBILITY', 'INTELLECTUAL INTEGRITY',
                'SYNTHETIC FOSSIL FUELS', 'DOCTRINE: AIR POWER', 'DOCTRINE: LOYALTY',
                'ETHICAL CALCULUS', 'INDUSTRIAL ECONOMICS', 'INDUSTRIAL AUTOMATION',
                'CENTAURI MEDITATION', 'SECRETS OF THE HUMAN BRAIN', 'GENE SPLICING', 'BIO-ENGINEERING',
                'NEURAL GRAFTING', 'CYBERETHICS (*)', 'CENTAURI EMPATHY', 'ECOLOGICAL ENGINEERING',
                'OPTICAL COMPUTERS')
TECH_REGION = (9, 597, 249, 750)
BASE_REGION = (781, 597, 1016, 687)
VISIBLE_TECH_ROWS = 9
paint, rounds, text = believer.paint, believer.rounds, believer.text
VALUE, SELECTED = believer.VALUE, believer.SELECTED


def tech_and_bases(image, ocr, bases, start, technology, base_focus):
    techniques = []
    for index, label in enumerate(TECHNOLOGIES[start:start + VISIBLE_TECH_ROWS], start):
        y = TECH_REGION[1] + 17 * (index - start)
        region = (TECH_REGION[0], y, TECH_REGION[2], y + 15)
        color = SELECTED if index == technology else VALUE
        if label == 'CENTAURI ECOLOGY':
            glyphs = rounds.hotseat.hq.text(image, ocr, region, {color}, label,
                                            alternate='CENTAURI ECOLOOY', scales=(4, 5, 6))
        else:
            alternate = ('HIGH ENEROY CHEMISTRY',) if label == 'HIGH ENERGY CHEMISTRY' else ()
            glyphs = text(image, ocr, region, color, label, *alternate)
        techniques.append({**glyphs, 'selected': index == technology})
    remaining = TECH_REGION[1] + 17 * len(techniques)
    if remaining < TECH_REGION[3] and {VALUE, SELECTED}.intersection(
            image.crop((TECH_REGION[0], remaining, TECH_REGION[2], TECH_REGION[3])).getdata()):
        raise VisionError('original intelligence technology list shows additional rows')

    visible_bases = []
    for index, actor in enumerate(bases):
        y = BASE_REGION[1] + 17 * index
        color = SELECTED if index == base_focus else VALUE
        glyphs = text(image, ocr, (781, y, 987, y + 15), color, actor['name'].upper())
        visible_bases.append({**glyphs, 'selected': index == base_focus,
                              'population_bounds': paint.bounds(image, (994, y, 1015, y + 15), {color}),
                              'tile_xy': [actor['x'], actor['y']]})
    return {'technologies': techniques, 'bases': visible_bases}


def capture(driver, ocr, directory, config, seed_prefix, prior_profile):
    starting, = read_json(world.CASES)['cases']
    world.capture(driver, ocr, directory, starting['input'])
    native = seed_prefix['checkpoints'][0]['state']
    if canonical(driver.worlds[world.LATER_POINT]) != canonical(native):
        raise ProtocolError('original intelligence pagination requires the verified seeded world')
    bases = [actor for actor in native['bases'] if actor['owner'] == 6]
    recorded = {entry['id']: entry['locations'] for entry in prior_profile['trace']}
    discovered = {}

    def observe(stage, reader):
        frame = directory / f'{stage}.png'
        observed = believer.landing.settled(driver, ocr, frame, reader)
        if believer.native_readback(driver) != native:
            raise ProtocolError('original intelligence controls changed the native actor and tile state')
        discovered[stage] = observed
        return observed

    def click(bounds):
        believer.stock.click(driver, bounds, believer.stock.center(bounds))

    invitation = observe('invitation-default', lambda image: believer.call_focus(image, ocr, 0))
    click(invitation['choices'][2]['bounds'])
    focused = observe('profile-option-selected', lambda image: believer.call_focus(image, ocr, 2))
    click(focused['ok']['bounds'])
    observe('profile-open', lambda image: believer.intelligence_profile(image, ocr, bases))
    if any(observed != recorded[stage] for stage, observed in discovered.items()):
        raise ProtocolError('fresh intelligence screen differs from the verified profile prefix')

    previous_frame = directory / 'profile-open.png'
    trace = []

    def list_point(stage, start, technology, base_focus, allowed_region=None):
        nonlocal previous_frame
        point = observe(stage, lambda image: tech_and_bases(image, ocr, bases, start, technology, base_focus))
        current_frame = directory / f'{stage}.png'
        with ocr.Image.open(previous_frame) as previous, ocr.Image.open(current_frame) as current:
            changes = ImageChops.difference(previous.convert('RGB'), current.convert('RGB')).getbbox()
        if allowed_region:
            left, top, right, bottom = allowed_region
            if changes is None or not (left <= changes[0] < changes[2] <= right
                                       and top <= changes[1] < changes[3] <= bottom):
                raise ProtocolError('original intelligence list moved paint outside the selected pane')
        elif changes is not None:
            raise ProtocolError('original intelligence list changed after an ignored input')
        trace.append({'id': stage, 'locations': {**point, 'changed_bounds': list(changes) if changes else None}})
        previous_frame = current_frame
        return point

    profile = discovered['profile-open']
    click(profile['bases'][3]['name']['bounds'])
    target = list_point('the-hand-of-god-selected', 0, 0, 3, BASE_REGION)
    click(target['bases'][2]['bounds'])
    list_point('righteous-sentence-selected', 0, 0, 2, BASE_REGION)
    driver.key('ArrowDown')
    list_point('base-arrow-down', 0, 0, 2)

    click(profile['technologies'][8]['bounds'])
    list_point('nonlinear-mathematics-selected', 0, 8, 2, TECH_REGION)
    for key in ('ArrowDown', 'End', 'Home'):
        driver.key(key)
        list_point('tech-' + key.lower(), 0, 8, 2)

    def wheel(button, count):
        subprocess.run(['xdotool', 'mousemove', '95', '718', 'click', '--repeat', str(count), str(button)],
                       env=driver.env, check=True, timeout=20)

    last = len(TECHNOLOGIES) - 1
    for page in range(1, 11):
        wheel(5, 4)
        list_point(f'wheel-down-{page:02}', min(page * 4, last), 8, 2, TECH_REGION if page < 10 else None)
    wheel(4, 36)
    list_point('wheel-restored-top', 0, 8, 2, TECH_REGION)
    driver.key('Escape')
    returned = observe('profile-closed', lambda image: believer.call_focus(image, ocr, 0))
    if returned != recorded['profile-closed']:
        raise ProtocolError('original intelligence scrolling changed the restored incoming call')
    trace.append({'id': 'profile-closed', 'locations': returned})
    return {'prefix': config['prefix'], 'native_map_and_actors_unchanged': True,
            'verified_profile_prefix': 3, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original intelligence pagination case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-dogpile-intelligence-', dir=args.artifacts))
    prior = validate_observations(read_json(PRIOR), read_json(believer.CASES))[case['input']['prefix']]
    seed = validate_observations(read_json(believer.SEED_RECORD), read_json(seeded.CASES))[prior['prefix']]
    original_round, = validate_observations(read_json(world.PRIOR), read_json(rounds.CASES)).values()
    confirmation, = [row['locations']['ok']['bounds'] for row in original_round['trace'] if row['id'] == seeded.CONFIRMATION]
    windows_python = Path(os.environ['SMAC_UI_WINDOWS_PYTHON_ROOT']).resolve() / 'pythonw.exe'
    sources = (Path(__file__), CASES, PRIOR, believer.SEED_RECORD, Path(believer.__file__), Path(seeded.__file__))
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    with ExitStack() as close:
        ocr = rounds.MenuVision()
        close.callback(ocr.close)
        driver = seeded.SeededDogpileDriver(args.assets, args.wine, directory, windows_python,
                                           seed['seed_input_readback']['game'], confirmation)
        close.callback(driver.close)
        observed = capture(driver, ocr, directory, case['input'], seed, prior)
        (directory / 'progress.json').write_text(canonical(observed) + '\n')
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': observed}])


if __name__ == '__main__':
    main()
