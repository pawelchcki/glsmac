#!/usr/bin/env python3
"""Record original Hive negotiation geometry through the known treaty refusal."""

import argparse
from contextlib import ExitStack
import hashlib
from itertools import groupby
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from compare import validate_observations
from protocol import ProtocolError, canonical, load_request, write_response
from state_trace import diplomacy_live_original as live
from ui import faction_setup_native, hive_diplomacy_locations_contract as contract
from ui import lower_hud_widget_tree_original as lower, map_widget_tree_original as map_gui
from ui import native_widget_tree as native, spatial
from ui import workshop_trace_original as labels
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / 'cases/hive-diplomacy-locations.json'
CONTRACT = DIRECTORY / 'hive-diplomacy-locations.md'
BASELINE = live.CASES.parent.parent / 'observations/smacx-gog-2.0-hive-commlink-negotiation.json'
ORIGINAL = live.original
PORTRAIT_POPUP = 0x00733990
PORTRAIT_CLASS = 0x0066B478
DIALOG_CLASS = 0x006695C8
LIST_CLASS = 0x00669BE8
LIST_COUNT = 0xAE4
LIST_SELECTION = 0xB04
COMMLINK_LIST = 0x007FD648
COMMLINK_LIST_CLASS = 0x0066C9F0
COUNCIL = 0x007FE80C
DIPLOMACY_BUTTON_OFFSETS = {'datalinks': 0x2158, 'profile': 0x2CA4, 'hqinfo': 0x37F0}
ORANGE_FACES = {(57, 50, 18), (51, 19, 7), (136, 69, 28), (161, 86, 15)}
SELECTION_FACE = {(104, 140, 196), (120, 164, 212)}
CHOICE_FRAGMENTS = {
    'decline-exchange': 'NO', 'accept-exchange': 'DEAL', 'consult-datalinks': 'DATALINKS',
    'decline-request': 'FABRICATEDTALES', 'gift-technology': 'SHALLTRANSMIT', 'request-payment': 'COVERMYEXPENSES',
    'request-exchange': 'INEXCHANGE', 'accept-treaty': 'VALUABLEFRIEND', 'refuse-treaty': 'SOCIALEXPERIMENTS',
    'end-call': 'FINISHEDHERE', 'make-proposal': 'PROPOSAL', 'protest-territory': 'VIOLATEDMYTERRITORY',
}


