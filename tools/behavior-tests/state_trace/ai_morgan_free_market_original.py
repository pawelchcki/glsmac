#!/usr/bin/env python3
"""Record original Morgan Free Market selection, expense, and activation."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_morgan_free_market_contract as contract
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_former_original as former
from state_trace import ai_rival_pods_original as pods, ai_technology_original as technology
from state_trace import ai_opening_original as opening, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import social_engineering_original as social
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CONTRACT_DOC = DIRECTORY / 'ai-morgan-free-market-contract.md'
WINDOWS_HELPER = DIRECTORY / 'ai_morgan_free_market_win.py'
SOCIAL_FIELDS = 0x0094B000
SOCIAL_FIELD_STRIDE = 212


def fingerprint():
    hashes = (pods.fingerprint(), former.fingerprint(), technology.fingerprint(), social.fingerprint(), locations.fingerprint())
    digest = hashlib.sha256(''.join(hashes).encode('ascii'))
    for path in (Path(__file__), contract.SOURCE, contract.CASES, CONTRACT_DOC, WINDOWS_HELPER):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class PolicyDriver(former.FormerDriver):
    def reset(self):
        game = self.work / 'game'
        (game / 'Alpha Centauri.Ini').write_text(
            '[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n'
            '[PREFERENCES]\nForceOldVoxelAlgorithm=1\n')
        paths = (WINDOWS_HELPER, game / 'terranx.exe', self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / 'pythonw.exe')]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def read_model(driver, watch):
    memory = original.NativeMemory(driver)
    try:
        field = SOCIAL_FIELDS + SOCIAL_FIELD_STRIDE * watch['category']
        base_name = memory.text(memory.image_word(field + 20))
        selected_name = memory.text(memory.image_word(field + 20 + 4 * watch['model']))
        prerequisite = memory.image_word(field + 4 + 4 * watch['model'], signed=True)
        if prerequisite != watch['availability_tech']:
            raise ProtocolError('Original Free Market prerequisite differed from its declared native technology')
        tech = technology.TECH_DEFINITIONS + technology.TECH_STRIDE * prerequisite
        return {'category': memory.text(memory.image_word(field)), 'initial_name': base_name, 'selected_name': selected_name,
                'model': watch['model'], 'prerequisite_id': prerequisite,
                'prerequisite_name': memory.text(memory.image_word(tech + 4))}
    finally:
        memory.close()


def capital_tile(driver, world, watch):
    tiles = locations.tiles_at_checkpoint(driver, world['map'])['tiles']
    matches = [row for row in tiles if row[1:3] == watch['capital']]
    if len(matches) != 1:
        raise ProtocolError('Original Morgan Industries tile is missing from the native map census')
    _, x, y, climate, contour, region, visible, owner, _, items, _ = matches[0]
    return {'xy': [x, y], 'altitude': climate >> 5, 'contour': contour, 'region': region,
            'visibility_mask': visible, 'territory_owner_slot': owner, 'base_present': bool(items & locations.BASE_PRESENT)}


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = PolicyDriver(args.assets, args.wine, directory)
        game = driver.work / 'game'
        maps = game / 'maps'
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == '.mp':
                path.unlink()
        terrain = original.base.arid_map()
        (maps / 'PLANET.MP').write_bytes(terrain)
        fixture = case['input']['fixture']
        raw = original.setup(driver, observer, vision, directory, fixture['reference_rng_seed'])
        turn = raw['turn']
        plan = {point['after_action']: point['id'] for point in case['input']['checkpoints']}
        checkpoints = []
        for action in case['input']['actions']:
            label, kind = action['id'], action['kind']
            if kind == 'hold-human-and-end-turn':
                if turn == fixture['watch']['from_turn']:
                    stock.prepare_round(driver, vision, directory, label)
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, directory / f'{label}-held.png')
                    driver.arm_after_hold(fixture['watch']['owner'])
                turn += 1
                raw = stock.advance_round(driver, vision, directory, label, turn)
            if label in plan:
                raw = original.stable(driver, vision, directory / f'{label}.png', 45, turn)
                world = stock.colony_state(driver, raw)
                opened, _, policies = social.read_social(driver)
                if opened:
                    raise ProtocolError('Original Morgan policy unexpectedly opened a human Social Engineering window')
                world['social_engineering'] = {f'player:{owner}': fields for owner, fields in policies.items()}
                world['morgan_capital_tile'] = capital_tile(driver, world, fixture['watch'])
                checkpoints.append({'id': plan[label], 'after_action': label, 'state': world})
        definition = read_model(driver, fixture['watch'])
        checkpoints[-1]['state']['morgan_policy_trace'] = contract.normalize(driver.finish(), checkpoints, definition)
        result = {'checkpoints': checkpoints}
        validate_reference_output(result, case['input'])
        return dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest()), result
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
    if request['cases'] != json.loads(contract.CASES.read_text())['cases']:
        raise ProtocolError('Undeclared original Morgan Free Market input')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='capture-', dir=args.artifacts))
    print(f'Original Morgan Free Market artifacts: {work}', file=sys.stderr, flush=True)
    case, = request['cases']
    metadata, output = capture(case, args, work)
    if fingerprint() != initial:
        raise ProtocolError('Original Morgan Free Market observer changed during recording')
    write_response(dict(metadata, contract=ALGORITHM, profile='ai-morgan-free-market-v1', adapter_sha256=initial,
                        observation='Original Morgan policy selection, treasury debit and next faction upkeep activation.'),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f'Original Morgan Free Market trace failed: {error}', file=sys.stderr)
        raise SystemExit(1) from error
