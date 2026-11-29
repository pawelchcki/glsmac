#!/usr/bin/env python3
"""Trace the original Dogpile objectives, aborted turn, handoffs, and incoming call."""

import argparse
from contextlib import ExitStack
import hashlib
import re
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_dogpile_original as setup
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile-round.json'
PRIOR = HERE / 'observations/smac-gog-classic-hotseat-dogpile.json'
classic, editor, hotseat, hud, landing = setup.classic, setup.editor, setup.hotseat, setup.hud, setup.landing
paint, spatial, stock, turns = setup.paint, setup.spatial, setup.stock, setup.turns


def objectives(image, ocr, score, energy):
    title = editor.label(image, ocr, (394, 263, 627, 280), 'DOGPILE ON THE HIVE')
    objective = editor.label(image, ocr, (246, 309, 784, 331),
                             'OBJECTIVES: CONTROL AS MANY OBJECTIVE BASES AS POSSIBLE BY M.Y. 2300')
    count = editor.label(image, ocr, (326, 369, 698, 390),
                         f'OBJECTIVE BASES CURRENTLY UNDER YOUR CONTROL: {score}')
    return {
        'title': title,
        'panel_bounds': hud.frame(image, (178, 286, 848, 416), editor.OUTLINE),
        'objective': objective,
        'deadline': 2300,
        'counter': count,
        'controlled_bases': score,
        'ok': editor.button(image, ocr, (176, 420, 847, 445), (495, 426, 530, 442), 'OK'),
        'campaign': turns.campaign(image, ocr, 2251, energy),
    }


def choice(image, ocr, y, x, width, label, selected, alternate=None):
    focus = editor.selection(image, selected, label, (x + width - 16, y + 6))
    text = hotseat.hq.text(image, ocr, (x + 3, y + 2, x + 390, y + 19), {editor.BLACK},
                           label, alternate=alternate)
    return {
        'label': label,
        'selected': focus,
        'glyph_bounds': text['bounds'],
        'bounds': paint.bounds(image, (x, y, x + width, y + 20),
                               editor.SELECTED if selected else editor.NORMAL),
    }


def end_turn(image, ocr, proceed, energy):
    lines = stock.rows_of_text(image, (271, 288, 748, 331))
    if len(lines) != 2 or 'HAVE NOT YET MOVED' not in paint.text(image, lines[0], editor.BLUE, ocr):
        raise VisionError('waiting for original end-turn warning for remaining units')
    return {
        'title': editor.label(image, ocr, (383, 262, 639, 280), 'OPERATIONS DIRECTOR'),
        'message_frame': hud.frame(image, (267, 286, 756, 386), editor.OUTLINE),
        'text_bounds': [paint.bounds(image, region, {editor.BLUE}) for region in lines],
        'choices': [
            choice(image, ocr, 340, 272, 477, 'CANCEL.', not proceed),
            choice(image, ocr, 362, 272, 477, 'YES, END THE TURN.', proceed,
                   alternate='YES, OND THE TURN.'),
        ],
        'ok': editor.button(image, ocr, (271, 391, 752, 415), (491, 395, 531, 413), 'OK'),
        'campaign': turns.campaign(image, ocr, 2251, energy),
    }


def covered_spartan(image, ocr):
    black_fields = [(0, 0, 1024, 253), (0, 254, 146, 508), (877, 254, 1024, 508)]
    if any(image.crop(region).getbbox() for region in black_fields):
        raise VisionError('waiting for original Spartan handoff to cover the campaign map')
    if not {hotseat.BLUE, (120, 164, 212)}.isdisjoint(image.crop((413, 441, 840, 459)).getdata()):
        raise VisionError('waiting for the original empty Spartan password field')
    if not {hud.TEAL_TEXT, hud.GREEN_TEXT}.isdisjoint(image.crop((784, 726, 902, 754)).getdata()):
        raise VisionError('waiting for original handoff to hide HUD campaign values')
    ink = hotseat.ink
    return {
        'frame': hotseat.hq.bounds(image, (172, 253, 853, 470), hotseat.hq.FRAME),
        'title': ink(image, ocr, (395, 259, 627, 279), 'HOTSEAT/EMAIL MULTIPLAYER'),
        'heading': ink(image, ocr, (434, 307, 595, 330), 'NEXT PLAYER TURN'),
        'leader': ink(image, ocr, (379, 349, 646, 370), setup.LEADERS[0]),
        'year': ink(image, ocr, (436, 388, 593, 412), 'MISSION YEAR 0'),
        'password': {
            'entry_bounds': hotseat.empty_password_surface(image),
            'prompt': ink(image, ocr, (180, 440, 402, 463), 'SET PASSWORD OR PRESS ENTER:', (120, 164, 212)),
            'entered': False,
        },
        'buttons': [hotseat.modal_button(image, ocr, 'SAVE AND EXIT', (178, 473, 510, 496)),
                    hotseat.modal_button(image, ocr, 'OK', (513, 473, 843, 496))],
        'covered_regions': black_fields,
        'campaign_values_hidden': True,
        'hud': hotseat.map_chrome(image, ocr, True),
    }