def fingerprint():
    digest = hashlib.sha256()
    for dependency in (live, lower, map_gui):
        digest.update(dependency.fingerprint().encode())
    for path in (Path(__file__), Path(contract.__file__), Path(labels.__file__), Path(faction_setup_native.__file__),
                 CASES, CONTRACT, BASELINE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_trees(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        popup = memory.address(PORTRAIT_POPUP)
        map_root = memory.address(map_gui.MAP_ROOT)
        hud_root = memory.address(lower.HUD_ROOT)
        contacts = memory.address(COMMLINK_LIST)
        focus = memory.image_word(faction_setup_native.FOCUSED_CONTROL)
        if memory.word(popup) != memory.address(PORTRAIT_CLASS) or memory.word(popup + native.WIN_PARENT) != map_root:
            raise ProtocolError('Original Hive portrait popup has an unexpected native class or map owner')
        if memory.word(hud_root) != memory.address(lower.HUD_CLASS) or memory.word(hud_root + native.WIN_PARENT):
            raise ProtocolError('Original Hive lower HUD owner has an unexpected native class or parent')
        if memory.word(contacts) != memory.address(COMMLINK_LIST_CLASS) or memory.word(contacts + native.WIN_PARENT) != hud_root:
            raise ProtocolError('Original Commlink container has an unexpected native class or lower HUD owner')
        flat_type = memory.address(lower.FLAT_BUTTON_CLASS)
        modal_lists = {}

        def popup_role(address, parent, index):
            if address == popup:
                return contract.ROOT, 'portrait-popup'
            kind = memory.word(address)
            if parent == contract.ROOT and kind == memory.address(DIALOG_CLASS):
                return f'dialog-{index}', 'modal-dialog'
            if parent.startswith('dialog-') and kind == flat_type:
                return f'{parent}/ok', 'flat-button'
            if parent.startswith('dialog-') and kind == memory.address(LIST_CLASS):
                name = f'{parent}/choice-list'
                modal_lists[name] = {'count': memory.word(address + LIST_COUNT, signed=True),
                                     'selected': memory.word(address + LIST_SELECTION, signed=True)}
                return name, 'choice-list'
            return None

        hud_buttons = {popup + offset: name for name, offset in DIPLOMACY_BUTTON_OFFSETS.items()}
        for member, name in ((4, 'commlink'), (6, 'world-map-control'), (7, 'detail-map-control')):
            hud_buttons[hud_root + lower.FLAT_BUTTONS_OFFSET + member * lower.FLAT_BUTTON_SIZE] = name
        world_map = memory.address(lower.WORLD_MAP)
        council = memory.address(COUNCIL)
        focused = None

        def hud_role(address, _parent, _index):
            nonlocal focused
            if address == hud_root:
                return 'lower-hud', 'main-interface'
            if address == contacts:
                return 'commlink-list', 'contacts-window'
            if address == world_map:
                name, kind = 'world-map', 'world-window'
            elif address in hud_buttons:
                if memory.word(address) != flat_type:
                    raise ProtocolError('Original Hive named lower HUD control has an unexpected native class')
                name, kind = hud_buttons[address], 'flat-button'
            else:
                return None
            if focus == address:
                focused = name
            return name, kind

        def contacts_role(address, _parent, _index):
            if address == contacts:
                return 'commlink-list', 'contacts-window'
            if address != council or memory.word(address) != flat_type:
                raise ProtocolError('Original Commlink Council registration has an unexpected native class')
            return 'council', 'flat-button'

        popup_nodes = native.collect(memory, popup, popup_role)
        hud = {node['id']: node for node in native.collect(memory, hud_root, hud_role)}
        if focused not in hud or not hud[focused]['subtree_visible']:
            raise ProtocolError('Original Hive focused control is outside the verified lower HUD controls')
        # The contacts container has viewport coordinates despite its registry
        # parent. Its Council child is relative to that independently checked root.
        contacts_nodes = native.collect(memory, contacts, contacts_role) if hud['commlink-list']['subtree_visible'] else []
        active_lists = [modal_lists[node['id']] for node in popup_nodes
                        if node['id'] in modal_lists and node['subtree_visible']]
        if len(active_lists) > 1:
            raise ProtocolError('Original Hive modal has more than one visible choice list')
        controls = {name: hud[name]['viewport_bounds'] for name in contract.HUD if hud[name]['subtree_visible']}
        if not popup_nodes[0]['subtree_visible']:
            controls = {}
        return {'popup_widgets': popup_nodes, 'commlink_widgets': contacts_nodes, 'hud_controls': controls,
                'native_commlink_button': hud['commlink']['viewport_bounds'],
                'focused_widget': {key: hud[focused][key] for key in ('id', 'parent', 'viewport_bounds')},
                'native_list': active_lists[0] if active_lists else None}
    finally:
        memory.close()


def line_span(image):
    pixels = image.load()
    for y in range(101, 109):
        for foreground, group in groupby(range(192, 833), lambda x: pixels[x, y] == spatial.FRAME_GREEN):
            xs = list(group)
            if foreground and len(xs) > 600:
                return [xs[0], y, xs[-1] + 1, y + 1]
    raise VisionError('Original Hive dialog paint has no continuous upper frame stroke')


def black_label(image, bounds, ocr):
    left, top, right, bottom = bounds
    return labels.label_mask(image, (left + 2, top + 2, right - 2, bottom - 2), (0, 0, 0), ocr)


def choice_row(image, ocr, name, index):
    y = 305 + 22 * index
    bounds = spatial.measure_bounds(image, (207, y - 1, 812, y + 21), spatial.CONTROL_FILL.__contains__)
    mask = black_label(image, bounds, ocr)
    if mask is None:
        raise VisionError('Original Hive choice unexpectedly has no painted label')
    reads = [re.sub(r'[^A-Z0-9]', '', ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                                          ocr.Image.Resampling.NEAREST))) for scale in (3, 4, 5)]
    if sum(CHOICE_FRAGMENTS[name] in value for value in reads) < 2:
        raise VisionError(f'Original Hive choice identity could not be confirmed at row {index}')
    x, top, right, bottom = bounds
    ink = spatial.measure_bounds(image, (x + 2, top + 2, right - 2, bottom - 2), lambda pixel: pixel == (0, 0, 0))
    highlighted = image.getpixel((bounds[2] - 8, top + 6)) in SELECTION_FACE
    return {'id': name, 'index': index, 'bounds': bounds, 'glyph_bounds': ink, 'highlighted': highlighted}


