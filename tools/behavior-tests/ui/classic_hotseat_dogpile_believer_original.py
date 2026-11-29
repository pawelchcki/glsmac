#!/usr/bin/env python3
"""Measure the original Dogpile Believer profile, greeting, and hostile reply."""

import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_dogpile_round_original as rounds
from ui import classic_hotseat_dogpile_seeded_original as seeded
from ui import classic_hotseat_dogpile_world_original as world
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile-believer.json'
SEED_RECORD = HERE / 'observations/smac-gog-classic-hotseat-dogpile-seeded.json'
LABEL, VALUE, SELECTED = (104, 140, 196), (88, 140, 44), (16, 228, 0)
FRAME = (73, 108, 61)
editor, paint, stock, landing = rounds.editor, rounds.paint, rounds.stock, rounds.landing
TECHNOLOGIES = (
    'BIOGENETICS', 'INDUSTRIAL BASE', 'INFORMATION NETWORKS', 'APPLIED PHYSICS',
    'SOCIAL PSYCH', 'DOCTRINE: MOBILITY', 'CENTAURI ECOLOGY', 'SUPERCONDUCTOR (*)',
    'NONLINEAR MATHEMATICS',
)


def text(image, ocr, box, ink, label, *alternate):
    actual = paint.text(image, box, ink, ocr)
    if actual not in (label, *alternate):
        raise VisionError(f'original Believer view expected {label!r}, read {actual!r}')
    return {'label': label, 'bounds': paint.bounds(image, box, {ink})}


def number(image, ocr, box):
    painted = paint.text(image, box, VALUE, ocr).strip('_ ')
    if not painted.isdecimal():
        raise VisionError(f'original Believer profile number could not be read: {painted!r}')
    return {'value': int(painted), 'bounds': paint.bounds(image, box, {VALUE})}


def call_focus(image, ocr, focus):
    return {
        'choices': [
            rounds.choice(image, ocr, 413, 183, 655, 'YES, SWITCH TO MAIN VIEWSCREEN.', focus == 0,
                          alternate='YOS, SWITCH TO MAIN VIEWSCREEN.'),
            rounds.choice(image, ocr, 435, 183, 655, 'NO, CLOSE THE CHANNEL.', focus == 1),
            rounds.choice(image, ocr, 457, 183, 655, 'DISPLAY FACTION LEADER PROFILE.', focus == 2),
        ],
        'message_prefix_bounds': paint.bounds(image, (300, 241, 655, 266), {editor.BLUE}),
        'ok': editor.button(image, ocr, (178, 486, 847, 509), (490, 490, 531, 505), 'OK'),
        'campaign': rounds.turns.campaign(image, ocr, 2252, 449),
    }