def spartan_guide(image, ocr):
    lines = stock.rows_of_text(image, (20, 632, 627, 715))
    if len(lines) != 4 or 'TRAINED CHAOS SPEEDER' not in paint.text(image, lines[0], editor.BLUE, ocr):
        raise VisionError('waiting for original Spartan Speeder tutorial')
    return {
        'frame': hud.frame(image, (14, 629, 633, 721), editor.OUTLINE),
        'text_bounds': [paint.bounds(image, region, {editor.BLUE}) for region in lines],
        'close': editor.button(image, ocr, (21, 722, 628, 748), (296, 727, 354, 745), 'CLOSE'),
        'campaign': turns.campaign(image, ocr, 2251, 486),
    }


def selected_unit(image, ocr, spartan):
    name, second, home, move, order, tile = (
        ('TRAINED CHAOS', 'SPEEDER', "ASSASSIN'S REDOUBT", '3', 'NO ORDERS', [8, 48]) if spartan
        else ('ECM PLASMA', 'GARRISON', 'SHENG-JI YANG BASE', '1', 'HOLD', [3, 39])
    )
    text = hotseat.hq.text
    caption = turns.caption
    return {
        'name': caption(image, ocr, (22, 638, 119, 653), name),
        'name_second_line': text(image, ocr, (43, 653, 100, 667), {hud.GREEN_TEXT}, second,
                                 alternate='SNEEDER' if spartan else None),
        'home': text(image, ocr, (11, 695, 131, 708), {hud.GREEN_TEXT}, home,
                     alternate=None if spartan else 'SHENO-JI YANO BASE'),
        'movement': caption(image, ocr, (12, 710, 87, 723), f'MOVES: {move}'),
        'orders': caption(image, ocr, (12, 724, 91, 737), order),
        'tile': caption(image, ocr, (181, 677, 237, 698), f'({tile[0]},{tile[1]})'),
        'tile_xy': tile,
    }


def believers_call(image, ocr):
    region = (300, 241, 862, 266)
    invitation = paint.text(image, region, editor.BLUE, ocr)
    channel = re.search(r'SISTER MIRIAM OF THE BELIEVERS ON CHANNEL ([0-9]+)\.', invitation)
    if channel is None or 'PUT HER' not in invitation:
        raise VisionError('waiting for the original Believer commlink invitation')
    lines = [paint.bounds(image, region, {editor.BLUE})]
    wrapped = 'THROUGH?' not in invitation
    if wrapped:
        last_line = (317, 267, 415, 290)
        if paint.text(image, last_line, editor.BLUE, ocr) != 'THROUGH?':
            raise VisionError('waiting for the wrapped original call line')
        lines.append(paint.bounds(image, last_line, {editor.BLUE}))
    return {
        'speaker': 'Sister Miriam of the Believers',
        'channel_displayed': True,
        'message_prefix_bounds': paint.bounds(image, (300, 241, 655, 266), {editor.BLUE}),
        'message_top_edge_bounds': paint.bounds(image, (314, 244, 847, 245), {editor.OUTLINE}),
        'private_channel': {
            'number': int(channel[1]), 'message_line_bounds': lines,
            'message_frame': hud.frame(image, (314, 243, 849, 294 if wrapped else 274), editor.OUTLINE),
        },
        'choices': [
            choice(image, ocr, 413, 183, 655, 'YES, SWITCH TO MAIN VIEWSCREEN.', True,
                   alternate='YOS, SWITCH TO MAIN VIEWSCREEN.'),
            choice(image, ocr, 435, 183, 655, 'NO, CLOSE THE CHANNEL.', False),
            choice(image, ocr, 457, 183, 655, 'DISPLAY FACTION LEADER PROFILE.', False),
        ],
        'ok': editor.button(image, ocr, (178, 486, 847, 509), (490, 490, 531, 505), 'OK'),
        'campaign': turns.campaign(image, ocr, 2252, 449),
        'unit': selected_unit(image, ocr, False),
    }