def dialog_paint(image, ocr, stage):
    frame_green = {(49, 78, 44)}
    measure = lambda box, colors: spatial.measure_bounds(image, box, colors.__contains__)
    frames = {'top-frame-stroke': line_span(image),
              'header-frame': measure((200, 107, 823, 134), frame_green),
              'portrait-frame': measure((205, 135, 339, 295), {(30, 53, 30), (26, 47, 27)}),
              'message-frame': measure((337, 134, 820, 247), frame_green)}
    ok = measure((207, 501, 814, 528), spatial.CONTROL_FILL)
    if labels.read_label(black_label(image, ok, ocr), ocr) != 'OK':
        raise VisionError('Original Hive acknowledgment label is missing')
    buttons = {'datalinks': measure((264, 716, 512, 742), spatial.CONTROL_FILL),
               'profile': measure((513, 716, 759, 742), spatial.CONTROL_FILL),
               'hqinfo': measure((782, 721, 901, 758), spatial.CONTROL_FILL),
               'world-map-control': measure((902, 722, 959, 761), lower.MAP_PALETTE),
               'detail-map-control': measure((960, 721, 1019, 762), lower.MAP_PALETTE)}
    for name in ('datalinks', 'profile', 'hqinfo'):
        if labels.read_label(black_label(image, buttons[name], ocr), ocr) != name.upper():
            raise VisionError('Original Hive lower HUD control label differs')
    status = None
    if stage == 'truce-further-business':
        status_box = (340, 620, 424, 636)
        status = {'text': live.text(image, ocr, status_box),
                  'bounds': spatial.measure_bounds(image, status_box, lambda p: p[2] > 80 and p[2] > p[0] + 20)}
    choices = [choice_row(image, ocr, name, index) for index, name in enumerate(contract.CHOICES[stage])]
    return {'frames': frames, 'ok': ok, 'hud_controls': buttons, 'choices': choices, 'status': status}


def map_paint(image, ocr, stage):
    measure = lambda box, colors: spatial.measure_bounds(image, box, colors.__contains__)
    painted = {'commlink_button': lower.hud.button_face(image, (892, 521, 1024, 557), (920, 539), ORANGE_FACES)}
    if stage == 'commlink-open':
        council = (892, 470, 1019, 494)
        if live.text(image, ocr, council, orange=True) != 'COUNCIL':
            raise VisionError('Original Commlink Council label is missing')
        painted.update(council=measure(council, ORANGE_FACES),
                       contact_glyphs=measure((883, 358, 962, 383), {(0, 97, 235)}),
                       list_frame=measure((889, 361, 1022, 513), {(14, 34, 67)}),
                       votes_glyphs=measure((918, 495, 1005, 510), {(255, 255, 255)}))
    return painted


def point_for(driver, vision, identities, directory, action, expected):
    stage = 'map'
    key = action['kind']
    name = action['id']
    if key != 'snapshot':
        control, stage = live.ACTIONS[key]
        if isinstance(control, str):
            ORIGINAL.base.raw_key(driver, control)
        else:
            driver.click(*control)
    frame = directory / f'{name}.png'
    state = live.observe(driver, vision, identities, frame, stage)
    if state != expected:
        raise ProtocolError(f'Original Hive full world and relationship state differs at {name}')
    widgets = read_trees(driver)
    with vision.Image.open(frame) as png:
        image = png.convert('RGB')
    if name in contract.CHOICES:
        paint = dialog_paint(image, vision.vision, name)
    else:
        paint = map_paint(image, vision.vision, name)
    relationships = state['diplomacy']['relationships']
    pair = [relationships['player:1']['status'][2], relationships['player:2']['status'][1]]
    return {'id': name, 'state_sha256': hashlib.sha256(canonical(state).encode()).hexdigest(),
            'session': state['diplomacy']['session'], 'pair_status': pair,
            'selected_row': state['diplomacy_ui'].get('selected'), **widgets, 'paint': paint}


def capture(case, args, directory):
    source = live.read_json(live.CASES)
    inputs = next(row['input'] for row in source['cases'] if row['id'] == case['input']['reference_case'])
    baseline = validate_observations(live.read_json(BASELINE), source)[case['input']['reference_case']]
    expected = {point['id']: point['state'] for point in baseline['checkpoints']}
    with ExitStack() as cleanup:
        observer = ORIGINAL.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = ORIGINAL.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        maps = driver.work / 'game/maps'
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == '.mp':
                candidate.unlink()
        map_data = ORIGINAL.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        fixture = inputs['fixture']
        world = ORIGINAL.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        identities = ORIGINAL.Identity(world)
        live.stage_contact(driver, fixture['contact'])
        trace = []
        for action in inputs['actions']:
            trace.append(point_for(driver, vision, identities, directory, action, expected[action['id']]))
            (directory / 'location-progress.json').write_text(json.dumps(trace, indent=2) + '\n')
        output = {'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE, 'trace': trace}
        contract.validate_output(output)
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    state_baseline_sha256=hashlib.sha256(BASELINE.read_bytes()).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request['cases'] != json.loads(CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Hive location input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='hive-diplomacy-locations-', dir=args.artifacts))
    print(f'Original Hive diplomacy location artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original Hive location recorder changed during execution')
    write_response(dict(metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        observation='Original Hive popup, portrait frames, choice rows, and focus through refusal.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive diplomacy location trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
