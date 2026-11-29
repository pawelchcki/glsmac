#!/usr/bin/env python3
"""Record original replies to Yang’s incoming technology-for-truce demand."""

import argparse
from copy import deepcopy
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_gift_pact_original as pact
from state_trace import ai_hive_joint_attack_original as joint
from state_trace import ai_technology_win as tech
from state_trace import first_contact_maps_original as maps
from state_trace import first_contact_tech_for_truce_contract as contract
from state_trace import first_contact_treaty_reply_original as treaty
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


first, original, active = maps.FIRST, maps.ORIGINAL, maps.active
hive, live = first.hud, first.live


def fingerprint():
    digest = hashlib.sha256((joint.fingerprint() + treaty.fingerprint()).encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PREFIX_RECORD,
                 Path(tech.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_record():
    suite = read_json(active.CASES)
    record = read_json(contract.PREFIX_RECORD)
    case, = suite['cases']
    if (case['id'] != contract.PREFIX_CASE or record['repeat'] != 2
            or record['reference']['adapter_sha256'] != active.fingerprint()):
        raise ProtocolError('Original incoming technology request requires the verified original call prefix')
    points = validate_observations(record, suite)[case['id']]['checkpoints']
    return case, points


def before_demand(args, directory, cleanup, source, declaration):
    prior_case, prior = source
    fixture = prior_case['input']['fixture']
    observer = original.base.FactionVision()
    cleanup.callback(observer.vision.close)
    vision = original.transport.base.ContextVision()
    cleanup.callback(vision.vision.close)
    driver = first.ContactDriver(args.assets, args.wine, directory)
    cleanup.callback(driver.close)
    game_maps = driver.work / 'game/maps'
    for entry in game_maps.iterdir():
        if entry.is_file() and entry.suffix.lower() == '.mp':
            entry.unlink()
    map_data = original.base.arid_map()
    (game_maps / 'PLANET.MP').write_bytes(map_data)
    raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
    actions = prior_case['input']['actions'][:contract.PREFIX_LENGTH]
    for index, action in enumerate(actions):
        if action['kind'] == 'stage-foreign-placement':
            first.stage_hidden_scout(driver, raw, fixture)
        if action['kind'] == 'move-human-scout':
            driver.arm_after_hold(0)
        control = action['args']
        if 'key' in control:
            original.base.raw_key(driver, control['key'])
        read = first.observe if index < 3 else active.active_phase
        state = read(driver, vision, directory / f"prefix-{action['id']}.png", action, fixture)
        if state != prior[index]['state']:
            raise ProtocolError(f"Original incoming request changed the known first call at {action['id']}")
    live.stage_contact(driver, declaration)
    seeded = read(driver, vision, directory / 'declared-vendetta.png', actions[-1], fixture)
    expected = deepcopy(state)
    for word in declaration:
        expected['diplomacy']['relationships'][f"player:{word['from']}"]['status'][word['to']] = word['initial_status']
    if seeded != expected:
        raise ProtocolError('Original incoming contact readback differs beyond declared Vendetta')
    knowledge, owners = capture_knowledge(driver, seeded)
    seeded.update(map_knowledge=knowledge, technology_for_truce={'technology_id': contract.TECH,
                                                               'ownership_mask': owners})
    return driver, vision, fixture, seeded, hashlib.sha256(map_data).hexdigest()


def painted_status(image, reader, region, expected):
    if expected != "V'DTTA":
        if region == (340, 620, 424, 636):
            return treaty.painted_status(image, reader, expected)
        return pact.prefix.painted_text(image, reader, region, expected)
    bounds = spatial.measure_bounds(image, region, pact.prefix.blue)
    source = image.crop(bounds)
    mask = reader.Image.new('L', source.size, 255)
    mask.putdata([0 if pact.prefix.blue(pixel) else 255 for pixel in source.getdata()])
    mask = reader.ImageOps.expand(mask, 8, 255)
    votes = [active.normalized(reader.text(mask.resize((mask.width * scale, mask.height * scale),
                                                       reader.Image.Resampling.NEAREST))) for scale in (3, 4, 5)]
    if sum(vote in {'VDTTA', 'VOTTA', 'VWOTTA'} for vote in votes) < 2:
        raise VisionError(f'Original Vendetta abbreviation differs: {votes}')
    return {'label': expected, 'bounds': bounds}


def paint_phase(image, reader, geometry, native, phase, branch):
    if phase == 'returned-to-map':
        live.read_ui(image, reader, 'map', native)
        return dict(hive.map_paint(image, reader, 'map'), view='map')
    if phase == 'commlink-open':
        measured = live.read_ui(image, reader, 'commlink', native)
        status = painted_status(image, reader, (966, 359, 1023, 384), contract.COMMLINK_STATUS[branch])
        return dict(hive.map_paint(image, reader, 'commlink-open'), view='commlink',
                    peer=measured['contact'], relationship=status)
    if (native['session'], native['modal'], native['peer_slot']) != (1, 1, 2):
        raise VisionError('Original incoming technology request portrait session is not active')
    spec = contract.PRESENTATION[phase]
    wanted = {'count': len(spec['choices']), 'selected': spec['selected']} if spec['choices'] else None
    if geometry['native_list'] != wanted:
        raise VisionError('Original incoming technology request list or selection has not settled')
    title = pact.prefix.painted_text(image, reader, (414, 110, 615, 131), spec['title'])
    status = painted_status(image, reader, (340, 620, 424, 636), spec['status'])
    choices = joint.paint_choices(image, reader, spec['choices'])
    if [row['index'] for row in choices if row['highlighted']] != ([spec['selected']] if choices else []):
        raise VisionError('Original incoming technology request has the wrong painted highlight')
    paint = hive.dialog_paint(image, reader, 'hive-greeting')
    topics = [pact.topic_paint(image, reader, (345, y, 850, y + 20), label) for y, label in spec['topics']]
    return dict(paint, title=title, status=status, choices=choices, topics=topics)


def capture_knowledge(driver, world):
    census = maps.capture_map(driver, world)
    groups = {}
    for index, mask in enumerate(census.pop('tile_visibility_masks')):
        if mask:
            groups.setdefault(mask, []).append(index)
    census['nonzero_tile_masks'] = [{'mask': mask, 'indices': groups[mask]} for mask in sorted(groups)]
    memory = original.NativeMemory(driver)
    try:
        owners = memory.read(memory.address(tech.TECH_OWNERS + contract.TECH), 1)[0]
    finally:
        memory.close()
    return census, owners


def observe(driver, vision, fixture, frame, phase, branch):
    previous, last_error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = live.native_diplomacy(driver)
        try:
            with vision.Image.open(frame) as screen:
                image = screen.convert('RGB')
                if image.size != tuple(contract.SIZE):
                    raise VisionError('Original incoming technology request requires the unscaled viewport')
                geometry = hive.read_trees(driver)
                paint = paint_phase(image, vision.vision, geometry, native, phase, branch)
            world = first.stock.colony_state(driver, original.native(driver))
            contact = first.native_locations(driver, world, fixture)
            knowledge, owners = capture_knowledge(driver, world)
        except VisionError as error:
            previous, last_error = None, error
        else:
            world.update(diplomacy=native, contact_locations=contact, map_knowledge=knowledge,
                         technology_for_truce={'technology_id': contract.TECH, 'ownership_mask': owners},
                         tech_truce_presentation={'space': spatial.VIEWPORT_SPACE, 'size': contract.SIZE,
                                                           'native_geometry': geometry, 'paint': paint})
            if world == previous:
                return world
            previous = world
        time.sleep(.25)
    raise ProtocolError(f'Original incoming technology request checkpoint {phase} did not settle: {last_error}')


def capture_case(args, case, directory, source):
    with ExitStack() as cleanup:
        declared = case['input']['fixture']
        branch = declared['reply']
        driver, vision, fixture, seeded, map_sha256 = before_demand(args, directory, cleanup, source,
                                                                declared['directed_words'])
        first_point, *later = case['input']['checkpoints']
        points = [{**first_point, 'state': seeded}]
        for spec in later:
            phase = spec['id']
            if phase == 'commlink-open':
                x, y = contract.COMMLINK_CLICK
                box = points[-1]['state']['tech_truce_presentation']['paint']['commlink_button']
                if not box[0] <= x < box[2] or not box[1] <= y < box[3]:
                    raise ProtocolError('Original technology-for-truce Commlink click missed the painted button')
                driver.click(x, y)
            for control in contract.INPUTS.get(phase, ()):
                original.base.raw_key(driver, control)
            state = observe(driver, vision, fixture, directory / f'{phase}.png', phase, branch)
            points.append({**spec, 'state': state})
            (directory / 'progress.json').write_text(json.dumps(points, indent=2) + '\n')
        events = driver.finish()
        points[-1]['state']['technology_for_truce']['events'] = events
        points[-1]['state']['technology_for_truce']['outcome'] = contract.normalize(
            points, case['input']['fixture'], source[1][contract.PREFIX_LENGTH - 1]['state'])
        output = {'checkpoints': points}
        validate_reference_output(output, case['input'])
        metadata = dict(driver.metadata, map_sha256=map_sha256, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        active_call_record_sha256=hashlib.sha256(contract.PREFIX_RECORD.read_bytes()).hexdigest())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original incoming technology request alternatives')
    initial = fingerprint()
    source = source_record()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    for case in request['cases']:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture_case(args, case, directory, source)
        if reference is not None and reference != metadata:
            raise ProtocolError('Original incoming technology request changed runtime or world source')
        reference = metadata
        rows.append({'id': case['id'], 'status': 'ok', 'output': output})
    contract.compare_cases(rows)
    if fingerprint() != initial:
        raise ProtocolError('Original incoming technology request recorder changed during capture')
    write_response(dict(reference, contract=ALGORITHM, profile=contract.PROFILE, adapter_sha256=initial), rows)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original incoming technology request failed: {error}', file=sys.stderr)
        raise