def intelligence_profile(image, ocr, bases):
    rows = []
    for y, label, value, split, alternate in (
        (60, 'DIPLOMATIC STATUS:', 'VENDETTA', 499, ()),
        (74, 'MOOD:', 'AMBIVALENT', 404, ()),
        (88, 'PERSONALITY:', 'AGGRESSIVE', 454, ()),
        (102, 'INTERESTS:', 'EXPLORE, CONQUER', 437, ('EXPLORE. CONQUER',)),
        (116, 'AGENDA:', 'POLITICS: FUNDAMENTALIST', 418, ()),
        (130, 'HEADQUARTERS:', 'NEW JERUSALEM', 471, ()),
    ):
        rows.append({'field': text(image, ocr, (352, y, split, y + 15), LABEL, label),
                     'value': text(image, ocr, (split, y, 612, y + 15), VALUE, value, *alternate)})
    for y, label, split, alternate in (
        (144, 'ENERGY RESERVES:', 496, ()),
        (158, 'PLANETARY COUNCIL VOTES:', 551, ('PLANETARY GOUNGIL VOTES:',)),
    ):
        rows.append({'field': text(image, ocr, (352, y, split, y + 15), LABEL, label, *alternate),
                     'value': number(image, ocr, (split, y, 595, y + 15))})

    policies = []
    for y, label, value, split in (
        (192, 'POLITICS:', 'FUNDAMENTALIST', 287),
        (206, 'ECONOMICS:', 'PLANNED', 307),
        (220, 'VALUES:', 'POWER', 277),
        (234, 'FUTURE SOCIETY:', 'NONE', 341),
    ):
        policies.append({'field': text(image, ocr, (208, y, split, y + 15), LABEL, label),
                         'value': text(image, ocr, (split, y, 421, y + 15), VALUE, value)})
    relations = [
        text(image, ocr, (473, 191, 751, 208), VALUE, 'VENDETTA ON CHAIRMAN YANG OF THE HIVE',
             'VENDETTA ON CHAIRMAN YANO OF THE HIVE'),
        text(image, ocr, (473, 206, 751, 223), VALUE, 'TRUCE WITH COLONEL SANTIAGO OF THE SPARTANS',
             'TRUCE WITH COLONEL SANTIANO OF THE SOARTANS'),
    ]
    technologies = []
    for index, label in enumerate(TECHNOLOGIES):
        y = 597 + 17 * index
        region = (9, y, 219, y + 15)
        if label == 'CENTAURI ECOLOGY':
            technologies.append(rounds.hotseat.hq.text(image, ocr, region, {VALUE}, label,
                                                       alternate='CENTAURI ECOLOOY', scales=(4, 5, 6)))
        else:
            technologies.append(text(image, ocr, region, SELECTED if index == 0 else VALUE, label))
    base_rows = []
    for index, actor in enumerate(bases):
        y = 597 + 17 * index
        color = SELECTED if index == 0 else VALUE
        label = text(image, ocr, (781, y, 987, y + 15), color, actor['name'].upper())
        digit = str(actor['population'])
        raw_digit = paint.text(image, (994, y, 1015, y + 15), color, ocr)
        if raw_digit not in ((digit, '?') if digit == '7' else (digit,)):
            raise VisionError(f'original profile base population differs: {raw_digit!r}')
        base_rows.append({'name': label, 'population': actor['population'],
                          'population_bounds': paint.bounds(image, (994, y, 1015, y + 15), {color}),
                          'tile_xy': [actor['x'], actor['y']], 'selected': index == 0})

    return {
        'view': 'intelligence-profile',
        'frame': paint.bounds(image, (6, 2, 1020, 761), {FRAME}),
        'title': text(image, ocr, (397, 9, 624, 27), LABEL, 'HIVE INTELLIGENCE FILES'),
        'leader': text(image, ocr, (349, 31, 629, 50), LABEL, 'SISTER MIRIAM OF THE BELIEVERS'),
        'overview': rows, 'policies': policies, 'relationships': relations,
        'technology_heading': text(image, ocr, (66, 572, 183, 592), LABEL, 'TECHNOLOGY'),
        'base_heading': text(image, ocr, (860, 572, 944, 593), LABEL, 'BASES'),
        'filing_date': text(image, ocr, (399, 583, 704, 603), LABEL, 'HIVE INTELLIGENCE FILES, M.Y. 2252',
                            'HIVE INTELLIGENCE FILES. M.Y. 2252'),
        'technologies': technologies, 'bases': base_rows,
    }


def speaker_dialog(image, ocr, hostile):
    title = text(image, ocr, (404, 108, 631, 130), editor.BLUE, 'BELIEVERS - OBSTINATE')
    regions = stock.rows_of_text(image, (345, 140, 838, 204))
    if len(regions) != 3:
        raise VisionError('waiting for the three original Believer message lines')
    first_line = paint.text(image, (345, 141, 520, 160), editor.BLUE, ocr)
    openings = ('NOTHING PERSONAL',) if hostile else ('GREETINGS TO YOU', 'HELLO AGAIN')
    opening = next((text for text in openings if text in first_line), None)
    if opening is None:
        raise VisionError(f'waiting for the original Believer message stage, read {first_line!r}')
    return {
        'view': 'hostile-reply' if hostile else 'greeting', 'opening_phrase': opening,
        'title': title, 'text_bounds': [paint.bounds(image, box, {editor.BLUE}) for box in regions],
        'ok': editor.button(image, ocr, (178, 503, 847, 526), (491, 508, 532, 521), 'OK'),
    }


