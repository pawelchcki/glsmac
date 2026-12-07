"""Compare live seven-owner economic ledgers, Hive retools and University research against recorded checkpoints."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
import subprocess
import sys
import tempfile

TRACE = Path(__file__).resolve().parent
TOOLS = TRACE.parent
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
from fast import create_snapshot, parse_output
from protocol import fingerprint, probe_request

# Native GLSMAC Random::SetSeed(1), independently of the reference generators.
CANDIDATE_SEED_ONE = '2457529638:320841987:1963630008:2794910341'


def records(stem):
    cases = probe_request(json.loads((TRACE / f'cases/{stem}.json').read_text()))
    frozen = json.loads((TRACE / f'observations/smacx-gog-2.0-{stem}.json').read_text())
    if fingerprint(cases) != frozen['suite_sha256']:
        raise ValueError(f'{stem}: case suite fingerprint differs')
    for case, record in zip(cases['cases'], frozen['observations'], strict=True):
        if case['id'] != record['id'] or fingerprint(case) != record['case_sha256']:
            raise ValueError(f'{stem}: observation fingerprint differs')
        yield case, [cp['state'] for cp in record['output']['checkpoints']]


def compare_world(ledger):
    differences = []
    for stem in ['ai-later-opening-turns', 'ai-morgan-free-market', 'ai-hurry-energy', 'ai-rival-expansion-stock']:
        for case, states in records(stem):
            totals, matched, misses = Counter(), Counter(), []
            for state in states:
                year = state['turn']
                for city in state['bases']:
                    owner = city['owner']
                    slot = int(owner.split(':')[1])
                    live = ledger[year, slot]
                    project = city['project']['name'].replace('-', '_').upper()
                    expected = dict(project=project, minerals=city['resources']['minerals'], **state['research'][owner])
                    expected.update(workers=city['jobs']['workers'], worked_mask=city['worked_tile_mask'])
                    if 'nutrients' in city['resources']:
                        expected['nutrients'] = city['resources']['nutrients']
                    if 'energy_credits' in state:
                        expected['energy'] = state['energy_credits'][owner]
                    if 'social_engineering' in state:
                        social = state['social_engineering'][owner]
                        expected.update(energy=social['energy'], pending=social['pending_models'][1], model=social['models'][1])
                    for field, value in expected.items():
                        totals[field] += 1
                        if live[field] == value:
                            matched[field] += 1
                        else:
                            misses.append((year, slot, field, live[field], value))
            counts = ', '.join(f'{key} {matched[key]}/{n}' for key, n in totals.items())
            if misses:
                print(f'{case["id"]} observed differences: {counts}')
                for year, slot, field, actual, expected in misses:
                    differences.append(f'{case["id"]} MY{2100 + year} player:{slot} {field}: candidate {actual}, recorded {expected}')
            else:
                print(f'PASS {case["id"]}: {counts}')
    return differences


def run_worker(runtime, scripts, script):
    with tempfile.TemporaryDirectory(prefix='rival-economy-') as tmp:
        snapshot = Path(tmp) / 'snapshot.json'
        snapshot.write_text(json.dumps(scripts))
        request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(snapshot), prefix=tmp,
                       initial_seed=CANDIDATE_SEED_ONE)
        worker = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                capture_output=True, text=True, timeout=480, cwd=ROOT)
    output = worker.stdout + worker.stderr
    if worker.returncode or 'TEST FAILED' in output:
        raise RuntimeError(output[-6000:])
    parse_output(output)
    return output


def read_ledger(output):
    actual = {}
    ledger = {}
    for line in output.splitlines():
        if 'W07_LEDGER ' in line:
            year, slot, project, minerals, target, labs, owned, energy, pending, model, food, workers, mask = line.split('W07_LEDGER ', 1)[1].split()
            key = int(year), int(slot)
            if key in ledger:
                raise ValueError(f'duplicate world readback {key}')
            ledger[key] = dict(project=project, minerals=int(minerals), target_id=int(target), accumulated=int(labs),
                               owned_tech_ids=[int(x) for x in owned.strip(',').split(',')], energy=int(energy),
                               pending=int(pending), model=int(model), nutrients=int(food), workers=int(workers), worked_mask=int(mask))
        elif 'W07_' in line:
            marker, relation, turn, item, amount = line[line.index('W07_'):].strip().split()
            key = marker, int(relation), int(turn)
            if key in actual:
                raise ValueError(f'duplicate candidate marker {key}')
            actual[key] = item, int(amount)
    if len(ledger) != 32 * 7:
        raise ValueError(f'expected 224 world states, got {len(ledger)}')
    return ledger, actual



def inventory_differences(output, states):
    inventory = defaultdict(Counter)
    patrols = defaultdict(Counter)
    for line in output.splitlines():
        if 'ECONOMY_UNIT ' in line:
            year, slot, name = line.split('ECONOMY_UNIT ', 1)[1].split(' ', 2)
            prototype = name.lower().replace(' ', '-')
            if prototype == 'synthmetal-garrison':
                prototype = 'synthmetal-sentinels'
            inventory[int(year), 'player:' + slot][prototype] += 1
        if 'PATROL_TILE ' in line:
            year, slot, x, y = map(int, line.split('PATROL_TILE ', 1)[1].split())
            patrols[year, f'player:{slot}'][x, y] += 1
    differences = []
    total = matched = paired = matched_positions = 0
    for state in states:
        year = state['turn']
        owners = {player['id'] for player in state['players']}
        extra_owners = {owner for (turn, owner) in inventory if turn == year} - owners
        if extra_owners:
            differences.append(f'MY{2100 + year} units with unrecorded owners: {sorted(extra_owners)}')
        for player in state['players']:
            owner = player['id']
            expected = Counter(u['prototype'] for u in state['units'] if u['owner'] == owner)
            actual = inventory[year, owner]
            total += 1
            matched += actual == expected
            if actual != expected:
                differences.append(f'MY{2100 + year} {owner} inventory: '
                                   f'missing {dict(expected - actual)}, extra {dict(actual - expected)}')
            expected_positions = Counter((u['x'], u['y']) for u in state['units']
                                         if u['owner'] == owner and u['prototype'] == 'scout-patrol')
            actual_positions = patrols[year, owner]
            if actual_positions and expected_positions:
                paired += 1
                matched_positions += actual_positions == expected_positions
                if actual_positions != expected_positions:
                    differences.append(f'MY{2100 + year} {owner} Scout locations: '
                                       f'candidate {dict(actual_positions)}, recorded {dict(expected_positions)}')
    print(f'Autonomous owner/prototype inventories: {matched}/{total}')
    print(f'Scout locations in owner checkpoints with Patrols on both sides: {matched_positions}/{paired}')
    return differences


def opening_sites():
    (_, opening), = records('ai-later-opening-turns')
    first = opening[0]
    by_owner = {city['owner']: [city['x'], city['y']] for city in first['bases']}
    return [by_owner[player['id']] for player in first['players']]


def compare(runtime):
    script = 'GLSMAC_data/tests/ai_opening_economy.gls.js'
    scripts = create_snapshot(ROOT)
    # Reuse the shipped-suite scenario and continue its real campaign.
    sites = opening_sites()
    scripts[script] = (f'test.economy_starting_sites = {json.dumps(sites)};\n'
                       + 'test.economy_years = 32;\n' + scripts[script])
    output = run_worker(runtime, scripts, script)
    ledger, actual = read_ledger(output)
    differences = compare_world(ledger)
    (_, expansion), = records('ai-rival-expansion-stock')
    differences.extend(inventory_differences(output, expansion))
    seen = set()
    for stem in ['ai-later-opening-turns', 'ai-hive-guard-second', 'ai-research-completion',
                 'ai-university-physics-completion', 'ai-university-social-completion']:
        for case, states in records(stem):
            flags = case['input']['fixture'].get('bilateral_flags', 0)
            count = 0
            for state in states:
                turn = state['turn']
                if stem in ['ai-later-opening-turns', 'ai-hive-guard-second']:
                    if not 2 <= turn <= 3:
                        continue
                    key = 'W07_HIVE', flags, turn
                    city = next(b for b in state['bases'] if b['owner'] == 'player:2')
                    expected = city['project']['name'].replace('-', '_').upper(), city['resources']['minerals']
                else:
                    if turn < 3:
                        continue
                    # Both extended University fixtures follow the same declared
                    # bilateral Vendetta campaign.
                    key = 'W07_UNIV', 0 if stem == 'ai-research-completion' else 24, turn
                    research = state['research']['player:3']
                    expected = str(research['target_id']), research['accumulated']
                if actual.get(key) != expected:
                    raise ValueError(f'{case["id"]} {key}: candidate {actual.get(key)}, expected {expected}')
                seen.add(key)
                count += 1
            if count == 0:
                raise ValueError(f'{case["id"]} supplied no expected states')
            print(f'PASS {case["id"]}: {count} city or research checkpoints')
    if set(actual) != seen:
        raise ValueError(f'Uncompared candidate readbacks: {set(actual) - seen}')
    print(f'{len(seen)} distinct candidate checkpoint readbacks compared')
    if differences:
        raise ValueError('Autonomous readbacks differ:\n' + '\n'.join(map(str, differences)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    compare(parser.parse_args().runtime)
