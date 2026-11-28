#!/usr/bin/env python3
"""Record the original psi battle HUD at verified execution boundaries."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_psi_attack_original as psi, ai_opening_original as opening
from state_trace import ai_hive_psi_presentation_contract as contract, ai_rival_pods_original as pods
from state_trace import map_zoom_original as zoom, original, rendered_world_original as anchors
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import map_hud_locations_original as hud, spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_hive_psi_presentation_win.py'
CONTRACT_DOC = DIRECTORY / 'ai-hive-psi-presentation-contract.md'
HUD_MODE_STACK = 0x007AE778
HUD_MODE_TOP = 0x007D392C
BATTLE_OBJECT = 0x006EEED8
BATTLE_MODE_OBJECT = 0x007AE818
BATTLE_RECT_OFFSET = 0x30
MODAL_STATE = 0x009B7AE4
ORANGE, TEAL, GREEN = hud.ORANGE_TEXT, hud.TEAL_TEXT, hud.GREEN_TEXT
BLUE, GAIAN, RED, GOLD = (0, 97, 235), (16, 228, 0), (196, 20, 20), (212, 208, 116)
PANEL_INK = {(0, 0, 0), (13, 23, 36), (12, 12, 16), (35, 59, 34)}


def fingerprint():
    digest = hashlib.sha256(psi.fingerprint().encode() + zoom.fingerprint().encode() + hud.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, CONTRACT_DOC, contract.SOURCE, contract.CASES, contract.PREVIOUS):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class PresentationDriver(psi.PsiDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def native_presentation(driver):
    memory = original.NativeMemory(driver)
    try:
        camera = list(struct.unpack('<11i', memory.read(memory.address(anchors.MAP_CONSOLE + anchors.CAMERA_FIELDS), 44)))
        top = memory.image_word(HUD_MODE_TOP, signed=True)
        if not 0 <= top < 16 or memory.image_word(BATTLE_MODE_OBJECT) != memory.address(BATTLE_OBJECT):
            raise ProtocolError('Original combat HUD mode stack or registered battle object is outside the pinned layout')
        hud_mode = memory.image_word(HUD_MODE_STACK + 4 * top, signed=True)
        battle_mode = memory.image_word(BATTLE_OBJECT + 4, signed=True)
        if battle_mode != 10:
            raise ProtocolError('Original BattleWindow has an unexpected native interface mode')
        rectangles = {}
        if hud_mode == battle_mode:
            observation = memory.read(memory.address(BATTLE_OBJECT + BATTLE_RECT_OFFSET), 112)
            rectangles = {label: list(struct.unpack_from('<4i', observation, index * 16))
                          for index, label in enumerate(contract.NATIVE_RECTS) if label is not None}
        return {'camera': camera, 'hud_mode': hud_mode, 'modal_state': memory.image_word(MODAL_STATE),
                'battle_rectangles': rectangles}
    finally:
        memory.close()


def glyph(image, ocr, label, search, colors):
    box = bounds(image, search, colors)
    crop = image.crop(box)
    mask = ocr.Image.new('L', crop.size, 255)
    mask.putdata([0 if pixel in colors else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 8, 255)
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                for scale in (2, 3, 4)]
    if consensus(readings) != label:
        raise VisionError(f'Original combat HUD expected {label} in {search}, read {readings}')
    return box


def battle_elements(image, ocr, phase):
    result = {}

    def painted(identity, predicate, search):
        result[identity] = {'bounds': spatial.measure_bounds(image, search, predicate), 'measurement': 'painted-pixels'}

    def ink(identity, label, search, *colors):
        result[identity] = {'label': label, 'bounds': glyph(image, ocr, label, search, set(colors)),
                            'measurement': 'glyph-pixels'}

    card_a, card_d = (263, 578, 512, 748), (512, 578, 762, 748)
    for identity, search in (('attacker-panel', card_a), ('defender-panel', card_d)):
        result[identity] = {'bounds': hud.frame(image, search, hud.DARK_OUTLINE), 'measurement': 'painted-frame'}
    for who, search in (('hive', (12, 578, 115, 697)), ('gaian', (132, 578, 237, 697))):
        painted(f'{who}-portrait', lambda pixel: pixel not in PANEL_INK, search)
    ink('hive-faction', 'HUMAN HIVE', (9, 693, 114, 716), BLUE)
    ink('gaian-faction-line-1', "GAIA'S", (145, 693, 231, 712), GAIAN)
    ink('gaian-faction-line-2', 'STEPDAUGHTERS', (144, 712, 231, 735), GAIAN)
    ink('attacker-name', 'HIVE MIND WORMS', (266, 654, 502, 675), BLUE)
    ink('defender-name', 'SCOUT PATROL', (513, 654, 629, 675), GAIAN)
    ink('defender-destroyed', '— DESTROYED —', (514, 593, 623, 620), RED)
    painted('attacker-illustration', lambda p: p not in PANEL_INK, (303, 586, 366, 655))
    painted('defender-illustration', lambda p: p not in PANEL_INK and p != RED, (550, 586, 604, 655))
    result['attacker-stats-glyphs'] = {'bounds': bounds(image, (387, 586, 500, 602), {TEAL}),
                                       'measurement': 'glyph-pixels'}
    for identity, label, search in (
        ('attacker-psi', 'PSI: 3', (387, 602, 500, 615)),
        ('attacker-morale', 'LARVAL MASS: -12%', (387, 615, 500, 630)),
        ('attacker-strength', 'STRENGTH: 0.65', (387, 630, 500, 644)),
        ('attacker-power', 'POWER: 7', (387, 644, 500, 658)),
        ('defender-stats', '1-1-1', (634, 586, 757, 602)),
        ('defender-psi', 'PSI: 2', (634, 602, 757, 615)),
        ('defender-morale', 'VERY GREEN (+): -12%', (634, 615, 757, 632)),
        ('defender-strength', 'STRENGTH: 1.75', (634, 643, 757, 658)),
        ('defender-power', 'POWER: 0', (634, 658, 757, 672)),
    ):
        ink(identity, label, search, TEAL, GOLD)
    map_search = (486, 105, 563, 208)
    has_sprite = any(pixel == (0, 0, 255) for pixel in image.crop(map_search).getdata())
    if has_sprite != (phase == 'remove-entry'):
        raise VisionError('Expected original Mind Worm map illustration visibility differs at the native event')
    if has_sprite:
        painted('map-attacker-illustration', lambda p: p not in {(0, 0, 0), (13, 28, 48)}, map_search)
    return result


def painted_hud(frame, vision, state, phase, native):
    with vision.Image.open(frame) as png:
        if png.size != (1024, 768):
            raise VisionError('Original psi battle measurement requires the unscaled viewport')
        image = png.convert('RGB')
    ocr = vision.vision
    year = f"MISSION YEAR {2100 + state['turn']}"
    result = {'turn-complete': {'label': 'TURN COMPLETE', 'measurement': 'painted-outline',
                                'bounds': bounds(image, (780, 569, 1019, 598), {ORANGE})},
              'mission-year': {'label': year, 'measurement': 'glyph-pixels',
                               'bounds': glyph(image, ocr, year, (784, 726, 900, 741), {TEAL})}}
    if text(image, (833, 574, 977, 591), ORANGE, ocr) != 'TURN COMPLETE':
        raise VisionError('Original psi frame lacks its map turn control label')
    if native['hud_mode'] == 10:
        result.update(battle_elements(image, ocr, phase))
    elif phase == 'resolved':
        for identity, label, search in (('unexplored-label', 'UNEXPLORED', (144, 620, 231, 650)),
                                         ('tile-coordinates', '(2,6)', (185, 676, 236, 696))):
            observed = text(image, search, GREEN, ocr, compact=identity == 'tile-coordinates')
            if observed != label:
                raise VisionError(f'Original resolved map expected {label}, read {observed}')
            result[identity] = {'label': label, 'measurement': 'glyph-pixels', 'bounds': bounds(image, search, {GREEN})}
    else:
        city, = [base for base in state['bases'] if base['owner'] == 'player:1']
        result['gaian-base-label'] = {'label': city['name'].upper(), 'measurement': 'glyph-pixels',
                                      'bounds': zoom.name_glyph_bounds(image, ocr, city['name'])}
    return {'space': spatial.VIEWPORT_SPACE, 'size': list(image.size), 'elements': result}


def read_point(driver, vision, case, directory, phase, signal=None):
    frame = directory / f'{phase}.png'
    driver.snapshot(frame)
    fixture = case['input']['fixture']
    state = psi.snapshot(driver, original.native(driver), fixture)
    native = native_presentation(driver)
    if signal is not None and native['camera'] != signal['camera']:
        raise ProtocolError('Original camera changed between the event and paused frame readback')
    if signal is not None:
        (directory / f'{phase}.ack').touch()
    state['presentation'] = {'native': native, 'painted': painted_hud(frame, vision, state, phase, native)}
    if signal is not None:
        state['presentation']['event_index'] = signal['event_index']
    actions = ('held', 'prepared')
    return {'id': phase, 'after_action': phase if phase in actions else 'resolved', 'state': state}


def wait_for_marker(driver, directory, phase):
    captured = directory / f'{phase}.json'
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline and driver.process.poll() is None:
        if captured.is_file():
            return read_json(captured)
        time.sleep(.025)
    raise ProtocolError(f'Original psi debugger did not reach frame marker {phase}')


def finish_point(driver, vision, case, directory):
    previous = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and driver.process.poll() is None:
        pending = original.native(driver)
        if pending['turn'] == 2 and pending == previous:
            try:
                return read_point(driver, vision, case, directory, 'resolved')
            except VisionError:
                pass
        previous = pending
        time.sleep(.3)
    raise ProtocolError('Original psi presentation did not reach its settled MY2102 map')


def capture(args, case, directory):
    fixture = case['input']['fixture']
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = PresentationDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for entry in maps.iterdir():
            if entry.is_file() and entry.suffix.lower() == '.mp':
                entry.unlink()
        map_data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(map_data)
        source_sha = psi.stage_source(game, fixture['source_bonus'])
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / 'held-ready.png')
        raw = original.stable(driver, vision, directory / 'held-stable.png', 45, 1)
        points = [read_point(driver, vision, case, directory, 'held')]
        _, slot = psi.stage_encounter(driver, raw, fixture)
        points.append(read_point(driver, vision, case, directory, 'prepared'))
        definitions = psi.definitions(driver)
        driver.arm_after_hold(slot)
        driver.click(*case['input']['actions'][-1]['args']['click'])
        for phase in contract.MARKERS:
            points.append(read_point(driver, vision, case, directory, phase, wait_for_marker(driver, directory, phase)))
        points.append(finish_point(driver, vision, case, directory))
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        points[-1]['state']['ai_psi_attack'] = contract.original_battle(points, fixture, definitions, events)
        contract.validate(points, read_json(contract.PREVIOUS))
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        hive_source_sha256=source_sha, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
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
        raise ProtocolError('Undeclared original Hive psi battle HUD input')
    case, = request['cases']
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='original-psi-hud-', dir=args.artifacts))
    reference, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original psi HUD observer changed during recording')
    write_response(dict(reference, contract=ALGORITHM, profile=case['input']['fixture']['profile'], adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Hive psi presentation capture failed: {error}', file=sys.stderr)
        raise