def native_readback(driver):
    memory = world.ClassicMemory(driver)
    try:
        return world.read_locations(memory)
    finally:
        memory.close()


def capture(driver, ocr, directory, config, seed_prefix):
    previous, = read_json(world.CASES)['cases']
    route = world.capture(driver, ocr, directory, previous['input'])
    if len(route['checkpoints']) != seed_prefix['prefix_native_checkpoints'] or driver.seed_readback != seed_prefix['seed_input_readback']:
        raise ProtocolError('original Believer profile replay lacks the verified seeded setup')
    original_state = seed_prefix['checkpoints'][0]['state']
    if canonical(driver.worlds[world.LATER_POINT]) != canonical(original_state):
        raise ProtocolError('original Believer profile opens from a different native world')

    trace = []
    bases = [actor for actor in original_state['bases'] if actor['owner'] == 6]

    def observe(stage, reader):
        locations = landing.settled(driver, ocr, directory / f'{stage}.png', reader)
        if native_readback(driver) != original_state:
            raise ProtocolError('original Believer presentation changed the measured native map or actor records')
        trace.append({'id': stage, 'locations': locations})
        return locations

    def click(bounds):
        stock.click(driver, bounds, stock.center(bounds))

    ready = observe('invitation-default', lambda image: call_focus(image, ocr, 0))
    click(ready['choices'][2]['bounds'])
    selected = observe('profile-option-selected', lambda image: call_focus(image, ocr, 2))
    click(selected['ok']['bounds'])
    observe('profile-open', lambda image: intelligence_profile(image, ocr, bases))
    driver.key('Escape')
    returned = observe('profile-closed', lambda image: call_focus(image, ocr, 0))
    if returned != ready:
        raise ProtocolError('closing the original profile did not restore the incoming call')
    click(returned['ok']['bounds'])
    greeting = observe('greeting', lambda image: speaker_dialog(image, ocr, False))
    click(greeting['ok']['bounds'])
    observe('hostile-reply', lambda image: speaker_dialog(image, ocr, True))
    return {'prefix': config['prefix'], 'scenario_sha256': route['scenario_sha256'],
            'native_map_and_actors_unchanged': True, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original Dogpile Believer case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-dogpile-believer-', dir=args.artifacts))
    seed_prefix = validate_observations(read_json(SEED_RECORD), read_json(seeded.CASES))[case['input']['prefix']]
    round_prefix, = validate_observations(read_json(world.PRIOR), read_json(rounds.CASES)).values()
    confirmation, = [row['locations']['ok']['bounds'] for row in round_prefix['trace'] if row['id'] == seeded.CONFIRMATION]
    windows_python = Path(os.environ['SMAC_UI_WINDOWS_PYTHON_ROOT']).resolve() / 'pythonw.exe'
    sources = (Path(__file__), CASES, SEED_RECORD, Path(rounds.__file__), Path(seeded.__file__), seeded.HELPER)
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sources)).hexdigest()
    with ExitStack() as close:
        ocr = rounds.MenuVision()
        close.callback(ocr.close)
        seed = seed_prefix['seed_input_readback']['game']
        driver = seeded.SeededDogpileDriver(args.assets, args.wine, directory, windows_python, seed, confirmation)
        close.callback(driver.close)
        observed = capture(driver, ocr, directory, case['input'], seed_prefix)
        (directory / 'progress.json').write_text(canonical(observed) + '\n')
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': observed}])


if __name__ == '__main__':
    main()
