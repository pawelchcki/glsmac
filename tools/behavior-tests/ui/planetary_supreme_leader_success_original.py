#!/usr/bin/env python3
"""Observe an original Supreme Leader vote with population set in the original editor."""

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
from state_trace import workshop_aaa_tracking_original as aaa
from state_trace import workshop_clean_support_original as editor
from ui import classic_scenario_base_population_original as city
from ui import planetary_supreme_leader_success_contract as contract
from ui import planetary_supreme_leader_vote_original as vote
from ui import spatial
from ui.vision import VisionError


ORIGINAL, LIVE, DIP, council, governor = vote.ORIGINAL, vote.LIVE, vote.DIP, vote.council, vote.governor
MENU_FACE = {(103, 91, 181), (28, 80, 99), (120, 164, 212), (104, 140, 196)}
MENU_INK = (176, 212, 235)
CITY_TITLE = vote.GREEN


def fingerprint():
    digest = hashlib.sha256((vote.fingerprint() + editor.fingerprint() + city.fingerprint() + aaa.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prior_observation():
    record = read_json(contract.PRIOR)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != vote.fingerprint():
        raise ProtocolError('Original Supreme Leader success needs the accepted failed ballot as its initial fixture')
    return validate_observations(record, read_json(vote.contract.CASES))[contract.PRIOR_CASE]


def populated_city(raw):
    homes = [row for row in raw['bases'] if row['owner'] == 1]
    if len(homes) != 1 or (homes[0]['runtime_id'], homes[0]['x'], homes[0]['y']) != (0, 19, 67):
        raise ProtocolError('Original Supreme Leader population changed base identity or location')
    return homes[0]


def city_paint(image, ocr, population, menu=False):
    mark = city.population_badge(image, ocr, (451, 145, 496, 169), population)
    paint = {'population': mark}
    if menu:
        label = vote.painted_text(image, ocr, (495, 310, 746, 328), MENU_INK, 'INCREASE BASE POPULATION')
        paint['menu'] = {'bounds': council.locate(image, (488, 308, 781, 691), MENU_FACE),
                         'increase': {'bounds': council.locate(image, (488, 308, 781, 328), MENU_FACE),
                                      'glyph_bounds': label['glyph_bounds'], 'text': label['text']}}
    else:
        paint['city'] = vote.painted_text(image, ocr, (390, 583, 639, 619), CITY_TITLE, "GAIA'S LANDING")
        paint['edit_base'] = council.button_paint(image, ocr, (716, 294, 845, 319), 'EDIT BASE')
    return paint


def editor_warning(image, vision, selected):
    layout = aaa.editor_warning(image, vision, int(selected))
    elements = {row['id']: row for row in layout['elements']}
    title = elements['editor-title']
    choices = [{'text': row['label'], 'bounds': row['bounds'], 'highlighted': row['selected']}
               for row in (elements['editor-no'], elements['editor-yes'])]
    return {'caption': {'text': title['label'], 'glyph_bounds': title['bounds']}, 'choices': choices,
            'ok': elements['editor-ok']['bounds'], 'editor_locations': layout}

def commlink_paint(image, ocr):
    contacts = []
    for index, (name, ink) in enumerate(zip(council.contract.CONTACTS, council.CONTACT_INK, strict=True)):
        y = 364 + 18 * index
        label = vote.painted_text(image, ocr, (893, y, 985, y + 17), ink, f'{index + 1}. {name.upper()}')
        contacts.append({'id': name, 'glyph_bounds': label['glyph_bounds']})
    count = vote.painted_text(image, ocr, (918, 495, 1005, 510), (255, 255, 255), f'VOTES: {contract.POPULATION}')
    return {'contacts': contacts, 'votes_glyphs': count['glyph_bounds'], 'votes_text': count['text'],
            'council': council.locate(image, (892, 470, 1019, 494), council.ORANGE_FACES),
            'list_frame': council.locate(image, (889, 361, 1022, 513), {(14, 34, 67)})}


def original_world(driver):
    raw = ORIGINAL.native(driver)
    return {'world': raw, 'diplomacy': LIVE.native_diplomacy(driver), 'editor': editor.native(driver)['editor']}


def map_paint(image, ocr, with_commlink):
    result = {'commlink_button': DIP.map_paint(image, ocr, 'map')['commlink_button']}
    if with_commlink:
        result['commlink'] = commlink_paint(image, ocr)
    return result


def gaian_seat(image, ocr, result):
    left = 153
    vote_weight = vote.painted_text(image, ocr, (left + 10, 423, left + 90, 443), vote.CYAN,
                                    f'{contract.POPULATION} VOTES')
    frame = council.locate(image, (left, 184, left + 100, 474), vote.FRAMES)
    portrait = spatial.measure_bounds(image, (left + 2, 190, left + 98, 305), lambda pixel: max(pixel) > 30)
    emblem = spatial.measure_bounds(image, (left + 3, 343, left + 97, 423), lambda pixel: max(pixel) > 40)
    surname = vote.painted_text(image, ocr, (left + 5, 320, left + 95, 337), vote.CYAN, 'DEIRDRE')
    response = None
    if result:
        area = council.locate(image, (left + 4, 446, left + 99, 470), vote.VOTE_FACE['YEA'])
        if DIP.labels.read_label(DIP.black_label(image, area, ocr), ocr) != 'YEA':
            raise VisionError('Original winning Gaian seat has no painted Yea')
        response = {'label': 'YEA', 'bounds': area}
    return {'id': 'deirdre', 'bounds': frame, 'portrait': portrait, 'emblem': emblem, 'surname': surname,
            'weight': contract.POPULATION, 'weight_glyphs': vote_weight['glyph_bounds'], 'choice': response}


def ballot_paint(image, ocr, result):
    seats = [gaian_seat(image, ocr, result)]
    seats.extend(vote.vote_seat(image, ocr, index, name, 'NAY')
                 for index, name in enumerate(council.contract.LEADERS[1:], start=1))
    proposal = vote.painted_text(image, ocr, (462, 581, 560, 599), vote.GREEN, 'PROPOSAL')
    motion = vote.painted_text(image, ocr, (367, 601, 661, 621), vote.GREEN, vote.contract.MOTIONS[1])
    candidate = vote.painted_text(image, ocr, (451, 621, 573, 637), vote.GREEN, 'VICTORY: DEIRDRE')
    tally = {'yea': vote.painted_text(image, ocr, (265, 636, 325, 653), (0, 255, 0),
                                     f'YEA: {contract.POPULATION if result else 0}'),
             'nay': vote.painted_text(image, ocr, (707, 636, 761, 653), vote.RED, 'NAY: 7')}
    if result:
        outcome = vote.painted_text(image, ocr, (369, 515, 656, 539), vote.GREEN, contract.SUCCESS)
        outcome['frame'] = council.locate(image, (364, 512, 662, 541), vote.FRAMES)
        controls = {'ok': council.button_paint(image, ocr, (267, 654, 758, 680), 'OK')}
    else:
        outcome = None
        controls = {}
        for name, (left, right) in zip(('yea', 'nay', 'abstain'), ((267, 430), (430, 593), (593, 758)), strict=True):
            controls[name] = council.button_paint(image, ocr, (left, 654, right, 680), name.upper())
    return {'proposal': proposal, 'motion': motion, 'candidate': candidate, 'tally': tally, 'seats': seats,
            'outcome': outcome, 'buttons': controls}


def victory_paint(image, ocr):
    ink = (92, 124, 188)
    return {
        'caption': vote.painted_text(image, ocr, (414, 261, 615, 283), ink, 'DIPLOMATIC VICTORY!'),
        'message': vote.painted_text(image, ocr, (384, 287, 845, 309), ink, contract.VICTORY_LINE),
        'congratulations': vote.painted_text(image, ocr, (385, 309, 525, 330), ink, 'CONGRATULATIONS!'),
        'frames': {'caption': council.locate(image, (175, 256, 850, 284), vote.PANEL),
                   'message': council.locate(image, (380, 286, 850, 341), vote.PANEL),
                   'illustration': spatial.measure_bounds(image, (177, 288, 377, 408), lambda pixel: max(pixel) > 40)},
        'ok': council.button_paint(image, ocr, (178, 417, 844, 444), 'OK'),
        'commlink': commlink_paint(image, ocr),
    }


def victory_widgets(driver):
    tree = council.native
    memory = ORIGINAL.NativeMemory(driver)
    try:
        owner = memory.address(DIP.map_gui.MAP_ROOT)
        if memory.word(owner) != memory.address(DIP.map_gui.MAP_ROOT_CLASS):
            raise ProtocolError('Original victory notice has an unexpected map owner class')
        count = memory.word(owner + tree.WIN_CHILD_COUNT)
        if not 0 <= count <= tree.WIN_CHILD_CAPACITY:
            raise ProtocolError('Original victory notice owner has an invalid registry size')
        items = [memory.word(owner + tree.WIN_CHILDREN + index * 4) for index in range(count)]
        dialogs = [address for address in items if memory.word(address) == memory.address(DIP.DIALOG_CLASS)
                   and memory.word(address + tree.WIN_VISIBLE) & 1]
        if len(dialogs) != 1:
            raise VisionError('Original victory notice has not registered under the map')
        root, = dialogs
        if memory.word(root + tree.WIN_PARENT) != owner:
            raise ProtocolError('Original victory notice parent disagrees with its registration')

        def classify(address, parent, _index):
            if address == root:
                return 'victory-dialog', 'modal-dialog'
            if parent == 'victory-dialog' and memory.word(address) == memory.address(DIP.lower.FLAT_BUTTON_CLASS):
                return 'ok', 'flat-button'
            return None

        dialog = tree.collect(memory, root, classify)
    finally:
        memory.close()
    lower = DIP.read_trees(driver)
    return {'popup_widgets': dialog, 'commlink_widgets': lower['commlink_widgets']}


def memorial_paint(image, ocr, close):
    control = 'CLOSE' if close else 'BACK'
    area = council.locate(image, (822, 745, 1024, 768), {(32, 8, 6), (136, 12, 12)})
    if DIP.labels.read_label(DIP.black_label(image, area, ocr), ocr) != control:
        raise VisionError(f'Original Gaian memorial does not show {control}')
    region = (444, 279, 571, 380) if close else (344, 198, 692, 543)
    emblem = council.locate(image, region, {(44, 128, 104), (176, 20, 20), (196, 20, 20)})
    paint = {'screen': 'memorial' if close else 'victory-chronicle',
             'emblem': emblem, 'button': {'text': control, 'bounds': area}}
    if not close:
        area = (252, 127, 767, 150)
        description = DIP.lower.hud.text(image, area, vote.GREEN, ocr)
        if any(topic not in description for topic in contract.CHRONICLE_TOPICS):
            raise VisionError(f'Original Gaian victory chronicle differs: {description}')
        paint['chronicle'] = {'topics': list(contract.CHRONICLE_TOPICS),
                              'glyph_bounds': council.locate(image, area, {vote.GREEN})}
    return paint


def observe(driver, vision, directory, phase):
    previous, error = None, None
    deadline = time.monotonic() + 40
    frame = directory / f'{phase}.png'
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            point = original_world(driver)
            if point['diplomacy']['modal'] != contract.MODALS[phase]:
                raise VisionError(f'Original success modal has not settled at {phase}')
            with vision.Image.open(frame) as screen:
                if screen.size != tuple(contract.SIZE):
                    raise ProtocolError('Original success requires its declared unscaled viewport')
                image = screen.convert('RGB')
            ocr = vision.vision
            native = {}
            if phase in ('editor-warning', 'editor-consent'):
                paint = editor_warning(image, vision, phase == 'editor-consent')
            elif phase in ('base-before-growth', 'population-menu', 'grown-base'):
                paint = city_paint(image, ocr, populated_city(point['world'])['population'], phase == 'population-menu')
            elif phase in ('open-agenda', 'highlight-supreme-leader'):
                native = council.read_native(driver, 'open-council', True, None)
                paint = vote.motion_paint(image, ocr, native, int(phase == 'highlight-supreme-leader'))
            elif phase in ('open-ballot', 'cast-yea', 'victory-notice', 'victory-chronicle', 'memorial'):
                root, election = governor.council_state(driver)
                native = {'council_window': root, 'election': election}
                if phase in ('open-ballot', 'cast-yea'):
                    paint = ballot_paint(image, ocr, phase == 'cast-yea')
                    buttons, focus = vote.registered_buttons(driver, paint['buttons'])
                    native.update(buttons=buttons, focused_button=focus)
                elif phase == 'victory-notice':
                    paint = victory_paint(image, ocr)
                    native.update(victory_widgets(driver))
                else:
                    paint = memorial_paint(image, ocr, phase == 'memorial')
            else:
                paint = map_paint(image, ocr, phase == 'open-commlink')
                if phase in ('editor-off', 'open-commlink'):
                    paint['population'] = city.population_badge(image, ocr, (141, 706, 173, 728), contract.POPULATION)
                if phase == 'open-commlink':
                    native = council.read_native(driver, 'open-commlink', True, None)
        except VisionError as failure:
            previous, error = None, failure
        else:
            point.update(id=phase, paint=paint, native=native)
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f'Original Supreme Leader success checkpoint {phase} did not settle: {error}')


def capture(case, args, directory, prior):
    fixture = case['input']['fixture']
    baseline, = read_json(LIVE.CASES)['cases']
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        source = vote.drop.source_fixture(driver.work / 'game', fixture)
        raw = ORIGINAL.setup(driver, observer, vision, directory, baseline['input']['fixture']['reference_rng_seed'])
        identities = ORIGINAL.Identity(raw)
        contacts = [{'from': source, 'to': target, 'prior_status': 0, 'initial_status': 8}
                    for rival in fixture['gaian_known_contacts'] for source, target in ((1, rival), (rival, 1))]
        LIVE.stage_contact(driver, contacts)
        shared = LIVE.opening.opening_state(driver, ORIGINAL.native(driver), identities)
        shared['diplomacy'] = LIVE.native_diplomacy(driver)
        if shared != prior['trace'][0]['world']:
            raise ProtocolError('Original winning Council fixture differs before population editing')

        points, populations = [], []
        for phase in case['input']['actions']:
            if phase in ('editor-warning', 'editor-off'):
                ORIGINAL.base.raw_key(driver, 'ctrl+k')
            elif phase == 'editor-consent':
                council.click_center(driver, points[-1]['paint']['choices'][1]['bounds'])
            elif phase == 'editor-enabled':
                council.click_center(driver, points[-1]['paint']['ok'])
            elif phase == 'base-before-growth':
                ORIGINAL.base.raw_key(driver, 'Return')
            elif phase == 'population-menu':
                council.click_center(driver, points[-1]['paint']['edit_base'])
            elif phase == 'grown-base':
                increase = points[-1]['paint']['menu']['increase']['bounds']
                edit = points[-2]['paint']['edit_base']
                populations.append(populated_city(points[-1]['world'])['population'])
                for expected in range(2, fixture['capital_population'] + 1):
                    if expected > 2:
                        council.click_center(driver, edit)
                    council.click_center(driver, increase)
                    value = populated_city(ORIGINAL.native(driver))['population']
                    if value != expected:
                        raise ProtocolError(f'Original editor failed population increment to {expected}')
                    populations.append(value)
            elif phase == 'map-before-editor-off':
                ORIGINAL.base.raw_key(driver, 'Escape')
            elif phase == 'open-commlink':
                council.click_center(driver, points[-1]['paint']['commlink_button'])
            elif phase == 'open-agenda':
                council.click_center(driver, points[-1]['paint']['commlink']['council'])
            elif phase == 'highlight-supreme-leader':
                ORIGINAL.base.raw_key(driver, 'Down')
            elif phase in ('open-ballot', 'cast-yea', 'victory-notice'):
                name = 'yea' if phase == 'cast-yea' else 'ok'
                council.click_center(driver, points[-1]['paint']['buttons'][name])
            elif phase == 'victory-chronicle':
                council.click_center(driver, points[-1]['paint']['ok'])
            elif phase == 'memorial':
                council.click_center(driver, points[-1]['paint']['button']['bounds'])
            points.append(observe(driver, vision, directory, phase))
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'population_increments': populations,
                  'shared_initial': shared, 'trace': points}
        contract.validate_output(output, prior, fixture)
        return dict(driver.metadata, **source, ocr_version=vision.vision.version,
                    ocr_model_sha256=vision.vision.model_sha256,
                    prior_vote_sha256=hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest()), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original winning Supreme Leader route')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='supreme-leader-success-', dir=args.artifacts))
    print(f'Original winning Supreme Leader artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    reference, result = capture(case, args, directory, prior_observation())
    if initial != fingerprint():
        raise ProtocolError('Original winning Supreme Leader adapter changed during capture')
    write_response(dict(reference, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original winning Supreme Leader capture failed: {error}', file=sys.stderr)
        raise