def capture(driver, ocr, directory, config):
    suite = read_json(setup.CASES)
    initial, = suite['cases']
    expected = validate_observations(read_json(PRIOR), suite)[config['prefix']]
    prefix = setup.capture(driver, ocr, directory, initial['input'])
    if canonical(prefix) != canonical(expected):
        raise ProtocolError('fresh round differs from the verified original scenario setup')

    trace = []

    def observe(identity, reader):
        point = landing.settled(driver, ocr, directory / f'{identity}.png', reader)
        trace.append({'id': identity, 'locations': point})
        return point

    def confirm(identity, proceed, energy):
        return observe(identity, lambda image: end_turn(image, ocr, proceed, energy))

    def click(control):
        stock.click(driver, control['bounds'], stock.center(control['bounds']))

    def review_objectives():
        subprocess.run(['xdotool', 'key', '--clearmodifiers', 'equal'],
                       env=driver.env, check=True, timeout=10)

    hive_ready = prefix['trace'][-1]['locations']
    review_objectives()
    hive_objectives = observe('hive-objectives', lambda image: objectives(image, ocr, 11, 449))
    click(hive_objectives['ok'])
    same_hive = observe('hive-objectives-closed', lambda image: setup.active_hive_map(image, ocr))
    turn = same_hive['hud']['controls']['turn-complete']
    click(turn)
    warning = confirm('hive-warning-default', False, 449)
    click(warning['ok'])
    after_cancel = observe('hive-turn-canceled', lambda image: setup.active_hive_map(image, ocr))
    if not hive_ready == same_hive == after_cancel:
        raise ProtocolError('original Dogpile objective review or cancellation altered the measured active Hive state')
    click(turn)
    warning = confirm('hive-warning-reopened', False, 449)
    click(warning['choices'][1])
    choice_confirmed = confirm('hive-warning-yes', True, 449)
    click(choice_confirmed['ok'])
    spartan = observe('spartan-covered', lambda image: covered_spartan(image, ocr))
    click(spartan['buttons'][1])
    observe('spartan-speeder-guide', lambda image: spartan_guide(image, ocr))
    review_objectives()
    review = observe('spartan-objectives', lambda image: {
        **objectives(image, ocr, 0, 486), 'unit': selected_unit(image, ocr, True),
    })
    click(review['ok'])
    spartan_ready = observe('spartan-objectives-closed', lambda image: {
        'campaign': turns.campaign(image, ocr, 2251, 486),
        'unit': selected_unit(image, ocr, True),
        'hud': hotseat.map_chrome(image, ocr, False),
    })
    click(spartan_ready['hud']['controls']['turn-complete'])
    warning = confirm('spartan-warning-default', False, 486)
    click(warning['choices'][1])
    proceed = confirm('spartan-warning-yes', True, 486)
    click(proceed['ok'])
    hive = observe('second-hive-covered', lambda image: hotseat.handoff(image, ocr, 'hive', 2252))
    click(hive['buttons'][1])
    invitation = observe('second-hive-incoming-call', lambda image: believers_call(image, ocr))
    private_channel = invitation.pop('private_channel')
    (directory / 'private-channel-readback.json').write_text(canonical(private_channel) + '\n')
    return {
        'prefix': config['prefix'], 'prefix_checkpoints': len(prefix['trace']),
        'space': spatial.VIEWPORT_SPACE, 'size': config['viewport'],
        'scenario_sha256': prefix['scenario_sha256'], 'trace': trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original Dogpile round case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-hotseat-dogpile-round-', dir=args.artifacts))
    print(f'Private original Dogpile round captures: {directory}', file=sys.stderr, flush=True)
    sources = {Path(__file__), CASES, PRIOR, setup.CASES, Path(setup.__file__),
               *(Path(module.__file__) for module in (editor, classic, hotseat, hud, landing, paint, spatial, stock, turns))}
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in sorted(sources))).hexdigest()
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        observed = capture(driver, ocr, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': observed}])


if __name__ == '__main__':
    main()
