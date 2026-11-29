#!/usr/bin/env python3
"""Record the original University's alternate free technology and research target."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_guard_second_original as prior, ai_technology_original as technology
from state_trace import ai_university_research_variant_contract as contract
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


original, guard, rendering, bloom = prior.original, prior.prior, prior.rendering, prior.bloom


def fingerprint():
    digest = hashlib.sha256((prior.fingerprint() + technology.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.FIRST_RECORD, contract.SECOND_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def verified_technology_names(driver):
    memory = original.NativeMemory(driver)
    try:
        return {identity: memory.text(memory.image_word(technology.TECH_DEFINITIONS + identity * technology.TECH_STRIDE + 4))
                for identity in contract.TECH_NAMES}
    finally:
        memory.close()


def view_university(state, tiles):
    index = {tuple(row[1:3]): row for row in tiles}
    city, = [row for row in state['bases'] if row['owner'] == contract.UNIVERSITY]
    scout, = [row for row in state['units'] if row['owner'] == contract.UNIVERSITY]
    return {'city_tile': index[city['x'], city['y']], 'scout_tile': index[scout['x'], scout['y']]}


def check_previous_worlds(states, first, second):
    expected = {row['id']: row['state'] for row in first['checkpoints']}
    expected['resolved-2102'] = expected['settled']
    expected['resolved-2103'] = second['checkpoints'][-1]['state']
    for name, observed in states.items():
        frozen = {key: value for key, value in expected[name].items() if key not in {'capital_guard_trace', 'second_guard_trace'}}
        if contract.prior_world(observed) != frozen:
            raise ProtocolError(f'Original University variant changed the frozen all-player world at {name}')


def capture_case(args, case, manifest, previous_first, previous_second, directory):
    observer = original.base.FactionVision()
    vision = bloom.stock.ColonyVision()
    driver = None
    try:
        driver = technology.TechnologyDriver(args.assets, args.wine, directory)
        maps = driver.work / 'game/maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        data = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(data)
        fixture = manifest['input']['fixture']
        technology.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        original.timing.hold_units(driver)
        paint = prior.view(driver, vision, directory, 2101)
        raw = original.native(driver)
        held, entry = guard.snapshot(driver, raw)
        held['capital_guard_presentation'] = paint
        prepared, staged = guard.snapshot(driver, guard.stage(driver, raw, fixture))
        first, first_tiles = prior.next_year(driver, vision, directory, 2102)
        original.timing.hold_units(driver)
        bloom.opening.wait_turn_complete(driver, vision, directory / 'ready-2103.png')
        second, second_tiles = prior.next_year(driver, vision, directory, 2103)
        second['second_round_terrain'] = rendering.contract.terrain(first_tiles, second_tiles)
        frames = ((held, entry), (prepared, staged), (first, first_tiles), (second, second_tiles))
        points = []
        for spec, (state, tiles) in zip(case['input']['checkpoints'], frames, strict=True):
            state['terrain'] = rendering.contract.terrain(entry, tiles)
            state['university_locations'] = view_university(state, tiles)
            points.append({**spec, 'state': state})
        names = verified_technology_names(driver)
        events = driver.finish()
        path = directory / 'progress.json'
        path.write_text(json.dumps({'checkpoints': points, 'events': events, 'names': names}, indent=2) + '\n')
        check_previous_worlds({row['id']: row['state'] for row in points}, previous_first, previous_second)
        second['university_variant'] = contract.normalize(points, case['input']['fixture'], events, names)
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        first_guard_record_sha256=hashlib.sha256(contract.FIRST_RECORD.read_bytes()).hexdigest(),
                        second_guard_record_sha256=hashlib.sha256(contract.SECOND_RECORD.read_bytes()).hexdigest())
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
        raise ProtocolError('Undeclared original University research variant')
    initial = fingerprint()
    first_cases, second_cases = read_json(guard.contract.CASES), read_json(prior.contract.CASES)
    first_record, second_record = read_json(contract.FIRST_RECORD), read_json(contract.SECOND_RECORD)
    if ((first_record['repeat'], second_record['repeat']) != (2, 2)
            or (first_record['reference']['adapter_sha256'], second_record['reference']['adapter_sha256'])
            != (guard.fingerprint(), prior.fingerprint())):
        raise ProtocolError('Original University variant requires both exact frozen original guard reference packs')
    first_outputs = validate_observations(first_record, first_cases)
    second_outputs = validate_observations(second_record, second_cases)
    by_id = {case['id']: case for case in first_cases['cases']}
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        fixture = case['input']['fixture']
        first_id, second_id = fixture['guard_first_case'], fixture['guard_second_case']
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, by_id[first_id], first_outputs[first_id], second_outputs[second_id], directory)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original University variant pair changed its executable, map or prior records')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original University variant recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original University research variant failed: {error}', file=sys.stderr)
        raise
