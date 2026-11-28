#!/usr/bin/env python3
"""Record the original University's ordinary Social Psych completion."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_university_physics_completion_original as prior, ai_university_social_completion_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.save_load_locations_original import bounds
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
WINDOWS_HELPER = DIRECTORY / 'ai_university_social_completion_win.py'
original, bloom, rendering = prior.original, prior.bloom, prior.rendering
variant = prior.prior
guard = variant.guard


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode())
    for path in (Path(__file__), WINDOWS_HELPER, contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SocialDriver(prior.PhysicsDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def native_names(driver):
    memory = original.NativeMemory(driver)
    technology = variant.technology
    try:
        return {identity: memory.text(memory.image_word(technology.TECH_DEFINITIONS + identity * technology.TECH_STRIDE + 4))
                for identity in contract.TECH_NAMES}
    finally:
        memory.close()


def locations(state, tiles):
    index = {tuple(row[1:3]): row for row in tiles}
    return {domain: {row['id']: {'tile': [row['x'], row['y']], 'visibility_mask': index[row['x'], row['y']][6]}
                     for row in state[domain]} for domain in ('bases', 'units')}


def prefix_world(state):
    return {key: value for key, value in state.items() if key not in {
        'university_physics_completion', 'university_social_completion', 'native_entity_locations',
    }}


def check_prefix(points, previous):
    for point, frozen in zip(points[:len(previous)], previous, strict=True):
        if point['id'] != frozen['id'] or prefix_world(point['state']) != prefix_world(frozen['state']):
            raise ProtocolError(f"Original Social Psych route disagreed with the frozen Applied Physics world at {point['id']}")


def map_paint(image, vision, year):
    if year == 2112:
        glyph = bloom.glyph
        view = rendering.viewport({
            'mission-year': glyph(image, vision, 'MISSION YEAR 2112', (784, 726, 900, 741), bloom.TEAL),
            'turn-complete': glyph(image, vision, 'TURN COMPLETE', (835, 576, 966, 592), (228, 104, 24)),
            'gaia-city': glyph(image, vision, "GAIA'S LANDING", (410, 230, 618, 247), guard.camera.BASE_LABEL_COLOR),
        })
    else:
        view = guard.paint(image, vision, year)
    if year >= 2108:
        view['elements']['gaian-unit'] = bloom.glyph(image, vision, 'FORMERS', (29, 638, 118, 655), bloom.GREEN)
    if year == 2108:
        view['elements']['gaian-production-notice'] = bloom.glyph(
            image, vision, contract.FORMERS_NOTICE, (289, 585, 540, 604), bloom.TEAL)
    return view


def map_frame(driver, vision, directory, year):
    paint = rendering.frame(driver, vision, directory / f'paint-{year}.png', lambda image: map_paint(image, vision, year))
    state, tiles = guard.snapshot(driver, original.native(driver))
    state['capital_guard_presentation'] = paint
    return state, tiles


def button(image, vision, label, face, ink, colors):
    return {'label': label, 'bounds': bounds(image, face, colors),
            'glyph_bounds': bloom.glyph(image, vision, label, ink, (0, 0, 0))['bounds'],
            'measurement': 'painted-control'}


def alert(image, vision, identity):
    glyph = bloom.glyph
    dialog_colors = {(28, 80, 99), (103, 91, 181)}
    if identity == 'gaian-breakthrough':
        return rendering.viewport({
            'headline': glyph(image, vision, 'OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!', (281, 96, 744, 121), (104, 140, 196)),
            'technology': glyph(image, vision, 'BIOGENETICS', (282, 130, 742, 182), (173, 196, 192)),
            'ok': button(image, vision, 'OK', (248, 645, 777, 675), (494, 650, 532, 668), dialog_colors),
        })
    if identity == 'gaian-research-priorities':
        elements = {
            'caption': glyph(image, vision, 'CONFIRM RESEARCH PRIORITIES', (165, 256, 855, 286), bloom.BLUE),
            'ok': button(image, vision, 'OK', (177, 432, 844, 460), (477, 437, 542, 456), dialog_colors),
        }
        for index, label in enumerate(contract.PRIORITIES):
            y = 341 + 22 * index
            checked_pixels = sum(r > 50 and b > 100 for r, _, b in image.crop((185, y, 203, y + 18)).getdata())
            if not (checked_pixels < 10 or checked_pixels > 50):
                raise VisionError('Original Gaian late research priority checkbox is ambiguous')
            element = glyph(image, vision, label, (208, y, 835, y + 19), (0, 0, 0))
            elements[f'priority-{index}'] = dict(element, checked=checked_pixels > 50)
        return rendering.viewport(elements)
    back = identity == 'gaian-biogenetics-monument'
    label = 'BACK' if back else 'CLOSE'
    if vision.monuments_button(image) != label:
        raise VisionError('Original Gaian Biogenetics monument control is not ready')
    elements = {label.lower(): button(image, vision, label, (820, 744, 1024, 768), (890, 751, 961, 765), {(136, 12, 12)})}
    if back:
        title_region = (253, 126, 772, 142)
        vision.require_text(image, title_region, 'GAIAN SCIENTISTS DISCOVER BIOGENETICS')
        elements['headline'] = {'label': 'GAIAN SCIENTISTS DISCOVER BIOGENETICS',
                                'bounds': bounds(image, title_region, {(16, 228, 0)}), 'measurement': 'painted-line'}
    return rendering.viewport(elements)


def completion_round(driver, vision, directory):
    driver.click(890, 584)
    frames = {}
    inputs = ('Escape', (510, 446), (920, 758), (920, 758))
    for identity, control in zip(contract.ALERTS, inputs, strict=True):
        view = rendering.frame(driver, vision, directory / f'{identity}.png', lambda image: alert(image, vision, identity))
        state, tiles = guard.snapshot(driver, original.native(driver))
        state['gaian_research_presentation'] = view
        frames[identity] = state, tiles
        if control == 'Escape':
            original.base.raw_key(driver, control)
        else:
            driver.click(*control)
    bloom.capture.settled_round(driver, vision, directory, 2112)
    frames['resolved-2112'] = map_frame(driver, vision, directory, 2112)
    return frames


def capture(args, case, previous, guard_fixture, directory):
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = SocialDriver(args.assets, args.wine, directory)
        game_maps = driver.work / 'game/maps'
        for path in game_maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (game_maps / 'PLANET.MP').write_bytes(data)
        fixture = case['input']['fixture']
        original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        held, entry = map_frame(driver, vision, directory, 2101)
        staged, prepared = guard.snapshot(driver, guard.stage(driver, original.native(driver), guard_fixture))
        frames = {'held': (held, entry), 'prepared': (staged, prepared)}
        previous_tiles = None
        for year in range(2102, 2100 + fixture['completion_turn']):
            original.timing.hold_units(driver)
            bloom.opening.wait_turn_complete(driver, vision, directory / f'ready-{year}.png')
            driver.click(890, 584)
            bloom.capture.settled_round(driver, vision, directory, year)
            state, tiles = map_frame(driver, vision, directory, year)
            if year == 2103:
                state['second_round_terrain'] = rendering.contract.terrain(previous_tiles, tiles)
            frames[f'resolved-{year}'] = state, tiles
            previous_tiles = tiles

        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'ready-2112.png')
        driver.arm_after_hold(0)
        frames.update(completion_round(driver, vision, directory))
        points = []
        for spec in case['input']['checkpoints']:
            state, tiles = frames[spec['id']]
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            state['university_locations'] = variant.view_university(state, tiles)
            state['native_entity_locations'] = locations(state, tiles)
            points.append({**spec, 'state': state})
        definitions = native_names(driver)
        events = driver.finish()
        (directory / 'progress.json').write_text(json.dumps({'checkpoints': points, 'events': events, 'definitions': definitions},
                                                            indent=2) + '\n')
        check_prefix(points, previous)
        points[-1]['state']['university_social_completion'] = contract.normalize(points, fixture, events, definitions)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        prior_physics_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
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
        raise ProtocolError('Undeclared original University Social Psych completion input')
    initial = fingerprint()
    case, = request['cases']
    prefix, manifest = read_json(contract.PREFIX_RECORD), read_json(prior.contract.CASES)
    if prefix['repeat'] != 2 or prefix['reference']['adapter_sha256'] != prior.fingerprint():
        raise ProtocolError('Original Social Psych completion needs the exact frozen Applied Physics world')
    physics = validate_observations(prefix, manifest)[contract.PREFIX_CASE]['checkpoints']
    guard_cases = read_json(guard.contract.CASES)['cases']
    guard_fixture = next(item['input']['fixture'] for item in guard_cases if item['input']['fixture']['bilateral_flags'] == 24)
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='social-psych-', dir=args.artifacts))
    metadata, output = capture(args, case, physics, guard_fixture, directory)
    if fingerprint() != initial:
        raise ProtocolError('Original University Social Psych recorder changed during capture')
    write_response(dict(metadata, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original University Social Psych case failed: {error}', file=sys.stderr)
        raise
